"""Backups for LARIS Enterprise on Windows: what scripts/backup.sh and scripts/restore_drill.sh do on Linux, with the same file names, the same
encryption (openssl enc -aes-256-cbc -pbkdf2) and the same marker files for src/backup_state.py. A copy made on one system opens on the other.
Used by enterprise/win.py, which hands over a `Pg` (how to run the PostgreSQL programs)."""
import gzip
import hashlib
import json
import os
import re
import subprocess
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path

NEWEST_KEPT = 7
DAY = 86400
LOCAL_NAME, REMOTE_NAME = r"\.sql\.gz", r"\.sql\.gz\.enc"
RESTRICT = re.compile(rb"\\(un)?restrict [A-Za-z0-9]+")
COPY_IN = re.compile(rb"COPY .* FROM stdin;")
UNSAFE = re.compile(rb"^\s*\\|(to|from)\s+program|pg_read_|pg_ls_dir|lo_(import|export)", re.I)


class Problem(Exception):
    """Something the owner can read; never a secret in it."""


def _iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _read(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _write(path: Path, data: dict) -> None:
    part = path.with_name(path.name + ".part")
    part.write_text(json.dumps(data), encoding="utf-8")
    part.replace(path)


# ---- the format of `openssl enc -aes-256-cbc -pbkdf2 -salt -pass file:<key>`
def _cipher(key_file: Path, salt: bytes):
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    word = key_file.read_bytes().split(b"\n")[0].rstrip(b"\r")
    if not word:
        raise Problem("the backup key file is empty")
    raw = hashlib.pbkdf2_hmac("sha256", word, salt, 10000, 48)
    return Cipher(algorithms.AES(raw[:32]), modes.CBC(raw[32:]))


def encrypt(src: Path, dst: Path, key_file: Path) -> None:
    from cryptography.hazmat.primitives import padding
    salt = os.urandom(8)
    enc, pad = _cipher(key_file, salt).encryptor(), padding.PKCS7(128).padder()
    with open(src, "rb") as i, open(dst, "wb") as o:
        o.write(b"Salted__" + salt)
        while chunk := i.read(1 << 20):
            o.write(enc.update(pad.update(chunk)))
        o.write(enc.update(pad.finalize()) + enc.finalize())


def decrypt(src: Path, dst: Path, key_file: Path) -> None:
    from cryptography.hazmat.primitives import padding
    with open(src, "rb") as i, open(dst, "wb") as o:
        head = i.read(16)
        if head[:8] != b"Salted__":
            raise Problem("this is not an encrypted LARIS backup")
        dec, pad = _cipher(key_file, head[8:]).decryptor(), padding.PKCS7(128).unpadder()
        try:
            while chunk := i.read(1 << 20):
                o.write(pad.update(dec.update(chunk)))
            o.write(pad.update(dec.finalize()) + pad.finalize())
        except ValueError:
            raise Problem("the copy could not be decrypted (wrong key, or a damaged file)") from None


# ---- dump and load
def dump(pg, out: Path) -> Path:
    """Written under another name first: a dump that failed half way must not look like a backup."""
    part = out.with_name(out.name + ".part")
    with tempfile.TemporaryFile() as err:
        p = subprocess.Popen(pg.cmd("pg_dump", "--no-owner", "--no-privileges", "laris"), stdout=subprocess.PIPE, stderr=err, stdin=subprocess.DEVNULL, env=pg.env(), creationflags=pg.flags)
        with gzip.open(part, "wb", 6) as o:
            while chunk := p.stdout.read(1 << 20):
                o.write(chunk)
        if p.wait():
            err.seek(0)
            part.unlink(missing_ok=True)
            raise Problem("the database could not be copied: " + err.read(300).decode("utf-8", "replace").strip())
    part.replace(out)
    return out


def check_dump(path: Path) -> None:
    """A dump is a script that psql runs with full rights. Refuse a damaged one, and one with commands pg_dump never writes. Rows of data (COPY blocks) are not commands."""
    try:
        with gzip.open(path, "rb") as f:
            rows = seen = False
            for line in f:
                seen = True
                line = line.rstrip(b"\r\n")
                if rows:
                    rows = line != b"\\."
                elif COPY_IN.fullmatch(line):
                    rows = True
                elif UNSAFE.search(line) and not RESTRICT.fullmatch(line):
                    raise Problem("this file holds a command that is not part of a LARIS backup, so it was not loaded")
    except (OSError, EOFError, gzip.zlib.error):
        raise Problem(f"{path.name} is not a complete backup file, so it was not used") from None
    if not seen:
        raise Problem(f"{path.name} is empty, so it was not used")


def load(pg, path: Path, database: str) -> None:
    """Into a new, empty database, all or nothing."""
    pg.sql(f"drop database if exists {database}", "postgres")
    pg.sql(f"create database {database}", "postgres")
    with tempfile.TemporaryFile() as err:
        p = subprocess.Popen(pg.cmd("psql", "-X", "-q", "-1", "-v", "ON_ERROR_STOP=1", "-d", database), stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=err, env=pg.env(), creationflags=pg.flags)
        try:
            with gzip.open(path, "rb") as f:
                for line in f:
                    if not line.startswith(b"SET transaction_timeout = "):  # from a newer pg_dump; this server does not know it
                        p.stdin.write(line)
            p.stdin.close()
        except OSError:
            pass  # psql stopped early: its exit code and message say why
        if p.wait():
            err.seek(0)
            why = err.read(300).decode("utf-8", "replace").strip()
            pg.sql(f"drop database if exists {database}", "postgres")
            raise Problem("the backup did not load: " + why)


def prune(names, days: int, ending: str, now: datetime | None = None) -> list[str]:
    """What may go: older than `days`, never the newest seven, and nothing at all when the clock looks wrong."""
    now = now or datetime.now()
    today, cutoff = now.strftime("%Y%m%d"), (now - timedelta(days=days)).strftime("%Y%m%d")
    good = sorted(n for n in names if re.fullmatch(r"laris-\d{8}-\d{6}" + ending, n))
    if today < "20240101" or any(n[6:14] > today for n in good):
        return []
    return [n for n in good[:-NEWEST_KEPT] if n[6:14] < cutoff]


# ---- a whole run
class Backups:
    def __init__(self, pg, folder: Path, config: Path, remote: str, rclone: Path, keep_local: int = 90, keep_remote: int = 90):
        self.pg, self.dir, self.config, self.remote, self.exe = pg, folder, config, remote.rstrip("/"), rclone
        self.keep_local, self.keep_remote = keep_local, keep_remote
        self.key = config / "backup.key"

    def rclone(self, *a) -> str:
        r = subprocess.run([str(self.exe), "--config", str(self.config / "rclone.conf"), "--retries", "2", *a], capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, creationflags=self.pg.flags)
        if r.returncode:
            raise Problem("the storage did not accept the request: " + (r.stderr.strip().splitlines() or ["no reason given"])[-1][:160])
        return r.stdout

    def run(self) -> Path:
        self.dir.mkdir(parents=True, exist_ok=True)
        marker, t0 = self.dir / ".last-run.json", time.time()
        before = _read(marker)
        m = {"at": "", "ok": False, "step": "dump", "error": None, "local_ok": False, "encrypted_ok": None, "remote_ok": None, "remote_configured": bool(self.remote),
             "last_remote_ok_at": before.get("last_remote_ok_at"), "first_remote_ok_at": before.get("first_remote_ok_at"), "bytes": 0, "seconds": 0, "method": "none"}
        try:
            out = dump(self.pg, self.dir / f"laris-{datetime.now():%Y%m%d-%H%M%S}.sql.gz")
            m.update(local_ok=True, bytes=out.stat().st_size)
            if self.remote:
                m.update(step="encrypt", method="openssl")
                if not self.key.exists():
                    raise Problem("there is no backup key, so nothing was sent")
                enc = out.with_name(out.name + ".enc")
                try:
                    encrypt(out, enc, self.key)
                    m.update(encrypted_ok=True, step="upload")
                    self.rclone("copyto", str(enc), f"{self.remote}/{enc.name}")
                finally:
                    enc.unlink(missing_ok=True)
                m.update(remote_ok=True, last_remote_ok_at=_iso(), step="remote_prune")
                m["first_remote_ok_at"] = m["first_remote_ok_at"] or m["last_remote_ok_at"]
                for n in prune(self.rclone("lsf", self.remote, "--files-only").split("\n"), self.keep_remote, REMOTE_NAME):
                    self.rclone("deletefile", f"{self.remote}/{n}")
            m["step"] = "local_prune"
            self.tidy()
            m.update(step="done", ok=True)
            return out
        except Exception as e:
            m["error"] = " ".join(str(e).split())[:200] or type(e).__name__
            raise
        finally:
            m.update(at=_iso(), seconds=round(time.time() - t0))
            _write(marker, m)

    def tidy(self) -> None:
        for n in prune([p.name for p in self.dir.iterdir()], self.keep_local, LOCAL_NAME):
            (self.dir / n).unlink(missing_ok=True)
        now = time.time()
        for p in list(self.dir.glob("laris-*.part")) + list(self.dir.glob("laris-*.enc")):
            if now - p.stat().st_mtime > DAY:
                p.unlink(missing_ok=True)
        for p in self.dir.glob("laris-before-restore-*"):
            if now - p.stat().st_mtime > max(self.keep_local, 7) * DAY:
                p.unlink(missing_ok=True)

    def due(self) -> bool:
        m = _read(self.dir / ".last-run.json")
        try:
            age = time.time() - datetime.fromisoformat(m["at"]).timestamp()
        except (KeyError, TypeError, ValueError):
            return True
        return not 0 <= age < (DAY if m.get("ok") else 3600)

    def drill_due(self) -> bool:
        m = _read(self.dir / ".last-drill.json")
        if not self.remote:
            return False
        try:
            age = time.time() - datetime.fromisoformat(m["at"]).timestamp()
        except (KeyError, TypeError, ValueError):
            return True
        return not 0 <= age < (30 * DAY if m.get("ok") else DAY)

    def drill(self) -> str:
        """Proof that the off-site copy restores: fetch the newest, open it, load it into a scratch database and compare the row counts with the live one."""
        t0, copy, error = time.time(), "", None
        try:
            if not self.remote:
                raise Problem("off-site copies are not turned on, so there is nothing to test")
            names = sorted(n for n in self.rclone("lsf", self.remote, "--files-only").split("\n") if re.fullmatch(r"laris-\d{8}-\d{6}" + REMOTE_NAME, n))
            if not names:
                raise Problem("no off-site copy was found in the storage")
            copy = names[-1]
            with tempfile.TemporaryDirectory(dir=self.dir) as d:
                a, b = Path(d) / "copy.enc", Path(d) / "copy.sql.gz"
                self.rclone("copyto", f"{self.remote}/{copy}", str(a))
                decrypt(a, b, self.key)
                check_dump(b)
                load(self.pg, b, "laris_drill")
            try:
                self._compare()
            finally:
                self.pg.sql("drop database if exists laris_drill", "postgres")
            return f"The off-site copy {copy} restores."
        except Exception as e:
            error = " ".join(str(e).split())[:200] or type(e).__name__
            raise
        finally:
            _write(self.dir / ".last-drill.json", {"at": _iso(), "ok": error is None, "error": error, "seconds": round(time.time() - t0), "copy": copy})

    def _compare(self) -> None:
        q = "select count(*) from information_schema.tables where table_schema = 'public'"
        live, copy = int(self.pg.sql(q)), int(self.pg.sql(q, "laris_drill"))
        if copy < 1 or copy < live * 9 // 10:
            raise Problem(f"the copy has {copy} tables, LARIS has {live}")
        for t in "tenants", "users", "parties", "documents":  # the live data moves on after the copy: within a tenth is fine
            live, copy = int(self.pg.sql(f"select count(*) from {t}")), int(self.pg.sql(f"select count(*) from {t}", "laris_drill"))
            if not live * 9 // 10 <= copy <= live * 11 // 10 + 5:
                raise Problem(f"{t}: {copy} rows in the copy, {live} in LARIS")
