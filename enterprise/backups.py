"""Backups for LARIS Enterprise: any number of places (this computer, a folder or disk, storage you own, LARIS Cloud), each with its own times, contents and turn. The same file names, encryption
(openssl enc -aes-256-cbc -pbkdf2) and marker files as scripts/backup.sh and scripts/restore_drill.sh, so a copy made by one opens with the other.
On Windows enterprise/win.py uses it and hands over a `Pg` (how to run the PostgreSQL programs). In the Docker edition it runs in the backup container (docker-compose.yml) once
there is a list of places; until then backup.sh does the work there, as on our own server."""
import argparse
import gzip
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import unquote, urlsplit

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
    if os.name != "nt":
        part.chmod(0o644)  # LARIS runs as another user and only reads this; no secret is in it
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
def dump(pg, out: Path, tries: int = 3) -> Path:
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
            why = err.read(300).decode("utf-8", "replace").strip()
            if "deadlock detected" in why and tries > 1:  # LARIS is starting and prepares the same tables
                time.sleep(10)
                return dump(pg, out, tries - 1)
            raise Problem("the database could not be copied: " + why)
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


# ---- places: where copies go, when, with what in them, and in which order
KINDS = {"here": "This computer", "folder": "A folder or disk", "s3": "Storage you own", "cloud": "LARIS Cloud"}
WHAT = {"files": "photos and files", "settings": "settings", "site": "home page"}  # beside the records, which are in every copy
DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
SEAL = ".laris-backups"  # in a folder we send to: without it the disk is not plugged in, and copies would fill the empty mount point
LATE = 6 * 3600
BLOBS = {b"image", b"crop", b"cutout", b"photo", b"file_data", b"data", b"slip"}  # columns that hold pictures and files (db/*.sql)
TINY = rb"\\x89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360606060000000050001a5f645400000000049454e44ae426082"
CLOUD = "https://larisniaga.com"
NAME = re.compile(r"laris-\d{8}-\d{6}")


def without_files(src: Path, dst: Path) -> None:
    """The same dump with every picture and file in it replaced by one empty dot, so that it still loads: rows point at them."""
    at = None
    with gzip.open(src, "rb") as i, gzip.open(dst, "wb", 6) as o:
        for line in i:
            if at is None:
                if m := re.fullmatch(rb"COPY \S+ \((.*)\) FROM stdin;\r?\n", line):
                    at = [n for n, c in enumerate(m[1].split(b", ")) if c.strip(b'"') in BLOBS]
            elif line.rstrip(b"\r\n") == b"\\.":
                at = None
            elif at and len(line) > 2000:
                f = line.rstrip(b"\n").split(b"\t")
                for n in at:
                    if f[n].startswith(rb"\\x") and len(f[n]) > 1000:
                        f[n] = TINY
                line = b"\t".join(f) + b"\n"
            o.write(line)


def slot(p: dict, now: datetime, step: int) -> datetime | None:
    """The newest planned time up to now (step -1), or the first one after it (step 1). None: no times were chosen."""
    for n in range(9):
        d = now.date() + timedelta(days=n * step)
        if p["days"] and DAYS[d.weekday()] not in p["days"]:
            continue
        times = [datetime.combine(d, datetime.strptime(t, "%H:%M").time()) for t in p["at"]]
        if hit := [t for t in times if (t <= now if step < 0 else t > now)]:
            return max(hit) if step < 0 else min(hit)
    return None


def _when(iso) -> datetime | None:
    try:
        return datetime.fromisoformat(iso).astimezone().replace(tzinfo=None)
    except (TypeError, ValueError):
        return None


