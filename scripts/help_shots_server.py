"""A throwaway LARIS for scripts/help_shots.mjs: the real code, an in-memory database with the synthetic demo data, 127.0.0.1 only, no outside service.
  python scripts/help_shots_server.py [port]      emails are not sent
Sign in as `demo.owner` or `demo.staff` with the password below. It exists only in this process's memory and guards nothing but sample data."""
import os
import socket
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PASSWORD = "sample-pictures-2026"
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 5151


def main():
    sys.path.insert(0, str(ROOT))
    os.chdir(ROOT)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        dbport = s.getsockname()[1]
    pg = subprocess.Popen(["node", "tests/support/pglite_server.mjs", str(dbport)], stdout=subprocess.PIPE, text=True)
    try:
        assert "READY" in pg.stdout.readline()
        for k in list(os.environ):      # nothing from this computer's own set-up may reach an outside service
            if k.startswith(("ILMU", "RUNPOD", "TELEGRAM", "WHATSAPP", "STRIPE", "BILLPLZ", "MAIL", "SMTP", "FIREBASE", "MYINVOIS", "VAPID", "GOOGLE", "R2", "S3")):
                del os.environ[k]
        os.environ.update(DATABASE_URL=f"postgresql://postgres:postgres@127.0.0.1:{dbport}/postgres?sslmode=disable", SEED="1", APP_PUBLIC_URL=f"http://localhost:{PORT}",
                          JSSEZ_OPPORTUNITIES="1", MAIL_FROM="demo@example.test", SECRET_KEY=os.urandom(32).hex())
        from src import mailer
        mailer.send_retry = lambda *a, **k: True
        import uvicorn

        from src import auth, db, duitnow
        from src.app import app
        db.apply_schema(seed=True)
        with db.tx("owner", "system:help-shots", tenant=db.ALL_TENANTS) as c:
            for role in ("owner", "staff"):
                c.execute("""update users set username=%s, email=%s, email_verified_at=now(), password_hash=%s where id=(select id from users where role=%s order by name limit 1)""",
                          (f"demo.{role}", f"{role}@example.test", auth.hash_password(PASSWORD), role))
            f = {"00": "02", "01": "11", "26": duitnow.tlv("00", duitnow.AID) + duitnow.tlv("01", "999999") + duitnow.tlv("02", "SAMPLE"), "52": "5943", "53": "458", "58": "MY", "59": "SAMPLE SHOP", "60": "JOHOR BAHRU"}
            body = duitnow._join(f) + "6304"      # bank 999999 does not exist: a public picture must not hold a code that pays someone
            c.execute("insert into pay_codes(tenant_id, label, qr) select tenant_id, 'Shop counter', %s from users where username='demo.owner'", (body + f"{duitnow.crc16(body.encode()):04X}",))
        from fastapi.testclient import TestClient
        web = TestClient(app)
        token = web.post("/api/login", json={"username": "demo.owner", "password": PASSWORD}).json()["token"]
        web.post("/api/jobs", json={"title": "SAMPLE shopfront sign", "amount": "1250.00"}, headers={"Authorization": f"Bearer {token}"}).raise_for_status()
        uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")
    finally:
        pg.terminate()


if __name__ == "__main__":
    main()
