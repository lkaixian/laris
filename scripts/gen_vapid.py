"""Print a new VAPID key pair for web push. Put the three lines in .env, keep the private key secret, and never change it later
(every device would have to turn alerts on again).   python scripts/gen_vapid.py you@example.com"""
import sys

sys.path.insert(0, ".")
from src import webpush  # noqa: E402

pub, priv = webpush.generate_keys()
print(f"VAPID_PUBLIC_KEY={pub}\nVAPID_PRIVATE_KEY={priv}\nVAPID_SUBJECT=mailto:{sys.argv[1] if len(sys.argv) > 1 else 'you@example.com'}")
