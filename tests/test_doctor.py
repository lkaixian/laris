"""scripts/doctor.py: the installation check and the support bundle."""
import json
import sys
import zipfile
from pathlib import Path

from support.fixtures import env, pg_url  # noqa: F401

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import doctor  # noqa: E402


def test_a_healthy_test_install_has_no_failed_check_except_what_it_lacks(env, monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "x" * 40)
    monkeypatch.setenv("APP_PUBLIC_URL", "https://laris.example")
    monkeypatch.setenv("SCHEDULER", "1")
    names = {c["name"]: c for c in doctor.run()}
    assert names["database"]["level"] == "ok" and names["schema"]["level"] == "ok"
    assert names["secret key"]["level"] == "ok" and names["public address"]["level"] == "ok"
    assert names["licence"]["level"] == "warn"  # no public key in this test run


def test_a_missing_secret_key_fails_and_says_how_to_fix_it(env, monkeypatch):
    monkeypatch.delenv("SECRET_KEY", raising=False)
    c = [x for x in doctor.env_checks() if x["name"] == "secret key"][0]
    assert c["level"] == "fail" and "laris.sh config set SECRET_KEY" in c["fix"]


def test_the_support_bundle_holds_no_secret_values(env, monkeypatch, tmp_path):
    monkeypatch.setenv("SECRET_KEY", "super-secret-value-123")
    monkeypatch.setenv("MAILTRAP_API_TOKEN", "tok-should-not-appear")
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")
    out = tmp_path / "b.zip"
    doctor.bundle(str(out), doctor.run())
    text = "".join(zipfile.ZipFile(out).read(n).decode() for n in zipfile.ZipFile(out).namelist())
    assert "super-secret-value-123" not in text and "tok-should-not-appear" not in text
    assert json.loads(zipfile.ZipFile(out).read("info.json"))["settings"]["LOG_LEVEL"] == "DEBUG"
