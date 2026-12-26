"""A business running LARIS on its own server (LARIS Enterprise): its pages carry its own name, not our website."""
import os
from html import escape

from . import db


def own() -> bool:
    """The installers close sign-up, and only our own service has the licence desk."""
    return os.environ.get("SIGNUP_OFF") == "1" and not os.environ.get("LICENSE_ISSUER_EMAIL", "").strip()


def businesses() -> list[dict]:
    """Each business on this server with its first owner, who acts for it in the tools (scripts/chats.py, limits.py)."""
    with db.tx("owner", "system:own", tenant=db.ALL_TENANTS) as c:
        return c.execute("""select distinct on (t.id) t.id as tenant_id, coalesce(t.display_name, t.name) as name, u.id as user_id, u.name as owner, u.language
                            from tenants t join users u on u.tenant_id = t.id and u.role = 'owner' and u.active order by t.id, u.created_at""").fetchall()


def business() -> dict | None:
    """Name and logo for the sign-in page. None with several businesses on one server: which one it is, is not for a stranger to read."""
    with db.tx("staff", "", tenant=db.ALL_TENANTS) as c:
        rows = c.execute("select coalesce(display_name, name) as name, logo_data_url as logo_url from tenants limit 2").fetchall()
    return dict(rows[0]) if len(rows) == 1 else None


def privacy(lang: str = "en") -> str:
    """Our policy describes our own service. Here the business holds the records, so the page says that and nothing it cannot know."""
    b = business()
    who = escape(b["name"]) if b else ("perniagaan yang menjalankan pelayan ini" if lang == "ms" else "the business that runs this server")
    if lang == "ms":
        return f"""<h1>Privasi di pelayan ini</h1><p><a class="chip" href="?lang=en" hreflang="en">Read this in English</a></p>
<p>LARIS ini berjalan di pelayan milik <b>{who}</b> sendiri. Rekod, mesej dan fail disimpan di situ, dan perniagaan itulah yang menentukan cara ia digunakan.</p>
<h2>Untuk melihat, membetulkan atau memadam data anda</h2><p>Tanya {who}, melalui saluran yang biasa anda gunakan. Ia boleh memadam data seorang pelanggan di dalam LARIS.</p>
<h2>Pasukan LARIS</h2><p>Kami membuat perisian ini. Kami tidak menyimpan rekod pelayan ini dan tidak boleh membacanya. Dasar perkhidmatan kami sendiri ada di <a href="https://larisniaga.com/privacy?lang=ms">larisniaga.com</a>.</p>"""
    return f"""<h1>Privacy on this server</h1><p><a class="chip" href="?lang=ms" hreflang="ms">Baca dalam Bahasa Malaysia</a></p>
<p>This LARIS runs on <b>{who}</b>'s own server. The records, messages and files are kept there, and that business decides how they are used.</p>
<h2>To see, correct or delete your data</h2><p>Ask {who}, the way you normally reach them. They can erase a customer's data inside LARIS.</p>
<h2>The LARIS team</h2><p>We make this software. We do not hold this server's records and cannot read them. The policy of our own service is at <a href="https://larisniaga.com/privacy">larisniaga.com</a>.</p>"""
