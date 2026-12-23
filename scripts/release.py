"""Signed releases for LARIS Enterprise. A customer's `laris.sh update` refuses a file that was not signed by the vendor key it already trusts
(the same Ed25519 key that signs licences: LICENSE_PUBLIC_KEY), so a tampered or fake download is never installed.
  python scripts/release.py make [--out dist] [--key ~/.laris/license_private.pem]   run by the vendor on a clean checkout: writes laris-<version>.tar.gz and .sig
  python scripts/release.py sign <LARIS-Enterprise-2026.0.0.ALPHA.exe> [--key ...]                run by the vendor on the Windows program CI built: writes <file>.sig
  python scripts/release.py verify <file> <file.sig>                                  run inside the app container; exit 0 only for a genuine file
The signature covers the version and the SHA-256 of the whole file."""
import base64
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
HEAD = b"LARIS-RELEASE\n"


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


def make(out: Path, key_path) -> Path:
    from issue_license import DEFAULT_KEY, load_private
    version = (ROOT / "VERSION").read_text().strip()
    if subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip():
        sys.exit("the checkout has uncommitted changes: release from a clean commit")
    out.mkdir(parents=True, exist_ok=True)
    tar = out / f"laris-{version}.tar.gz"
    subprocess.run(["git", "archive", "--format=tar.gz", f"--prefix=laris-{version}/", "-o", str(tar), "HEAD"], cwd=ROOT, check=True)
    (out / (tar.name + ".sig")).write_text(json.dumps(sign_file(load_private(key_path or DEFAULT_KEY), tar, version)))
    return tar


def main(a) -> int:
    if a[:1] == ["make"]:
        out = Path(a[a.index("--out") + 1]) if "--out" in a else ROOT / "dist"
        key = Path(a[a.index("--key") + 1]) if "--key" in a else None
        sys.path.insert(0, str(ROOT / "scripts"))
        print("wrote", make(out, key))
        return 0
    if a[:1] == ["sign"] and len(a) in (2, 4):
        sys.path.insert(0, str(ROOT / "scripts"))
        from issue_license import DEFAULT_KEY, load_private
        exe = Path(a[1])
        m = re.fullmatch(r"LARIS-Enterprise-(\d+(?:\.\d+){1,2}(?:\.(?:ALPHA|BETA|RC))?)\.exe", exe.name)
        if not m:
            sys.exit("the version is read from the file name: LARIS-Enterprise-<version>.exe")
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