class Places:
    """The list is config/places.json, in the owner's order; until somebody changes it there is this computer, and the storage in BACKUP_REMOTE. How each one went is folder/.places.json, for the
    window, `places` and src/backup_state.py: no secret is in either (keys are in config/rclone.conf)."""

    def __init__(self, pg, folder: Path, config: Path, remote: str = "", rclone="rclone", keep_local: int = 90, keep_remote: int = 90, settings: Path | None = None, site: Path | None = None):
        self.pg, self.dir, self.config, self.exe, self.settings, self.site = pg, folder, config, str(rclone), settings, site
        self.first = [{"id": "here", "kind": "here", "name": KINDS["here"], "on": True, "at": [], "days": [], "what": ["files"], "keep": keep_local}]
        if remote:
            self.first.append({"id": "offsite", "kind": "s3", "name": KINDS["s3"], "on": True, "at": [], "days": [], "what": ["files"], "keep": keep_remote, "path": remote.rstrip("/")})
        self.key, self.list, self.state = config / "backup.key", config / "places.json", folder / ".places.json"

    # -- the list
    def load(self) -> list[dict]:
        try:
            return json.loads(self.list.read_text(encoding="utf-8"))
        except OSError:
            return self.first
        except ValueError:
            raise Problem(f"{self.list} is damaged. Delete it and add your backup places again.") from None

    def keep(self, path: Path, text: str) -> None:
        """A file in the settings folder; in a container it belongs to whoever owns that folder, not to root."""
        self.config.mkdir(exist_ok=True)
        part = path.with_name(path.name + ".part")
        part.write_text(text, encoding="utf-8")
        if os.name != "nt":
            part.chmod(0o600)
            os.chown(part, self.config.stat().st_uid, self.config.stat().st_gid)
        part.replace(path)

    def save(self, places: list[dict]) -> None:
        for p in places:
            if p["days"] and not p["at"]:
                p["at"] = ["03:00"]  # certain days need a time
        self.keep(self.list, json.dumps(places, ensure_ascii=False, indent=1))
        self.note()

    def find(self, name: str) -> dict:
        got = [p for p in self.load() if name.lower() in (p["id"], p["name"].lower())]
        if not got:
            raise Problem(f"There is no backup place called {name}. The places here: " + ", ".join(p["name"] for p in self.load()) + ".")
        return got[0]

    # -- how it went
    def states(self) -> dict:
        s = {x["id"]: x for x in _read(self.state).get("places", [])}
        old = _read(self.dir / ".last-run.json")
        if not s and old.get("at"):  # from a LARIS that knew one place
            s["here"] = {"at": old["at"], "ok": old.get("ok"), "last_ok": old["at"] if old.get("local_ok") else None}
            if old.get("last_remote_ok_at"):
                s["offsite"] = {"at": old["at"], "ok": old.get("ok"), "last_ok": old["last_remote_ok_at"], "drill_at": _read(self.dir / ".last-drill.json").get("at")}
        return s

    def note(self, **news) -> None:
        """Write down what is new about a place, and for all of them when the next copy is due and when it is late."""
        s, now, out = self.states(), datetime.now(), []
        for p in self.load():
            x = {**s.get(p["id"], {}), **news.get(p["id"], {}), "id": p["id"], "kind": p["kind"], "name": p["name"], "on": p["on"]}
            last = _when(x.get("last_ok"))
            nxt = slot(p, now, 1) if p["at"] else max(now, last + timedelta(days=1)) if last else now
            x["next"] = nxt.astimezone().isoformat(timespec="minutes") if p["on"] else None
            x["late_after"] = (nxt + timedelta(seconds=LATE)).astimezone().isoformat(timespec="minutes") if p["on"] and x.get("ok") is not False else x.get("late_after")
            out.append(x)
        self.dir.mkdir(parents=True, exist_ok=True)
        _write(self.state, {"places": out})

    def overview(self) -> list[dict]:
        s = self.states()
        return [{**{k: v for k, v in p.items() if k != "path"}, "where": p.get("shown") or (p.get("path", "").split(":", 1)[-1] if p["kind"] == "s3" else p.get("path", "")), "kind_name": KINDS[p["kind"]],
                 **{k: s.get(p["id"], {}).get(k) for k in ("ok", "error", "last_ok", "next", "bytes", "copies", "limit", "drill_at", "drill_ok")}} for p in self.load()]

    def due(self, p: dict, x: dict, now: datetime) -> bool:
        tried, good = _when(x.get("at")), _when(x.get("last_ok"))
        if not p["on"]:
            return False
        if tried is None or tried > now or (good and good > now):  # never, or the clock was wrong
            return True
        if x.get("ok") is False and now - tried < timedelta(hours=1):
            return False
        if not p["at"]:
            return good is None or now - good >= timedelta(days=1)
        want = slot(p, now, -1)
        return want is not None and (good is None or good < want)

    # -- a place, whatever its kind
    def rclone(self, *a) -> str:
        r = subprocess.run([self.exe, "--config", str(self.config / "rclone.conf"), "--retries", "2", *a], capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, creationflags=self.pg.flags)
        if r.returncode == 3 and a[0] == "lsjson":
            return "[]"  # nothing was ever sent there, so there is no folder yet
        if r.returncode:
            raise Problem("the storage did not accept the request: " + (r.stderr.strip().splitlines() or ["no reason given"])[-1][:160])
        return r.stdout

    def cloud(self, method: str, path: str = "", body: dict | None = None) -> dict:
        """LARIS Cloud (src/api/cloud.py): the licence key opens it. It says what is there and gives a link for one file; what is in the file it cannot read, the key for that never leaves here."""
        env = self.settings.read_text(encoding="utf-8", errors="replace") if self.settings and self.settings.is_file() else ""
        base = (m := re.search(r"(?m)^LARIS_CLOUD_URL=['\"]?([^'\"\s]+)", env)) and m[1] or CLOUD
        key = self.pg.sql("select license_token from tenants where license_token is not null order by name limit 1")
        if not key:
            raise Problem("LARIS Cloud opens with your licence key. Activate it in LARIS first (Licence page)")
        q = urllib.request.Request(f"{base.rstrip('/')}/api/cloud/backups{path}", json.dumps(body).encode() if body else None, method=method,
                                   headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json", "User-Agent": "laris-enterprise"})
        try:
            with urllib.request.urlopen(q, timeout=60) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            try:
                raise Problem(str(json.loads(e.read())["error"]["message"])) from None
            except (ValueError, KeyError, TypeError):
                raise Problem(f"LARIS Cloud answered with an error ({e.code})") from None
        except (OSError, ValueError):
            raise Problem("LARIS Cloud did not answer. Is there internet here?") from None

    def box(self) -> str:
        """Copies that open with the same key belong together: a new computer with the old backup.key finds them again."""
        return hashlib.sha256(b"laris-backup-box:" + self.key.read_bytes().strip()).hexdigest()[:12]

    def room(self, name: str, need: int) -> None:
        """LARIS Cloud keeps a fixed amount: our oldest copies go to make place, never the newest one that is whole."""
        j = self.cloud("GET")
        free, mine = j["limit"] - j["used"], [f for f in j["files"] if f["box"] == self.box() and f["name"][:21] != name[:21]]
        for stamp in sorted({f["name"][:21] for f in mine})[:-1]:
            if free >= need:
                break
            for f in mine:
                if f["name"].startswith(stamp):
                    self.cloud("DELETE", f"/{f['box']}/{f['name']}")
                    free += f["size"]
        if free < need:
            raise Problem(f"there is no room: this copy is {size(need)}, LARIS Cloud keeps {size(j['limit'])}, and the newest copy there stays until the next one has arrived. "
                          "Leave photos and files out of this place, or choose another one for them")

    def fetch(self, url: str, method: str, f: Path) -> None:
        try:
            if method == "PUT":
                with open(f, "rb") as i, urllib.request.urlopen(urllib.request.Request(url, i, {"Content-Length": str(f.stat().st_size), "Content-Type": "application/octet-stream"}, method="PUT"), timeout=600):
                    return
            with urllib.request.urlopen(url, timeout=600) as r, open(f, "wb") as o:
                shutil.copyfileobj(r, o, 1 << 20)
        except OSError as e:
            raise Problem(f"the copy did not get through to LARIS Cloud ({getattr(e, 'code', '') or type(e).__name__})") from None  # not the link: whoever has it can use it

    def folder(self, p: dict) -> Path:
        if not (Path(p["path"]) / SEAL).is_file():
            raise Problem(f"the folder {p.get('shown') or p['path']} is not there. Is the disk plugged in, or the network drive connected?")
        return Path(p["path"])

    def names(self, p: dict) -> dict[str, int]:
        if p["kind"] == "folder":
            got = {f.name: f.stat().st_size for f in self.folder(p).iterdir() if f.is_file()}
        elif p["kind"] == "cloud":
            box = self.box()
            got = {f["name"]: f["size"] for f in self.cloud("GET")["files"] if f["box"] == box}
        else:
            got = {x["Name"]: x["Size"] for x in json.loads(self.rclone("lsjson", p["path"], "--files-only", "--no-modtime", "--no-mimetype") or "[]")}
        return {n: s for n, s in got.items() if NAME.match(n) and n.endswith(".enc")}

    def put(self, p: dict, f: Path) -> None:
        if p["kind"] == "folder":
            part = self.folder(p) / (f.name + ".part")
            shutil.copyfile(f, part)
            part.replace(part.with_name(f.name))
        elif p["kind"] == "cloud":
            n = f.stat().st_size
            self.room(f.name, n)
            self.fetch(self.cloud("POST", "", {"box": self.box(), "name": f.name, "size": n})["url"], "PUT", f)
        else:
            self.rclone("copyto", str(f), f"{p['path']}/{f.name}")

    def drop(self, p: dict, name: str) -> None:
        if p["kind"] == "cloud":
            self.cloud("DELETE", f"/{self.box()}/{name}")
        else:
            self.folder(p).joinpath(name).unlink(missing_ok=True) if p["kind"] == "folder" else self.rclone("deletefile", f"{p['path']}/{name}")

    def take(self, p: dict, name: str, to: Path) -> None:
        if p["kind"] == "cloud":
            self.fetch(self.cloud("GET", f"/{self.box()}/{name}")["url"], "GET", to)
        else:
            shutil.copyfile(self.folder(p) / name, to) if p["kind"] == "folder" else self.rclone("copyto", f"{p['path']}/{name}", str(to))

    # -- sending
    def extra(self, what: list[str], out: Path) -> bool:
        """The settings and the home page, which are not in the database. False: there is nothing to add."""
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            if "settings" in what and self.settings and self.settings.is_file():
                z.write(self.settings, "settings.env")
            if "site" in what and self.site and self.site.is_dir():
                for f in self.site.rglob("*"):
                    if f.is_file() and not f.is_symlink():
                        z.write(f, "site/" + f.relative_to(self.site).as_posix())
            return bool(z.namelist())

    def send(self, p: dict, dump_: Path, stamp: str, work: Path) -> dict:
        if not self.key.exists():
            raise Problem("there is no backup key, so nothing was sent")
        src = dump_
        if "files" not in p["what"]:
            src = work / "records.sql.gz"
            if not src.exists():
                without_files(dump_, src)
        extra, sent = work / "extra.zip", []
        for name, f in ((f"laris-{stamp}.sql.gz.enc", src), (f"laris-{stamp}.extra.zip.enc", self.extra(p["what"], extra) and extra)):
            if f:
                encrypt(f, work / name, self.key)
                self.put(p, work / name)
                sent.append((name, (work / name).stat().st_size))
                (work / name).unlink()
        there = self.names(p)
        if missing := [n for n, size in sent if there.get(n) != size]:
            raise Problem(f"the copy {missing[0]} did not arrive whole")
        for ending in REMOTE_NAME, r"\.extra\.zip\.enc":
            for n in prune(there, p["keep"], ending):
                self.drop(p, n)
                there.pop(n)
        c = self.cloud("GET") if p["kind"] == "cloud" else {}  # the space is for all copies of this customer, also those of another computer
        return {"bytes": c.get("used", sum(there.values())), "copies": sum(n.endswith(".sql.gz.enc") for n in there), "limit": c.get("limit")}

    def run(self, which: list[str] | None = None) -> list[tuple[dict, str | None]]:
        """One dump for all, sent in the owner's order; a place that fails does not hold up the next. which: ids; None: what is due. -> [(place, what went wrong)]"""
        s, now = self.states(), datetime.now()
        todo = [p for p in self.load() if (p["id"] in which if which is not None else self.due(p, s.get(p["id"], {}), now))]
        if not todo:
            return []
        self.dir.mkdir(parents=True, exist_ok=True)
        t0, stamp, out = time.time(), f"{now:%Y%m%d-%H%M%S}", []
        m = {"at": "", "ok": False, "step": "dump", "error": None, "local_ok": False, "remote_configured": any(p["kind"] != "here" and p["on"] for p in self.load()), "bytes": 0, "seconds": 0, "method": "openssl"}
        with tempfile.TemporaryDirectory(dir=self.dir, prefix="work-") as d:
            work = Path(d)
            try:
                here = any(p["kind"] == "here" for p in todo)
                f = dump(self.pg, (self.dir if here else work) / f"laris-{stamp}.sql.gz")
                m.update(local_ok=True, bytes=f.stat().st_size, step="send")
            except Exception as e:
                m["error"] = _short(e)
                out = [(p, m["error"]) for p in todo]
                self.note(**{p["id"]: {"at": _iso(), "ok": False, "error": m["error"]} for p in todo})
                raise
            else:
                for p in todo:
                    try:
                        if p["kind"] == "here":
                            self.tidy(p["keep"])
                            got = list(self.dir.glob("laris-*.sql.gz"))
                            news = {"bytes": sum(x.stat().st_size for x in got), "copies": len(got)}
                        else:
                            news = self.send(p, f, stamp, work)
                        out.append((p, None))
                        self.note(**{p["id"]: {"at": _iso(), "last_ok": _iso(), "ok": True, "error": None, **news}})
                    except Exception as e:
                        out.append((p, _short(e)))
                        self.note(**{p["id"]: {"at": _iso(), "ok": False, "error": _short(e)}})
                bad = [e for _, e in out if e]
                m.update(ok=not bad, error=bad[0] if bad else None, step="send" if bad else "done")
            finally:
                m.update(at=_iso(), seconds=round(time.time() - t0))
                _write(self.dir / ".last-run.json", m)
        return out

    def local(self) -> Path:
        """A copy on this computer, now: before an update, a repair or the end."""
        self.run(["here"])
        return max((f for f in self.dir.glob("laris-*.sql.gz") if NAME.fullmatch(f.name[:-7])), key=lambda f: f.name)

    def tidy(self, keep: int) -> None:
        for n in prune([p.name for p in self.dir.iterdir()], keep, LOCAL_NAME):
            (self.dir / n).unlink(missing_ok=True)
        now = time.time()
        for p in self.dir.iterdir():
            old = now - p.stat().st_mtime
            if old > DAY and p.is_dir() and p.name.startswith("work-"):
                shutil.rmtree(p, ignore_errors=True)
            elif old > DAY and p.name.startswith("laris-") and p.name.endswith((".part", ".enc")) or old > max(keep, 7) * DAY and p.name.startswith(("laris-before-restore-", "laris-from-")):
                p.unlink(missing_ok=True)

    # -- proof, and getting one back
    def newest(self, p: dict) -> str:
        names = sorted(n for n in self.names(p) if n.endswith(".sql.gz.enc"))
        if not names:
            raise Problem(f"there is no copy in {p['name']} yet")
        return names[-1]

    def drill_due(self) -> dict | None:
        s, now = self.states(), datetime.now()
        for p in self.load():
            x = s.get(p["id"], {})
            at = _when(x.get("drill_at"))
            if p["kind"] != "here" and p["on"] and x.get("last_ok") and (at is None or at > now or now - at > timedelta(days=30 if x.get("drill_ok") is not False else 1)):
                return p
        return None

    def drill(self, p: dict) -> str:
        """Proof that the copies in a place restore: fetch the newest, open it, load it into a scratch database and compare the row counts with the live one."""
        t0, copy, error = time.time(), "", None
        scratch = f"laris_drill_{int(t0)}_{os.getpid()}"  # its own: the monthly test and the owner's Test button can run at the same time
        try:
            if p["kind"] == "here":
                raise Problem("this tests a copy outside this computer")
            copy = self.newest(p)
            with tempfile.TemporaryDirectory(dir=self.dir, prefix="work-") as d:
                a, b = Path(d) / "copy.enc", Path(d) / "copy.sql.gz"
                self.take(p, copy, a)
                decrypt(a, b, self.key)
                check_dump(b)
                self._sweep(t0)
                load(self.pg, b, scratch)
            try:
                self._compare(scratch)
            finally:
                self.pg.sql(f"drop database if exists {scratch}", "postgres")
            return f"The copy {copy} in {p['name']} restores."
        except Exception as e:
            error = _short(e)
            raise
        finally:
            _write(self.dir / ".last-drill.json", {"at": _iso(), "ok": error is None, "error": error, "seconds": round(time.time() - t0), "copy": copy})
            self.note(**{p["id"]: {"drill_at": _iso(), "drill_ok": error is None}})

    def _sweep(self, now: float) -> None:
        """Scratch databases of tests that were cut off, for example by a power cut. A younger one may still be in use."""
        for name in self.pg.sql("select datname from pg_database where datname ~ '^laris_drill_[0-9]+_[0-9]+$'", "postgres").split():
            if now - int(name.split("_")[2]) > DAY:
                self.pg.sql(f"drop database if exists {name} with (force)", "postgres")

    def _compare(self, scratch: str) -> None:
        q = "select count(*) from information_schema.tables where table_schema = 'public'"
        live, copy = int(self.pg.sql(q)), int(self.pg.sql(q, scratch))
        if copy < 1 or copy < live * 9 // 10:
            raise Problem(f"the copy has {copy} tables, LARIS has {live}")
        for t in "tenants", "users", "parties", "documents":  # the live data moves on after the copy: within a tenth is fine
            live, copy = int(self.pg.sql(f"select count(*) from {t}")), int(self.pg.sql(f"select count(*) from {t}", scratch))
            if not live * 9 // 10 <= copy <= live * 11 // 10 + 5:
                raise Problem(f"{t}: {copy} rows in the copy, {live} in LARIS")

    def get(self, p: dict) -> list[Path]:
        """The newest copy from a place, opened, into the backups folder: from there it can be put back."""
        if p["kind"] == "here":
            raise Problem("the copies on this computer are in the backups folder already")
        there, name, out = self.names(p), self.newest(p), []
        with tempfile.TemporaryDirectory(dir=self.dir, prefix="work-") as d:
            for n in (name, name.replace(".sql.gz.enc", ".extra.zip.enc")):
                if n in there:
                    self.take(p, n, Path(d) / n)
                    decrypt(Path(d) / n, Path(d) / "open", self.key)
                    if n == name:
                        check_dump(Path(d) / "open")
                    to = self.dir / f"laris-from-{p['id']}-{n[6:-4]}"
                    (Path(d) / "open").replace(to)
                    out.append(to)
        return out

    # -- changing the list
    def add(self, kind: str, name: str, path: str, secret: dict | None = None, **choices) -> dict:
        places = self.load()
        name = (name or KINDS[kind]).strip()[:60]
        if kind == "cloud" and (p := next((p for p in places if p["kind"] == "cloud"), None)):
            raise Problem(f"{p['name']} is in your list already.")
        if any(p["name"].lower() == name.lower() for p in places):
            raise Problem(f"There is a place called {name} already. Give this one another name.")
        pid = next(f"{kind}{n}" for n in range(1, 99) if f"{kind}{n}" not in {p["id"] for p in places})
        p = {"id": pid, "kind": kind, "name": name, "on": True, "at": [], "days": [], "what": ["files"], "keep": 90, "path": path, **choices}
        if kind == "folder":
            to = Path(path)
            if not to.is_absolute():
                raise Problem("Give the whole path of the folder.")
            if to.resolve().is_relative_to(self.dir.resolve()) or not to.is_dir():
                raise Problem(f"The folder {choices.get('shown') or path} does not exist, or it is where LARIS keeps its own copies. Make another one first, best on another disk.")
            (to / SEAL).write_text("LARIS sends encrypted backups to this folder. Keep this file: it tells LARIS that the disk is there.\n", encoding="utf-8")
        elif kind == "s3":
            conf = self.config / "rclone.conf"
            old = conf.read_text(encoding="utf-8") if conf.exists() else ""
            self.keep(conf, old + f"\n[{pid}]\ntype = s3\nprovider = Other\naccess_key_id = {secret['id']}\nsecret_access_key = {secret['key']}\nendpoint = {secret['endpoint']}\n")
            p["path"] = f"{pid}:{path}/laris"
        if not self.key.exists():
            self.keep(self.key, secrets.token_hex(48))
        try:
            self.names(p)  # does it answer? Before it is in the list
        except Problem:
            self._forget(p)
            raise
        self.save([*places, p])
        return p

    def _forget(self, p: dict) -> None:
        """The keys of a storage we no longer send to."""
        conf = self.config / "rclone.conf"
        if p["kind"] == "s3" and conf.exists():
            self.keep(conf, re.sub(rf"(?ms)^\[{p['id']}\]$.*?(?=^\[|\Z)", "", conf.read_text(encoding="utf-8")))

    def change(self, p: dict, move: str = "", **new) -> None:
        places = self.load()
        i = next(n for n, x in enumerate(places) if x["id"] == p["id"])
        if p["kind"] == "here" and (new.get("on") is False or "what" in new):
            raise Problem("This computer always keeps a whole copy: updates and repairs need it. You can choose its times and how long it keeps them.")
        if new.get("name", p["name"]).lower() != p["name"].lower() and any(x["name"].lower() == new["name"].lower() for x in places):
            raise Problem(f"There is a place called {new['name']} already.")
        places[i] = {**places[i], **new}
        if move:
            x = places.pop(i)
            places.insert({"up": max(0, i - 1), "down": i + 1, "first": 0}[move], x)
        self.save(places)

    def remove(self, p: dict) -> None:
        if p["kind"] == "here":
            raise Problem("This computer always keeps a copy: updates and repairs need it.")
        self.save([x for x in self.load() if x["id"] != p["id"]])
        self._forget(p)


def _short(e: Exception) -> str:
    return " ".join(str(e).split())[:200] or type(e).__name__


# ---- the `places` command, the same in laris.cmd, laris.ps1 and laris.sh
def _times(v: str) -> list[str]:
    if v in ("", "daily", "any"):
        return []
    out = []
    for t in v.replace(" ", ",").split(","):
        if t:
            if not re.fullmatch(r"([01]?\d|2[0-3]):[0-5]\d", t):
                raise Problem(f"{t} is not a time. Write times like 03:00,15:30.")
            out.append(t.zfill(5))
    return sorted(set(out))[:24]


def _words(v: str, known, none: str) -> list[str]:
    got = [] if v in ("", none) else [x for x in v.lower().replace(" ", ",").split(",") if x]
    if bad := [x for x in got if x not in known]:
        raise Problem(f"{bad[0]} is not known here. Choose from {', '.join(known)}, or {none}.")
    return [x for x in known if x in got]


def size(n) -> str:
    return "" if n is None else f"{n / 1024 ** 3:.1f} GB" if n >= 1024 ** 3 else f"{n / 1024 ** 2:.0f} MB" if n >= 1024 ** 2 else f"{max(1, round(n / 1024))} KB"


def plan(p: dict) -> str:
    """When a place gets its copies, in words."""
    days = "on " + ", ".join(d.capitalize() for d in p["days"]) if p["days"] else "every day"
    return "off" if not p["on"] else f"{days} at {', '.join(p['at'])}" if p["at"] else "once a day" if not p["days"] else days


def cli(b: Places, argv: list[str], tool: str = "laris", say=print) -> int:
    p = argparse.ArgumentParser(prog=f"{tool} places", allow_abbrev=False, description="Where copies of your data go, when, with what in them, and in which order. Copies outside this computer are encrypted first.")
    p.add_argument("--json", action="store_true")
    sub = p.add_subparsers(dest="do", metavar="what")
    for name, text in {"add": "add a place: add folder NAME --path FOLDER, add s3 NAME (asks for the storage's address and keys), or add cloud (LARIS Cloud, 1 GB for nothing; your licence key opens it)", "change": "change its times, what is in the copies, how long they stay, its name or its turn",
                       "remove": "stop sending copies there; the ones that are there stay", "run": "send a copy now, to one place or to all", "test": "prove that the newest copy there can be put back, without touching your data",
                       "get": "fetch the newest copy from there into the backups folder, to put it back"}.items():
        c = sub.add_parser(name, help=text, description=text, allow_abbrev=False)
        if name == "add":
            c.add_argument("kind", choices=[k for k in KINDS if k != "here"])
        c.add_argument("name", nargs="?" if name in ("add", "run") else None, default="")
        if name in ("add", "change"):
            c.add_argument("--at", metavar="TIMES", help="for example 03:00,15:30; daily: once a day at any time")
            c.add_argument("--days", metavar="DAYS", help="for example mon,wed,fri; every: every day")
            c.add_argument("--what", metavar="PARTS", help="beside your records: files,settings,site; records: nothing else")
            c.add_argument("--keep", type=int, metavar="DAYS", help="how long copies stay there; the newest seven always do")
        if name == "add":
            c.add_argument("--path", default="")
        if name == "change":
            c.add_argument("--name", dest="new", metavar="NAME")
            c.add_argument("--move", choices=["up", "down", "first"])
            c.add_argument("--on", dest="on", action="store_const", const=True)
            c.add_argument("--off", dest="on", action="store_const", const=False)
    try:
        a = p.parse_args(argv)
    except SystemExit as e:
        return int(e.code or 0)
    choices = {}
    if a.do in ("add", "change"):
        for k, f in (("at", _times), ("days", lambda v: _words(v, DAYS, "every")), ("what", lambda v: _words(v, tuple(WHAT), "records"))):
            if getattr(a, k) is not None:
                choices[k] = f(getattr(a, k))
        if a.keep is not None:
            if not 1 <= a.keep <= 3650:
                raise Problem("Copies can stay between 1 and 3650 days.")
            choices["keep"] = a.keep
    if a.do is None:
        if a.json:
            say(json.dumps({"places": b.overview(), "key": b.key.exists()}))
            return 0
        for n, x in enumerate(b.overview(), 1):
            say(f"{n}. {x['name']}" + (f" ({x['where']})" if x["where"] else "") + f": {plan(x)}, records" + "".join(f", {WHAT[w]}" for w in x["what"]) + f"; kept {x['keep']} days")
            last = _when(x["last_ok"])
            say("   " + (f"last copy {last:%d %b %Y, %H:%M}" if last else "no copy yet") + (f"; {x['copies']} copies, {size(x['bytes'])}" if x["copies"] else "") + (f"; PROBLEM: {x['error']}" if x["ok"] is False else ""))
        return 0
    if a.do == "add":
        e = os.environ.get
        shown = {}
        if a.kind == "s3":
            v = [e(f"OFFSITE_{k}", "").strip() for k in ("ENDPOINT", "BUCKET", "KEY_ID", "SECRET")]
            if not all(v):
                raise Problem("The storage's address, bucket name, access key id and secret access key are all needed (OFFSITE_ENDPOINT, OFFSITE_BUCKET, OFFSITE_KEY_ID, OFFSITE_SECRET).")
            if re.search(r"[\s'\[\]]", "".join(v)) or not re.match(r"https?://", v[0]):
                raise Problem("The storage's address starts with https://, and none of these values can contain spaces or quotes.")
            new = b.add("s3", a.name, v[1].strip("/"), {"endpoint": v[0], "id": v[2], "key": v[3]}, **choices)
        elif a.kind == "cloud":
            new = b.add("cloud", a.name, "", **choices)
            if old := sum(f["box"] != b.box() and f["name"].endswith(".sql.gz.enc") for f in b.cloud("GET")["files"]):
                say(f"LARIS Cloud also holds {old} {'copy' if old == 1 else 'copies'} made with another backup key: another computer of yours, or this one before it was set up again. "
                    "To open those, put that backup.key file into backup-config first.")
        else:
            if e("LARIS_PLACE_SHOWN"):
                shown = {"shown": e("LARIS_PLACE_SHOWN")}  # Docker: the folder of this computer has another name inside
            new = b.add("folder", a.name, a.path, **shown, **choices)
        say(f"== Sending a first copy to {new['name']}")
        if why := b.run([new["id"]])[0][1]:
            b.remove(new)
            raise Problem(f"{new['name']} was not added, because the first copy failed: {why}")
        say(f"{new['name']} gets a copy {plan(new)}. Copies are encrypted with {b.key.name}.")
        say("COPY that key file (backup-config, backup.key) somewhere safe OUTSIDE this computer now, for example into a password manager. Without it the copies cannot be opened.")
        return 0
    if a.do == "run":
        which = [b.find(a.name)["id"]] if a.name else [x["id"] for x in b.load() if x["on"]]
        say("== Backing up")
        done = b.run(which)
        for x, why in done:
            say(f"{x['name']}: " + (f"failed, {why}" if why else "done"))
        return int(any(why for _, why in done))
    x = b.find(a.name)
    if a.do == "change":
        if a.new is not None:
            choices["name"] = a.new.strip()[:60] or x["name"]
        if a.on is not None:
            choices["on"] = a.on
        b.change(x, a.move or "", **choices)
        x = next(y for y in b.load() if y["id"] == x["id"])
        say(f"{x['name']}: {plan(x)}.")
    elif a.do == "remove":
        b.remove(x)
        say(f"No more copies go to {x['name']}. The ones that are there stay until you delete them.")
    elif a.do == "test":
        say("== Testing the newest copy")
        say(b.drill(x))
    elif a.do == "get":
        say(f"== Fetching the newest copy from {x['name']}")
        for f in b.get(x):
            say(f"{f.name} is in the backups folder now.")
        if "files" not in x["what"]:
            say("This place keeps no photos and files: when you put this copy back, they are gone.")
    return 0


# ---- inside the backup container of the Docker edition
class BoxPg:
    flags = 0

    def __init__(self):
        u = urlsplit(os.environ["DATABASE_URL"])
        self._env = {"PGHOST": u.hostname, "PGPORT": str(u.port or 5432), "PGUSER": unquote(u.username or ""), "PGPASSWORD": unquote(u.password or ""), "PGCLIENTENCODING": "UTF8", "PGCONNECT_TIMEOUT": "10"}

    def env(self) -> dict[str, str]:
        return {**os.environ, **self._env}

    def cmd(self, name: str, *a: str) -> list[str]:
        return [name, *a]

    def sql(self, q: str, database: str = "laris") -> str:
        r = subprocess.run(["psql", "-X", "-Atq", "-v", "ON_ERROR_STOP=1", "-d", database, "-c", q], env=self.env(), capture_output=True, text=True, stdin=subprocess.DEVNULL)
        if r.returncode:
            raise Problem("the database refused: " + (r.stderr.strip().splitlines() or ["no reason given"])[0][:200])
        return r.stdout.strip()


def box() -> int:
    """backups.py loop | the words after `places`"""
    os.umask(0o077)
    if tz := os.environ.get("LARIS_TZ"):
        os.environ["TZ"] = tz  # the owner's clock, not the container's
        time.tzset()

    def days(k):
        return int(os.environ.get(k) or 90)
    b = Places(BoxPg(), Path("/backups"), Path("/config"), os.environ.get("BACKUP_REMOTE", ""), "rclone", days("BACKUP_KEEP_LOCAL_DAYS"), days("BACKUP_KEEP_REMOTE_DAYS"), Path("/laris/.env"), Path("/laris/site"))
    while sys.argv[1:] == ["loop"]:
        try:
            if subprocess.run(["pg_isready", "-q"], env=b.pg.env()).returncode == 0:
                if tick(b, lambda t: print(f"{_iso()} {t}", flush=True)):
                    return 1  # a disk that was plugged in again shows only after the container starts anew, which Docker does by itself
        except (Problem, OSError, subprocess.SubprocessError) as e:  # tried again in an hour; the health check shows it
            print(f"{_iso()} backup failed: {e}", flush=True)
        time.sleep(60)
    try:
        if sys.argv[1:] == ["local"]:
            print(b.local())
            return 0
        if sys.argv[1:] not in ([], ["--json"]) and not b.list.exists() and not {"-h", "--help"} & set(sys.argv):
            b.save(b.load())  # from now on this file does the daily work as well, not backup.sh
        return cli(b, sys.argv[1:])
    except (Problem, OSError, subprocess.SubprocessError) as e:
        print(f"ERROR: {e}", flush=True)
        return 1


def tick(b: Places, log) -> bool:
    """What is due now: copies, then at most one restore test. Called every minute. True: a folder could not be reached."""
    lost = False
    for p, why in b.run():
        lost |= bool(why) and p["kind"] == "folder"
        log(f"backup to {p['name']}" + (f" failed: {why}" if why else ": done"))
    if p := b.drill_due():
        try:
            log(f"restore test: {b.drill(p)}")
        except (Problem, OSError, subprocess.SubprocessError) as e:
            log(f"restore test failed: {e}")
    return lost


if __name__ == "__main__":
    sys.exit(box())
