"""Docker asks this every 30 seconds whether LARIS answers (docker-compose.yml, healthcheck). Docker only writes the answer down and never restarts a program
that hangs, so this does: four times no answer from LARIS itself (not its database) after it once answered, and it is ended; Docker then starts it again.
A start may take long (a big update of the database), so before its first answer LARIS gets 20 minutes."""
import os
import signal
import sys
import time
import urllib.request
from pathlib import Path

STATE, LOG = Path("/tmp/laris-health"), Path("/tmp/laris-restarts")


def answers(path: str) -> bool:
    try:
        return urllib.request.urlopen(f"http://127.0.0.1:5000{path}", timeout=8).status == 200
    except OSError:
        return False


def laris(proc=Path("/proc")) -> tuple[int, str] | None:
    """(process id, when it started). Not process 1: that one cannot be ended from in here, and is only the small starter (init: true)."""
    for p in sorted((p for p in proc.iterdir() if p.name.isdigit() and p.name != "1"), key=lambda p: int(p.name)):
        try:
            if b"src.app:app" in (p / "cmdline").read_bytes():
                return int(p.name), (p / "stat").read_text().rpartition(")")[2].split()[19]
        except OSError:
            continue
    return None


def judge(state: str, who: str, alive: bool) -> tuple[str, bool]:
    """(what to remember, is it stuck). state = "<who> <answered once: 0 or 1> <times without an answer>"."""
    was, once, bad = (state.split() + ["", "", ""])[:3] if state.startswith(who + " ") else (who, "0", "0")
    if alive:
        return f"{who} 1 0", False
    n = int(bad or 0) + 1
    return f"{who} {once} {n}", n >= (4 if once == "1" else 40)


def main() -> int:
    if p := laris():
        alive = answers("/health")
        new, stuck = judge(STATE.read_text() if STATE.exists() else "", f"{p[0]}-{p[1]}", alive)
        STATE.write_text(new)
        if stuck:
            line = f"{time.strftime('%Y-%m-%dT%H:%M:%S')} LARIS did not answer for {int(new.split()[2]) // 2} minutes, so it was started again."
            with open(LOG, "a") as f:
                f.write(line + "\n")
            try:
                Path(f"/proc/{p[0]}/fd/2").open("w").write(line + "\n")  # into docker logs
            except OSError:
                pass
            os.kill(p[0], signal.SIGKILL)  # it hangs: asking politely would hang too
        if not alive:
            return 1
    return 0 if answers("/ready") else 1


if __name__ == "__main__":
    sys.exit(main())
