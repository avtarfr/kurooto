"""The MCP hub (0.10.3; core/mcphub.py, core/tools.py, core/tap.py): a server you add answers with its tools, which
every AI request then has (named <server>__<tool>) from the kept list without starting anything; a read-only tool runs,
one that may change things waits for a tap outside a live call; a secret in its env comes from the secrets store;
a crashed program starts again; removing it and mcp.on off take the tools away. A fake MCP server stands in."""

from __future__ import annotations

import sys
from pathlib import Path

from kurooto.core import mcphub
from kurooto.core.tools import agent_tools, run_tool

FAKE = str(Path(__file__).resolve().parents[1] / "fixtures" / "fake_mcp.py")


def add_fake(app, tmp_path, name="fake", **extra):
    log = tmp_path / "calls.log"
    servers = dict(app.settings.get("mcp.servers") or {})
    servers[name] = {"command": [sys.executable, "-I", FAKE], "env": {"FAKE_MCP_LOG": str(log), **extra}}
    app.settings.set("mcp.servers", servers)
    return log


def test_a_server_lists_its_tools_and_every_ai_gets_them(env, tmp_path):
    app = env.app
    add_fake(app, tmp_path)
    assert mcphub.tools(app) == []  # nothing asked yet: no tool, and nothing started by listing
    ok, said = mcphub.refresh(app, "fake")
    assert ok and said.startswith("fake: 3 tools")
    names = {t.name for t in agent_tools(app)}
    assert {"fake__add", "fake__write_note", "fake__crash"} <= names
    add = next(t for t in mcphub.tools(app) if t.name == "fake__add")
    assert add.params["a"] == {"type": "number"} and add.required == ("a", "b") and add.writes is False
    assert add.guarded == ""  # the server marks it read-only
    write = next(t for t in mcphub.tools(app) if t.name == "fake__write_note")
    assert write.guarded == "mcp.call" and write.writes is True
    mcphub.stop_all(app)


def test_a_read_only_tool_runs_and_one_that_writes_waits_for_a_tap(env, tmp_path):
    app = env.app
    log = add_fake(app, tmp_path)
    mcphub.refresh(app, "fake")
    assert run_tool(app, "fake__add", {"a": 2, "b": 3}) == "5"
    out = run_tool(app, "fake__write_note", {"text": "hi"})
    assert "wrote" not in str(out) and "write_note" not in log.read_text()  # asked first, not done
    assert run_tool(app, "fake__write_note", {"text": "hi"}, via="call") == "wrote hi"  # on a live call: done
    mcphub.set_flag(app, "fake", "read_only", True)  # the whole server read-only: no asking
    assert mcphub.tools(app)[1].guarded == "" and run_tool(app, "fake__write_note", {"text": "x"}) == "wrote x"
    mcphub.stop_all(app)


def test_a_secret_comes_from_the_store_and_a_crashed_program_starts_again(env, tmp_path):
    app = env.app
    app.secrets.set("mcp.fake.token", "s3cret")
    log = add_fake(app, tmp_path, FAKE_TOKEN="secret:mcp.fake.token")
    mcphub.refresh(app, "fake")
    run_tool(app, "fake__add", {"a": 1, "b": 1})
    assert "add s3cret" in log.read_text() and "s3cret" not in str(app.settings.get("mcp.servers"))
    assert "failed" in run_tool(app, "fake__crash", {}, via="call")  # its program ended without answering
    assert run_tool(app, "fake__add", {"a": 4, "b": 4}) == "8"  # started again
    mcphub.stop_all(app)


def test_commands_off_and_remove(env, tmp_path):
    app = env.app
    assert "No MCP servers yet" in mcphub.command(app, "")
    assert "lowercase word" in mcphub.command(app, "add Bad! x")
    assert "https://" in mcphub.command(app, "add web http://example.org/mcp")
    said = mcphub.command(app, f"add fake {sys.executable} -I {FAKE}")
    assert said.startswith("Added the MCP server fake.") and "3 tools" in said
    assert "fake:" in mcphub.command(app, "list")
    mcphub.command(app, "off fake")
    assert mcphub.tools(app) == []
    mcphub.command(app, "on fake")
    app.settings.set("mcp.on", False)
    assert mcphub.tools(app) == [] and "off" in mcphub.command(app, "")
    app.settings.set("mcp.on", True)
    assert mcphub.command(app, "remove fake").startswith("Removed")
    assert mcphub.tools(app) == [] and "fake" not in (app.settings.get("mcp.servers") or {})
    mcphub.stop_all(app)


def test_a_server_that_isnt_there_says_why(env):
    app = env.app
    app.settings.set("mcp.servers", {"gone": {"command": ["/nonexistent/mcp-server"]}})
    ok, said = mcphub.refresh(app, "gone")
    assert not ok and "couldn't start" in said
    assert "last error" in mcphub.listing(app)
