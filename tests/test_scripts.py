"""The shell scripts an owner runs on the server are not exercised by the app's tests, so at least make sure they parse and refuse bad input."""
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
BASH = shutil.which("bash")
pytestmark = pytest.mark.skipif(BASH is None, reason="bash is not installed")


@pytest.mark.parametrize("name", ["deploy.sh", "restore.sh", "backup.sh"])
def test_script_parses(name):
    r = subprocess.run([BASH, "-n", str(SCRIPTS / name)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_scripts_use_unix_line_endings():
    for name in ("deploy.sh", "restore.sh", "backup.sh"):
        assert b"\r" not in (SCRIPTS / name).read_bytes(), name  # a CR after the shebang makes bash look for "bash\r" on the server


def test_restore_refuses_a_missing_or_broken_dump(tmp_path):
    for target, text in (("nofile.sql.gz", "no such file"), ("bad.sql.gz", "not a complete gzip")):
        if target == "bad.sql.gz":
            (tmp_path / target).write_text("not gzip")
        r = subprocess.run([BASH, str(SCRIPTS / "restore.sh"), str(tmp_path / target)], capture_output=True, text=True, timeout=30)
        assert r.returncode == 1 and text in r.stderr, (target, r.stderr)
