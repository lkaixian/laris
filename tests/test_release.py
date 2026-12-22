"""scripts/release.py: only a file signed by the vendor key is accepted."""
import json
import sys
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import release  # noqa: E402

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
