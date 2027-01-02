"""scripts/backup.sh with stand-in pg_dump and rclone: encryption, off-site copy, retention (newest 7 always kept), and the run record /status reads."""
import gzip
import json
import os
import shutil
import sys
import stat
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "backup.sh"
pytestmark = pytest.mark.skipif(sys.platform == "win32" or not shutil.which("bash") or not shutil.which("openssl"), reason="needs bash and openssl; on Windows `bash` is WSL, which cannot take a Windows path")


def stub(bin_dir: Path, name: str, body: str):
    p = bin_dir / name
    p.write_text("#!/bin/bash\n" + body + "\n")
    p.chmod(p.stat().st_mode | stat.S_IEXEC)


@pytest.fixture
def box(tmp_path):
    b = tmp_path / "bin"
    b.mkdir()
    stub(b, "pg_dump", 'if [ -n "${FAIL_DUMP:-}" ]; then echo half >&2; exit 1; fi; echo "-- sample dump SECRET-ROW"')
    stub(b, "pg_isready", "exit 0")
    # rclone over plain folders: the remote is just a path
    stub(b, "rclone", 'case "$1" in copyto) cp "$2" "$3";; lsf) ls -1 "$2";; deletefile) rm "$2";; *) exit 9;; esac')
    key = tmp_path / "backup.key"
    key.write_text("a-long-random-passphrase-for-tests\n")
    d, r = tmp_path / "dumps", tmp_path / "remote"
    r.mkdir()
    env = {**os.environ, "PATH": f"{b}:{os.environ['PATH']}", "DATABASE_URL": "postgresql://x", "BACKUP_KEY_FILE": str(key), "BACKUP_RETRY_WAIT": "0"}
    for k in ("BACKUP_REMOTE", "BACKUP_AGE_RECIPIENT", "BACKUP_GPG_RECIPIENT"):
        env.pop(k, None)

    class Box:
        pass
    x = Box()
    x.dir, x.remote, x.key, x.env, x.bin = d, r, key, env, b

    def run(**extra):
        return subprocess.run(["bash", str(SCRIPT), str(d)], env={**env, **extra}, capture_output=True, text=True)
    x.run = run
    x.marker = lambda: json.loads((d / ".last-run.json").read_text())
    return x


def old_dumps(folder: Path, n: int, ext=".sql.gz"):
    for i in range(n):
        (folder / f"laris-2020010{i % 9 + 1}-0{i // 9}0000{ext}").write_text("old")


def test_a_dump_that_the_database_ended_is_tried_again(box):
    """At the start of the server LARIS prepares its tables while pg_dump locks them; PostgreSQL ends one of the two (deadlock)."""
    stub(box.bin, "pg_dump", f'echo x >> "{box.dir}.tries"; [ "$(wc -l < "{box.dir}.tries")" -ge "$NEED" ] || {{ echo half; exit 1; }}; echo "-- whole dump"')
    r = box.run(NEED="3")
    assert r.returncode == 0, r.stderr
    assert box.marker()["ok"] is True and [gzip.decompress(f.read_bytes()) for f in box.dir.glob("laris-*")] == [b"-- whole dump\n"]
    Path(f"{box.dir}.tries").unlink()
    assert box.run(NEED="4").returncode != 0 and box.marker()["ok"] is False


def test_local_only_run_records_itself(box):
    r = box.run()
    assert r.returncode == 0, r.stderr
    m = box.marker()
    assert m["ok"] is True and m["local_ok"] is True and m["remote_configured"] is False and m["remote_ok"] is None and m["bytes"] > 0
    assert len(list(box.dir.glob("laris-*.sql.gz"))) == 1 and not list(box.dir.glob("*.part"))


def test_offsite_copy_is_encrypted_and_restores(box):
    r = box.run(BACKUP_REMOTE=str(box.remote))
    assert r.returncode == 0, r.stderr
    (copy,) = list(box.remote.iterdir())
    assert copy.name.endswith(".sql.gz.enc") and b"SECRET-ROW" not in copy.read_bytes()
    plain = subprocess.run(f"openssl enc -d -aes-256-cbc -pbkdf2 -pass file:{box.key} -in {copy} | gunzip", shell=True, capture_output=True, text=True)
    assert "SECRET-ROW" in plain.stdout
    m = box.marker()
    assert m["ok"] and m["remote_ok"] and m["encrypted_ok"] and m["method"] == "openssl" and m["last_remote_ok_at"]
    assert "a-long-random-passphrase" not in json.dumps(m) + r.stdout + r.stderr
    assert not list(box.dir.glob("*.enc"))  # the staging copy is removed after the upload


