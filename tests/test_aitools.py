"""AI control (enterprise/aitools.py): what an AI tool may do with a server, without a server."""
import io
import json
import re
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "enterprise"))
import aitools as ai  # noqa: E402

LAUNCH = ["cmd", "/c", "C:\\LARIS here\\laris.cmd", "mcp"]


@pytest.fixture
def shop(tmp_path):
    s = {"ran": [], "says": {"licence": "This LARIS belongs to Kedai Ali and 1 more, owner Ali bin Abu. Licence issued to ali@kedai.my, key ending in x1."}, "ok": True, "out": []}

    def run(words, seconds):
        s["ran"].append(words) if words != ["licence"] else None
        return (s["ok"], s["says"].get(words[0], "fine"))
    s["ctl"] = ai.Control(tmp_path, run, lambda: {"SECRET_KEY": "sk-very-secret-1", "DOMAIN": "laris.kedai.my"})

    def cli(*w):
        s["out"].clear()
        assert ai.cli(s["ctl"], list(w), LAUNCH, s["out"].append) == 0
        return "\n".join(s["out"])
    s["cli"] = cli

    def add(name="Claude", *more):
        key = re.search(r"lai_[\w-]+", cli("add", name, *more))[0]
        cli("on")
        return ai.Server(s["ctl"], key)
    s["add"] = add
    return s


