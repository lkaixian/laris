"""Prints the starter home page's info.xml with the business's name in it. Run by `site on` of laris.cmd, laris.sh and laris.ps1 (docs/ENTERPRISE.md, "Your own home page")."""
import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from src import own  # noqa: E402

if __name__ == "__main__":
    b = own.business()
    text = (ROOT / "enterprise" / "site" / "info.xml").read_text(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(text.replace("Your business", escape(b["name"], quote=False)) if b else text)
