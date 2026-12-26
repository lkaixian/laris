"""Signed releases for LARIS Enterprise. A customer's `laris.sh update` refuses a file that was not signed by the vendor key it already trusts
(the same Ed25519 key that signs licences: LICENSE_PUBLIC_KEY), so a tampered or fake download is never installed.
  python scripts/release.py make [--out dist] [--key ~/.laris/license_private.pem]   run by the vendor on a clean checkout: writes laris-<version>.tar.gz and .sig
  python scripts/release.py linux [--out dist] [--public-key <text>]                  builds the one file for Linux, LARIS-Enterprise-<version>-linux.run, not signed yet. The licence public key goes in:
                                                                                      it can only check licences, never make one
  python scripts/release.py sign <LARIS-Enterprise-2026.0.0.ALPHA.exe or -linux.run> [--key ...]  run by the vendor on a setup file CI built: writes <file>.sig
  python scripts/release.py newest <address of our site> <ending>                      run inside the app container by `laris update`: version, name, size, SHA-256 and signature of the newest
                                                                                      file, a line each, empty without a signature
  python scripts/release.py verify <file> <file.sig>                                  run inside the app container; exit 0 only for a genuine file
The signature covers the version and the SHA-256 of the whole file."""
import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
HEAD = b"LARIS-RELEASE\n"
VERSION = r"\d+(?:\.\d+){1,2}(?:\.(?:ALPHA|BETA|RC))?"
# what a server needs; the same names as code_dirs and code_files in enterprise/laris.sh
PARTS = "src db scripts web config docs knowledge enterprise Dockerfile docker-compose.yml .dockerignore VERSION requirements.txt run.sh LICENSE".split()