@pytest.mark.skipif(not shutil.which("age") or not shutil.which("age-keygen"), reason="needs age")
def test_age_is_preferred_when_a_recipient_is_set(box, tmp_path):
    idf = tmp_path / "id.txt"
    pub = subprocess.run(["age-keygen", "-o", str(idf)], capture_output=True, text=True).stderr.split("Public key:")[1].strip()
    assert box.run(BACKUP_REMOTE=str(box.remote), BACKUP_AGE_RECIPIENT=pub).returncode == 0
    (copy,) = list(box.remote.iterdir())
    assert copy.name.endswith(".age") and box.marker()["method"] == "age"
    assert "SECRET-ROW" in subprocess.run(f"age -d -i {idf} {copy} | gunzip", shell=True, capture_output=True, text=True).stdout


def test_remote_without_any_encryption_uploads_nothing(box):
    box.key.unlink()
    r = box.run(BACKUP_REMOTE=str(box.remote))
    assert r.returncode == 3 and not list(box.remote.iterdir())
    m = box.marker()
    assert m["ok"] is False and "encryption" in m["error"] and m["local_ok"] is True


def test_remote_without_a_tool_says_so(box):
    (box.bin / "rclone").unlink()
    env = {**box.env, "PATH": f"{box.bin}:/usr/bin:/bin", "BACKUP_REMOTE": str(box.remote)}
    r = subprocess.run(["bash", str(SCRIPT), str(box.dir)], env=env, capture_output=True, text=True)
    if shutil.which("rclone", path="/usr/bin:/bin"):
        pytest.skip("a real rclone is installed")
    assert r.returncode == 4 and "rclone is not installed" in box.marker()["error"]


def test_a_backup_waits_for_a_database_that_is_still_starting(box):
    seen = box.bin / "asked"      # after a power cut both start together
    stub(box.bin, "pg_isready", f'echo x >> "{seen.as_posix()}"; [ "$(wc -l < "{seen.as_posix()}")" -ge 3 ]')
    stub(box.bin, "sleep", "exit 0")
    assert box.run().returncode == 0 and box.marker()["ok"] is True
    assert len(seen.read_text().split()) == 3


def test_failed_dump_is_not_a_backup_and_is_recorded(box):
    r = box.run(FAIL_DUMP="1")
    assert r.returncode != 0
    assert not list(box.dir.glob("laris-*.sql.gz"))
    m = box.marker()
    assert m["ok"] is False and m["step"] == "dump" and m["local_ok"] is False


def test_retention_keeps_the_newest_seven_whatever_their_age(box):
    box.dir.mkdir(exist_ok=True)
    old_dumps(box.dir, 10)
    old_dumps(box.remote, 10, ".sql.gz.enc")
    (box.dir / "laris-before-restore-20200101-000000.sql.gz").write_text("safety")
    r = box.run(BACKUP_REMOTE=str(box.remote), BACKUP_KEEP_LOCAL_DAYS="30", BACKUP_KEEP_REMOTE_DAYS="30")
    assert r.returncode == 0, r.stderr
    local = sorted(p.name for p in box.dir.glob("laris-2*.sql.gz"))
    assert len(local) == 7 and local[-1] > "laris-2026"  # the new dump and the six newest old ones
    remote = sorted(p.name for p in box.remote.iterdir())
    assert len(remote) == 7  # ten old ones plus today's, only the newest 7 stay
    assert (box.dir / "laris-before-restore-20200101-000000.sql.gz").exists()  # a safety dump is judged by its file time, which is new


