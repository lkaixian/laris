"""An address of ours for this own server (docs/ENTERPRISE.md, "Reach it from anywhere"). Run by `anywhere` of laris.cmd, laris.sh and laris.ps1, never by hand:
  anywhere.py take NAME   prints the address and then the tunnel's token, one line each
  anywhere.py back        gives the address back"""
import os
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src import db  # noqa: E402


def main(what: str, name: str = "") -> str:
    base = os.environ.get("LARIS_CLOUD_URL", "").strip().rstrip("/")
    if not base.startswith("https://"):
        return "ERROR: this server was set up without the LARIS licence service, which hands out the addresses. Set LARIS_CLOUD_URL first."
    with db.tx("owner", "system:anywhere", tenant=db.ALL_TENANTS) as c:
        row = c.execute("select license_token k from tenants where license_token is not null order by name limit 1").fetchone()
    if not row:
        return "ERROR: activate your licence key in LARIS first (Licence page), then do this again."
    try:
        r = httpx.request("PUT" if what == "take" else "DELETE", base + "/api/cloud/address", headers={"Authorization": f"Bearer {row['k']}"}, json={"name": name} if what == "take" else None, timeout=60)
        got = r.json()
    except (httpx.HTTPError, ValueError):
        return "ERROR: the LARIS licence service did not answer. Is this server online?"
    if r.status_code != 200:
        return f"ERROR: {got['error']['message'] if isinstance(got, dict) and isinstance(got.get('error'), dict) else f'the LARIS licence service said {r.status_code}'}"
    return f"{got['address']}\n{got['token']}" if what == "take" else "ok"


if __name__ == "__main__":
    out = main(*sys.argv[1:3])
    print(out)
    sys.exit(out.startswith("ERROR"))
