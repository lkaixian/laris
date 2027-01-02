"""Which LARIS this is. `git archive` makes every copy we install and writes the commit into build.txt (.gitattributes); a working folder has none."""
import hashlib
from functools import cache
from pathlib import Path

from . import own

HERE = Path(__file__).resolve().parent


@cache
def _read() -> tuple[str, str]:
    read = lambda p: p.read_text(encoding="utf-8").split("\n")[0].strip() if p.is_file() else ""  # noqa: E731
    build = read(HERE / "build.txt")
    return read(HERE.parent / "VERSION"), "" if build.startswith("$") else build


def name() -> str:
    """For people who are signed in: the Enterprise version on a server of their own, the day and commit on our website."""
    version, build = _read()
    return version if own.own() and version else build or "development"


@cache
def tag() -> str:
    """On every answer, also to strangers: it says only that the program is another one than before, not which one."""
    return hashlib.sha256("|".join(("laris", *_read())).encode()).hexdigest()[:8]