def test_every_business_with_its_own_database_gets_its_own_file(box):
    box.dir.mkdir(exist_ok=True)
    a, b = "store_aaaaaaaaaaaa", "store_bbbbbbbbbbbb"
    stub(box.bin, "psql", f'printf "{a}\\n{b}\\n"')
    stub(box.bin, "pg_dump", 'echo "-- dump of ${@: -1}"')
    for i in range(1, 10):
        (box.dir / f"{a}-2020010{i}-000000.sql.gz").write_text("old")
    (box.dir / f"{b}-20200101-000000.sql.gz").write_text("old")
    r = box.run(STORE_DOMAIN="laris.test", DATABASE_URL="postgresql://u:p@db:5432/laris?x=1", BACKUP_REMOTE=str(box.remote))
    assert r.returncode == 0, r.stderr
    new = sorted(p for p in box.dir.glob("*.sql.gz") if "-2020" not in p.name)
    got = {p.name.split("-")[0]: gzip.decompress(p.read_bytes()).decode().strip() for p in new}
    assert got == {"laris": "-- dump of postgresql://u:p@db:5432/laris?x=1", a: f"-- dump of postgresql://u:p@db:5432/{a}?x=1", b: f"-- dump of postgresql://u:p@db:5432/{b}?x=1"}
    assert len(list(box.dir.glob(a + "*"))) == 7 and len(list(box.dir.glob(b + "*"))) == 2  # each keeps its own newest seven
    assert sorted(p.name.split("-")[0] for p in box.remote.iterdir()) == ["laris", a, b] and not list(box.dir.glob("*.enc"))
    stub(box.bin, "psql", "exit 2")
    assert box.run(STORE_DOMAIN="laris.test").returncode != 0 and box.marker()["ok"] is False  # stores it could not list are not a backup


def test_nothing_is_deleted_when_everything_is_recent(box):
    box.dir.mkdir(exist_ok=True)
    today = subprocess.run(["date", "+%Y%m%d"], capture_output=True, text=True).stdout.strip()
    for i in range(9):
        (box.dir / f"laris-{today}-00000{i}.sql.gz").write_text("recent")
    assert box.run().returncode == 0
    assert len(list(box.dir.glob("laris-2*.sql.gz"))) == 10


def test_scripts_parse():
    for f in ("backup.sh",):
        assert subprocess.run(["bash", "-n", str(SCRIPT.parent / f)]).returncode == 0
    sc = shutil.which("shellcheck")
    if sc:
        assert subprocess.run([sc, "-S", "error", str(SCRIPT)]).returncode == 0


# ---- the restore drill, against a real scratch PostgreSQL (skipped when none is reachable)
DRILL = SCRIPT.parent / "restore_drill.sh"


@pytest.fixture
def live(box):
    import psycopg
    url = os.environ.get("DATABASE_URL_TEST") or os.environ.get("DATABASE_URL") or ""
    if not url.startswith("postgres") or not shutil.which("psql"):
        pytest.skip("needs a reachable PostgreSQL")
    base = url.rsplit("/", 1)[0]
    name = f"drill_live_{os.getpid()}"
    try:
        admin = psycopg.connect(base + "/postgres", autocommit=True)
    except Exception:
        pytest.skip("PostgreSQL not reachable")
    admin.execute(f"drop database if exists {name}")
    admin.execute(f"create database {name}")
    with psycopg.connect(f"{base}/{name}", autocommit=True) as c:
        for t in ("tenants", "users", "parties", "documents"):
            c.execute(f"create table {t}(id int)")
            c.execute(f"insert into {t} select generate_series(1, 20)")
    box.live = f"{base}/{name}"
    yield box
    admin.execute(f"drop database if exists {name}")
    for d in admin.execute("select datname from pg_database where datname like 'laris_drill_%'").fetchall():
        admin.execute(f"drop database {d[0]}")
    admin.close()


def drill(box, **extra):
    return subprocess.run(["bash", str(DRILL), str(box.dir)], env={**box.env, "DATABASE_URL": box.live, "BACKUP_REMOTE": str(box.remote), **extra}, capture_output=True, text=True)