def call(srv, tool, **args):
    r = srv.reply({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": args}})["result"]
    return r["isError"], r["content"][0]["text"]


def names(srv):
    return {t["name"] for t in srv.reply({"id": 1, "method": "tools/list"})["result"]["tools"]}


def test_nothing_is_possible_until_the_owner_allows_it(shop):
    srv = shop["add"]()
    assert names(srv) == set(ai.LOOK) and call(srv, "status")[0] is False
    assert call(srv, "restart") == (True, "The owner has not allowed this.")
    shop["cli"]("off")
    assert names(srv) == set() and "off on this server" in call(srv, "status")[1]
    shop["cli"]("on")
    assert "not known" in call(ai.Server(shop["ctl"], "lai_guess"), "status")[1]
    for change, says in ((("--pause",), "paused"), (("--resume", "--until", "2020-01-01"), "end date"), (("--until", "never", "--off", "look"), "not allowed")):
        shop["cli"]("change", "claude", *change)  # counts at once, without starting the AI tool again
        assert says in call(srv, "status")[1]
    assert shop["ran"] == [["status"]]
    shop["cli"]("remove", "Claude")
    assert "not known" in call(srv, "status")[1]


def test_what_gives_access_away_is_no_tool_and_values_are_checked(shop):
    srv = shop["add"]("Claude", "--may", "full", "--on", "change", "--per-hour", "1000")
    commands = {" ".join(v[3]({"place": "usb", "service": "x", "to": "pause", "cores": 1, "memory_gb": 1, "storage_gb": 1, "time": "off"})) for v in ai.TOOLS.values()}
    assert not [c for c in commands for n in ai.NEVER if c.startswith(n)]
    bad = [("status", {"x": 1}), ("log", {"part": "../.env"}), ("log", {"part": "app", "problems_only": "yes"}), ("test_backup", {"place": "--help"}), ("test_backup", {"place": "a\nb"}), ("test_backup", {}),
           ("set_limits", {"cores": "1; rm", "memory_gb": 1, "storage_gb": 1}), ("set_limits", {"cores": -1, "memory_gb": 1, "storage_gb": 1}), ("set_limits", {"cores": True, "memory_gb": 1, "storage_gb": 1}),
           ("set_limits", {"cores": float("nan"), "memory_gb": 1, "storage_gb": 1}), ("set_update_time", {"time": "25:00"}), ("set_update_time", {"time": "off\n"}), ("switch_ai_service", {"service": "x", "to": "remove"}), ("uninstall", {}), (None, {}), (["status"], {})]
    for tool, args in bad:
        r = srv.reply({"id": 1, "method": "tools/call", "params": {"name": tool, "arguments": args}})
        assert "error" in r or r["result"]["isError"], (tool, args)
    assert shop["ran"] == []
    assert not call(srv, "set_limits", cores=2, memory_gb=4.5, storage_gb=0)[0] and shop["ran"] == [["limits", "--cores", "2", "--memory", "4.5", "--disk", "0"]]


def test_a_yes_is_for_one_thing_and_one_time(shop, monkeypatch):
    srv = shop["add"]("Claude", "--may", "care", "--ask", "test_backup")
    failed, said = call(srv, "test_backup", place="usb")
    no = re.search(r"Number (\d+)", said)[1]
    assert "aitools yes" not in said  # how to say yes is not told to the one who asks
    assert not failed and shop["ran"] == [] and re.search(r"Number (\d+)", call(srv, "test_backup", place="usb")[1])[1] == no  # asking twice is one question
    assert no in shop["cli"]("list") and "Allowed once" in shop["cli"]("yes", no)
    assert "Not done yet" in call(srv, "test_backup", place="other")[1]  # not for another place
    assert call(srv, "test_backup", place="usb")[1] == "fine" and shop["ran"] == [["places", "test", "usb"]]
    said = call(srv, "test_backup", place="usb")[1]
    assert "Not done yet" in said and shop["ran"] == [["places", "test", "usb"]]  # used up
    shop["cli"]("no", re.search(r"Number (\d+)", said)[1])
    assert "said no" in call(srv, "test_backup", place="usb")[1]
    later = time.time() + ai.MINUTES * 60 + 5
    monkeypatch.setattr(ai.time, "time", lambda: later)
    assert "Not done yet" in call(srv, "test_backup", place="usb")[1]  # forgotten after a while
    with pytest.raises(ai.Problem):
        shop["cli"]("yes", "0000")


def test_the_heavy_ones_ask_even_when_ticked_and_changes_are_counted(shop):
    srv = shop["add"]("Claude", "--on", "look change", "--per-hour", "2")
    assert "Not done yet" in call(srv, "stop")[1] and "Not done yet" in call(srv, "install_update")[1]
    assert [call(srv, "restart")[0] for _ in range(3)] == [False, False, True] and shop["ran"] == [["restart"]] * 2
    assert not call(srv, "status")[0]  # looking is not counted
    assert not call(ai.Server(shop["ctl"], "x"), "status")[1].startswith("fine")
    log = shop["cli"]("log")
    assert log.count("Restart  done") == 2 and "asked, number" in log


def test_what_it_reads_is_masked(shop):
    srv = shop["add"]("Claude", "--words", "Projek Naga; Siti")
    shop["says"]["logs"] = ("2026-12-27T03:00:05 laris_20261227-030000 53687091200 bytes\nali@kedai.my wrote, call 012-345 6789 or +65 9123 4567, IC 900101-01-1234, card 4111 1111 1111 1111\nKedai Ali by ALI BIN ABU for projek naga\n"
                            f"{shop['ctl'].home}\\pgdata is full. from 203.0.113.9 to http://127.0.0.1:5000/ready and https://laris.kedai.my/x\nkey sk-very-secret-1 password=hunter2222 postgresql://laris:pw123@db/laris\nBearer abc.def.ghi1 \x1b[31mred\x1b[0m again ali@kedai.my version 2026.0.10.ALPHA")
    t = call(srv, "log", part="app")[1]
    for hidden in ("ali@kedai", "345 6789", "9123", "900101", "4111", "Kedai Ali", "ABU", "naga", "203.0", "laris.kedai", "very-secret", "hunter", "pw123", "abc.def", str(shop["ctl"].home), "\x1b"):
        assert hidden not in t, hidden
    for kept in ("2026-12-27T03:00:05", "laris_20261227-030000", "53687091200 bytes", "http://127.0.0.1:5000/ready", "2026.0.10.ALPHA", "is full."):
        assert kept in t, (kept, t)
    assert t.count("[EMAIL_1]") == 2  # the same thing keeps its word
    shop["cli"]("change", "Claude", "--hide", "none", "--words", "")
    t = call(srv, "log")[1]
    assert "ali@kedai.my" in t and "Kedai Ali" in t and "very-secret" not in t and "hunter" not in t  # passwords and keys never, whatever is chosen


def test_the_key_is_kept_as_a_hash_and_a_new_one_ends_the_old(shop):
    srv = shop["add"]()
    text = shop["ctl"].file.read_text(encoding="utf-8")
    assert "lai_" not in text and "hash" in text and "hash" not in shop["cli"]("list", "--json")
    new = re.search(r"lai_[\w-]+", shop["cli"]("change", "Claude", "--new-key"))[0]
    assert "not known" in call(srv, "status")[1] and not call(ai.Server(shop["ctl"], new), "status")[0]
    shop["ctl"].file.write_text("{broken", encoding="utf-8")
    out = io.StringIO()
    srv.serve(io.StringIO('{"id": 1, "method": "tools/list"}\n'), out)
    assert "error" in json.loads(out.getvalue()) and call(srv, "status")[0]  # unreadable: nobody may do anything


def test_it_speaks_the_protocol(shop):
    srv, out = shop["add"](), io.StringIO()
    srv.serve(io.StringIO('{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18"}}\n{"jsonrpc":"2.0","method":"notifications/initialized"}\nnonsense\n[]\n{"id":2,"method":"nope"}\n{"id":3,"method":"ping"}\n'), out)
    r = [json.loads(x) for x in out.getvalue().splitlines()]
    assert r[0]["result"]["serverInfo"]["name"] == "laris-server" and r[0]["result"]["protocolVersion"] == "2025-06-18"
    assert [x.get("error", {}).get("code") for x in r[1:]] == [-32700, -32601, None]
    for t in srv.tools():
        assert t["inputSchema"]["additionalProperties"] is False and t["annotations"]["readOnlyHint"] and all(type(t["annotations"][h]) is bool for h in ("destructiveHint", "idempotentHint", "openWorldHint"))
