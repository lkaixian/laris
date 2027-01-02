"""For .github/workflows/enterprise.yml: a throwaway vendor key, a signed release 2026.0.11.BETA made from this commit, and an Enterprise licence. Prints NAME=value lines for the next steps.
  python tests/enterprise_fixtures.py <empty folder>"""
import base64
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import issue_license  # noqa: E402
import release  # noqa: E402
from src import license as lic  # noqa: E402

out = Path(sys.argv[1])
out.mkdir(parents=True)
public = issue_license.keygen(out / "vendor.pem")
private = issue_license.load_private(out / "vendor.pem")
assert len(base64.b64decode(public)) == 32
tar = out / "laris-2026.0.11.BETA.tar.gz"
git = ["git", "-c", "core.autocrlf=false"]
subprocess.run([*git, "archive", "--format=tar.gz", "--prefix=laris-2026.0.11.BETA/", "--add-virtual-file=laris-2026.0.11.BETA/VERSION:2026.0.11.BETA\n", "-o", str(tar), "HEAD", ".", ":!VERSION"], cwd=ROOT, check=True)
Path(f"{tar}.sig").write_text(json.dumps(release.sign_file(private, tar, "2026.0.11.BETA")))
run = release.wrap(out, "2026.0.11.BETA", tar.read_bytes())  # the same release as the one file for Linux
Path(f"{run}.sig").write_text(json.dumps(release.sign_file(private, run, "2026.0.11.BETA")))
(out / "licence.txt").write_text(lic.sign(private, "owner@ci.example.test", "enterprise", 10, 30, "CI"))
print(f"FX_RELEASE={tar}\nFX_RUN={run}\nFX_PUBLIC_KEY={public}\nFX_LICENCE={out / 'licence.txt'}")