def test_drill_restores_the_newest_offsite_copy_and_cleans_up(live):
    box = live
    for f in box.bin.glob("pg_dump"):
        f.unlink()  # the real pg_dump from here on
    r = subprocess.run(["bash", str(SCRIPT), str(box.dir)], env={**box.env, "DATABASE_URL": box.live, "BACKUP_REMOTE": str(box.remote)}, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    d = drill(box)
    assert d.returncode == 0, d.stderr + d.stdout
    m = json.loads((box.dir / ".last-drill.json").read_text())
    assert m["ok"] is True and m["copy"].endswith(".enc")
    import psycopg
    with psycopg.connect(box.live.rsplit("/", 1)[0] + "/postgres", autocommit=True) as a:
        assert not a.execute("select 1 from pg_database where datname like 'laris_drill_%'").fetchall()  # the scratch database is dropped


def test_drill_fails_loudly_on_a_wrong_key_or_nothing_off_site(live):
    box = live
    d = drill(box)
    assert d.returncode == 3 and json.loads((box.dir / ".last-drill.json").read_text())["ok"] is False  # nothing in the bucket yet
    (box.remote / "laris-20260101-000000.sql.gz.enc").write_bytes(b"Salted__garbage")
    d = drill(box)
    assert d.returncode == 4 and "decrypt" in json.loads((box.dir / ".last-drill.json").read_text())["error"]
    d = drill(box, BACKUP_REMOTE="")
    assert d.returncode == 2


def test_drill_if_due_skips_a_recent_drill(live):
    box = live
    box.dir.mkdir(exist_ok=True)
    (box.dir / ".last-drill.json").write_text('{"ok": true}')
    r = subprocess.run(["bash", str(DRILL), str(box.dir), "--if-due"], env={**box.env, "DATABASE_URL": box.live, "BACKUP_REMOTE": str(box.remote)}, capture_output=True, text=True)
    assert r.returncode == 0 and (box.dir / ".last-drill.json").read_text() == '{"ok": true}'


def test_drill_if_due_without_an_offsite_copy_stays_quiet(box):
    box.dir.mkdir(exist_ok=True)
    r = subprocess.run(["bash", str(DRILL), str(box.dir), "--if-due"], env={**box.env, "DATABASE_URL": "postgresql://x/y", "BACKUP_REMOTE": ""}, capture_output=True, text=True)
    assert r.returncode == 0 and not (box.dir / ".last-drill.json").exists()  # a local-only install is not marked as failing a drill it cannot run


def test_markers_are_readable_by_the_app_which_runs_as_another_user(box):
    assert box.run().returncode == 0
    assert (box.dir / ".last-run.json").stat().st_mode & 0o044 == 0o044  # the dumps stay 600 (umask), the marker holds no secret


def test_leftover_part_files_do_not_push_good_copies_out(box):
    box.dir.mkdir(exist_ok=True)
    old_dumps(box.dir, 8)
    for i in range(6):
        (box.dir / f"laris-2020020{i}-000000.sql.gz.part").write_text("half")
        (box.dir / f"laris-2020030{i}-000000.sql.gz.enc").write_text("half")
    assert box.run(BACKUP_KEEP_LOCAL_DAYS="30").returncode == 0
    assert len(list(box.dir.glob("laris-2*.sql.gz"))) == 7  # 8 old + today = 9 real dumps, the newest 7 stay


def test_a_wrong_clock_prunes_nothing(box):
    box.dir.mkdir(exist_ok=True)
    old_dumps(box.dir, 10)
    (box.dir / "laris-29990101-000000.sql.gz").write_text("from the future")
    assert box.run(BACKUP_KEEP_LOCAL_DAYS="30").returncode == 0
    assert len(list(box.dir.glob("laris-*.sql.gz"))) == 12  # 10 old + the odd one + today's: nothing deleted


def test_drill_refuses_a_dump_that_would_run_a_shell_command(live):
    box = live
    import gzip
    box.dir.mkdir(exist_ok=True)
    plain = box.dir / "evil.sql.gz"
    marker_file = box.dir / "pwned"
    plain.write_bytes(gzip.compress(f"create table t(id int);\n\\! touch {marker_file}\n".encode()))
    name = "laris-20260101-000000.sql.gz.enc"
    subprocess.run(f"openssl enc -aes-256-cbc -pbkdf2 -salt -pass file:{box.key} -in {plain} -out {box.remote / name}", shell=True, check=True)
    d = drill(box)
    assert d.returncode == 4 and not marker_file.exists() and "not plain data" in json.loads((box.dir / ".last-drill.json").read_text())["error"]


def test_a_failed_drill_is_retried_next_day_not_next_month(live):
    box = live
    box.dir.mkdir(exist_ok=True)
    m = box.dir / ".last-drill.json"
    m.write_text('{"ok": false}')
    two_days = __import__("time").time() - 2 * 86400
    os.utime(m, (two_days, two_days))
    r = subprocess.run(["bash", str(DRILL), str(box.dir), "--if-due"], env={**box.env, "DATABASE_URL": box.live, "BACKUP_REMOTE": str(box.remote)}, capture_output=True, text=True)
    assert r.returncode == 3  # it ran again (and found nothing in the empty bucket) instead of waiting 30 days