def digest(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def message(version: str, sha: str) -> bytes:
    return HEAD + version.encode() + b"\n" + sha.encode()


def sign_file(private, path, version: str) -> dict:
    sha = digest(path)
    return {"version": version, "sha256": sha, "sig": base64.b64encode(private.sign(message(version, sha))).decode()}


def check_file(public, path, sig: dict) -> str | None:
    """None when genuine, else why not."""
    from cryptography.exceptions import InvalidSignature
    try:
        version, sha, raw = str(sig["version"]), str(sig["sha256"]), base64.b64decode(sig["sig"], validate=True)
    except (KeyError, ValueError, TypeError):
        return "the signature file is not readable"
    if digest(path) != sha:
        return "the file does not match its signature (damaged or changed)"
    try:
        public.verify(raw, message(version, sha))
    except InvalidSignature:
        return "the signature is not from the LARIS release key"
    return None


def pack(out: Path, public_key: str = "") -> Path:
    """The committed program as laris-<version>.tar.gz."""
    version = (ROOT / "VERSION").read_text().strip()
    if subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip():
        sys.exit("the checkout has uncommitted changes: release from a clean commit")
    out.mkdir(parents=True, exist_ok=True)
    tar = out / f"laris-{version}.tar.gz"
    with tempfile.TemporaryDirectory() as d:
        key = Path(d) / "license_public.key"
        key.write_text(public_key)
        # src/: what the program itself trusts, before any setting. enterprise/: what the installers read
        extra = [x for where in ("src", "enterprise") for x in (f"--prefix=laris-{version}/{where}/", f"--add-file={key}")] if public_key else []
        # LF in every file, also when this runs on Windows
        subprocess.run(["git", "-c", "core.autocrlf=false", "archive", "--format=tar.gz", *extra, f"--prefix=laris-{version}/", "-o", str(tar.resolve()), "HEAD", *PARTS], cwd=ROOT, check=True)
    return tar


def make(out: Path, key_path) -> Path:
    from issue_license import DEFAULT_KEY, load_private
    private = load_private(key_path or DEFAULT_KEY)
    tar = pack(out, base64.b64encode(private.public_key().public_bytes_raw()).decode())  # an update stays locked to the key that signed it
    (out / (tar.name + ".sig")).write_text(json.dumps(sign_file(private, tar, (ROOT / "VERSION").read_text().strip())))
    return tar


def linux(out: Path, public_key: str) -> Path:
    """One file: enterprise/run-head.sh, then the packed program."""
    if not re.fullmatch(r"[A-Za-z0-9+/]{43}=", public_key):
        sys.exit("the licence public key is needed (--public-key or LARIS_LICENSE_PUBLIC_KEY): 44 letters and digits ending in =")
    version = (ROOT / "VERSION").read_text().strip()
    with tempfile.TemporaryDirectory() as d:
        return wrap(out, version, pack(Path(d), public_key).read_bytes())


def wrap(out: Path, version: str, packed: bytes) -> Path:
    head = (ROOT / "enterprise" / "run-head.sh").read_text(encoding="utf-8")
    head = head.replace("@VERSION@", version).replace("@SUM@", hashlib.sha256(packed).hexdigest()).replace("@SKIP@", str(head.count("\n") + 1))
    out.mkdir(parents=True, exist_ok=True)
    run = out / f"LARIS-Enterprise-{version}-linux.run"
    run.write_bytes(head.encode() + packed)
    run.chmod(0o755)
    return run


def newest(site: str, ending: str) -> list[str]:
    """Only names, numbers and one line of JSON of the right form get through: the caller is a shell script. Whether the file is ours is checked later, with `verify`."""
    from urllib.request import Request, urlopen
    with urlopen(Request(site.rstrip("/") + "/download/enterprise/latest.json", headers={"User-Agent": "laris-enterprise"}), timeout=30) as r:
        m = json.loads(r.read(100_000))
    if not re.fullmatch(VERSION, str(m["version"])):
        raise ValueError("version")
    f = next(f for f in m["files"] if f["name"] == f"LARIS-Enterprise-{m['version']}{ending}")
    if not re.fullmatch(r"[0-9a-f]{64}", f["sha256"]):
        raise ValueError("sha256")
    sig = f.get("sig")
    return [m["version"], f["name"], str(int(f["size"])), f["sha256"], json.dumps({k: str(sig[k]) for k in ("version", "sha256", "sig")}) if sig else ""]


def main(a) -> int:
    if a[:1] == ["newest"] and len(a) == 3:
        try:
            print("\n".join(newest(a[1], a[2])))
        except (OSError, ValueError, KeyError, TypeError, StopIteration, AttributeError) as e:
            print(f"no version could be read from {a[1]} ({type(e).__name__})", file=sys.stderr)
            return 1
        return 0
    if a[:1] == ["make"]:
        out = Path(a[a.index("--out") + 1]) if "--out" in a else ROOT / "dist"
        key = Path(a[a.index("--key") + 1]) if "--key" in a else None
        sys.path.insert(0, str(ROOT / "scripts"))
        print("wrote", make(out, key))
        return 0
    if a[:1] == ["linux"]:
        out = Path(a[a.index("--out") + 1]) if "--out" in a else ROOT / "dist"
        print("wrote", linux(out, (a[a.index("--public-key") + 1] if "--public-key" in a else os.environ.get("LARIS_LICENSE_PUBLIC_KEY", "")).strip()))
        return 0
    if a[:1] == ["sign"] and len(a) in (2, 4):
        sys.path.insert(0, str(ROOT / "scripts"))
        from issue_license import DEFAULT_KEY, load_private
        exe = Path(a[1])
        m = re.fullmatch(rf"LARIS-Enterprise-({VERSION})(?:\.exe|-linux\.run)", exe.name)
        if not m:
            sys.exit("the version is read from the file name: LARIS-Enterprise-<version>.exe or LARIS-Enterprise-<version>-linux.run")
        sig = exe.with_name(exe.name + ".sig")
        sig.write_text(json.dumps(sign_file(load_private(Path(a[3]) if len(a) == 4 else DEFAULT_KEY), exe, m[1])))
        print("wrote", sig)
        return 0
    if a[:1] == ["verify"] and len(a) == 3:
        from src import license as lic
        key = lic.public_key() if lic.configured() else None
        if key is None:
            print("no licence public key is configured here, so a release cannot be verified", file=sys.stderr)
            return 2
        try:
            why = check_file(key, a[1], json.loads(Path(a[2]).read_text()))
        except (OSError, ValueError) as e:
            why = f"cannot read the files ({type(e).__name__})"
        print("ok: genuine LARIS release" if why is None else f"REFUSED: {why}", file=sys.stderr if why else sys.stdout)
        return 0 if why is None else 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
