"""scripts/release.py: only a file signed by the vendor key is accepted."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import release  # noqa: E402

BASH = shutil.which("bash")
KEY, OTHER = Ed25519PrivateKey.generate(), Ed25519PrivateKey.generate()


def make(tmp_path, data=b"release bytes"):
    f = tmp_path / "laris-2.0.0.tar.gz"
    f.write_bytes(data)
    return f, release.sign_file(KEY, f, "2.0.0")


def test_a_genuine_file_passes(tmp_path):
    f, sig = make(tmp_path)
    assert release.check_file(KEY.public_key(), f, sig) is None


def test_a_changed_file_a_foreign_key_and_a_changed_version_are_refused(tmp_path):
    f, sig = make(tmp_path)
    assert "damaged" in release.check_file(KEY.public_key(), (f.write_bytes(b"tampered") and f), sig)
    f, sig = make(tmp_path)
    assert "not from the LARIS" in release.check_file(OTHER.public_key(), f, sig)
    assert "not from the LARIS" in release.check_file(KEY.public_key(), f, {**sig, "version": "9.9.9"})  # a downgrade or relabel cannot reuse a signature
    assert "not readable" in release.check_file(KEY.public_key(), f, {"version": "x"})
    assert "not readable" in release.check_file(KEY.public_key(), f, json.loads('{"version":"1","sha256":"a","sig":"!!"}'))


@pytest.fixture(scope="module")
def run_file(tmp_path_factory):
    """The one file for Linux, made of a small stand-in for the program."""
    d = tmp_path_factory.mktemp("rel")
    root = d / "repo"
    for p in release.PARTS:
        if "." in p or p.isupper() or p == "Dockerfile":
            (root / p).parent.mkdir(parents=True, exist_ok=True)
            (root / p).write_text("x\n")
        else:
            (root / p).mkdir(parents=True)
            (root / p / "f").write_text("x\n")
    (root / "VERSION").write_text("2026.9.9\n")
    (root / "enterprise" / "laris.sh").write_bytes(b'echo "STARTED $*"; cat "$(dirname "$0")/license_public.key"; echo; cat "$(dirname "$0")/../src/license_public.key"; exit 5\n')
    shutil.copy(release.ROOT / "enterprise" / "run-head.sh", root / "enterprise" / "run-head.sh")
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.test", "-c", "core.autocrlf=false"]
    for c in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "x"]):
        subprocess.run([*git, *c], cwd=root, check=True, capture_output=True)
    old, release.ROOT = release.ROOT, root
    try:
        return release.linux(d / "out", "A" * 43 + "=")
    finally:
        release.ROOT = old


@pytest.mark.skipif(not BASH, reason="needs bash")
def test_the_one_file_for_linux(run_file, tmp_path):
    def run(f, *a):  # `uname` says Linux also where the test runs in Git Bash
        return subprocess.run([BASH, "-c", 'uname() { echo Linux; }; export -f uname; exec bash "$@"', "x", f.as_posix(), *a], capture_output=True, text=True)
    assert run_file.name == "LARIS-Enterprise-2026.9.9-linux.run"
    assert "is whole: LARIS Enterprise 2026.9.9" in run(run_file, "--check").stdout
    p = run(run_file, "--folder", "/srv/laris")
    assert p.stdout.splitlines() == ["STARTED setup --folder /srv/laris", "A" * 43 + "=", "A" * 43 + "="]  # the setup's copy and the one the program trusts and p.returncode == 5
    raw = run_file.read_bytes()
    for name, bad in {"cut.run": raw[:-20], "changed.run": raw[:-300] + b"\0" + raw[-299:]}.items():  # half a download, one other byte
        (tmp_path / name).write_bytes(bad)
        p = run(tmp_path / name)
        assert p.returncode == 1 and "damaged" in p.stderr and "STARTED" not in p.stdout


def test_the_parts_are_those_of_the_tool():
    sh = (release.ROOT / "enterprise" / "laris.sh").read_text(encoding="utf-8")
    names = re.search(r"^code_files=\((.*?)\)", sh, re.M)[1].split() + re.search(r"^code_dirs=\((.*?)\)", sh, re.M)[1].split()
    assert set(names) <= set(release.PARTS) and all((release.ROOT / p).exists() for p in release.PARTS)


def test_newest_lets_only_well_formed_facts_through(tmp_path):
    import http.server
    import threading
    from functools import partial
    folder = tmp_path / "download" / "enterprise"
    folder.mkdir(parents=True)
    quiet = type("Quiet", (http.server.SimpleHTTPRequestHandler,), {"log_message": lambda *a: None})
    web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), partial(quiet, directory=str(tmp_path)))
    threading.Thread(target=web.serve_forever, daemon=True).start()
    good = {"name": "LARIS-Enterprise-2026.0.5.ALPHA-linux.run", "size": 12, "sha256": "a" * 64, "sig": {"version": "2026.0.5.ALPHA", "sha256": "a" * 64, "sig": "x\ny", "more": 1}}

    def look(version="2026.0.5.ALPHA", **change):
        (folder / "latest.json").write_text(json.dumps({"version": version, "files": [{"name": "LARIS-Enterprise-2026.0.5.ALPHA-Setup.exe"}, good | change]}))
        return release.newest(f"http://127.0.0.1:{web.server_port}/", "-linux.run")
    try:
        got = look()
        assert got[:4] == ["2026.0.5.ALPHA", good["name"], "12", "a" * 64] and len(got) == 5
        assert "\n" not in got[4] and json.loads(got[4]) == {k: good["sig"][k] for k in ("version", "sha256", "sig")}
        assert look(sig=None)[4] == ""
        for bad in ({"version": "1.0;reboot"}, {"name": "../x-linux.run"}, {"sha256": "$(reboot)"}, {"size": "1;reboot"}):
            with pytest.raises((ValueError, StopIteration)):
                look(**bad)
    finally:
        web.shutdown()
        web.server_close()
