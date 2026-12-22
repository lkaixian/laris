"""A self-hosted copy asking LARIS whether its licences were withdrawn (env LARIS_CLOUD_URL, e.g. https://laris.larmkx.com). Run by the scheduler.
A normal key keeps working offline until it expires. An Enterprise key with LARIS_CLOUD_URL set keeps working for 14 days without an answer
(license.LINK_GRACE_DAYS), then pauses changes until one comes; the time of the last answer is in license_link. No LARIS_CLOUD_URL = fully offline Enterprise."""
import logging
import os

import httpx

from . import db, license as lic

log = logging.getLogger("laris")
WHY = "withdrawn by LARIS"


def check_licences() -> None:
    base = os.environ.get("LARIS_CLOUD_URL", "").strip().rstrip("/")
    if not base.startswith("https://"):
        return
    with db.tx("owner", "system:scheduler", tenant=db.ALL_TENANTS) as c:
        rows = c.execute("select id, license_token, license_id from tenants where license_token is not null").fetchall()
    for t in rows:
        try:
            res = httpx.get(base + "/api/cloud/license", headers={"Authorization": f"Bearer {t['license_token']}"}, timeout=15)
            res.raise_for_status()
            withdrawn = res.json()["revoked"] is True
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as e:
            log.info("cloud: licence check had no answer (%s)", type(e).__name__)
            with db.tx("owner", "system:scheduler", tenant=db.ALL_TENANTS) as c:  # the first miss starts the grace; later misses leave last_ok_at alone
                c.execute("""insert into license_link(tenant_id, last_error) values (%s,%s)
                             on conflict (tenant_id) do update set last_try_at = now(), last_error = excluded.last_error""", (t["id"], type(e).__name__))
            lic.invalidate(t["id"])
            continue
        with db.tx("owner", "system:scheduler", tenant=db.ALL_TENANTS) as c:
            c.execute("""insert into license_link(tenant_id) values (%s)
                         on conflict (tenant_id) do update set last_ok_at = now(), last_try_at = now(), last_error = null""", (t["id"],))
            if withdrawn:
                c.execute("insert into license_revocations(license_id, tenant_id, reason) values (%s,%s,%s) on conflict (license_id) do nothing", (t["license_id"], t["id"], WHY))
            else:
                c.execute("delete from license_revocations where license_id=%s and reason=%s", (t["license_id"], WHY))
        lic.invalidate(t["id"])
