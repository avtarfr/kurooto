"""Approvals from anywhere for Claude Code's permission prompts (0.10.1, brain.claude.ask_permission; core/permit.py):
a run of your own request asks you (Allow / Allow for this run / Deny) through the question system and waits; the
answer goes back as Claude Code expects; automatic work and finished requests are refused without asking; the switch
turns it off; and Claude Code's runs get --permission-prompt-tool in default mode only while it's on."""

from __future__ import annotations

import json
import tempfile
import threading
import time
from pathlib import Path

import pytest

from kurooto.app import App
from kurooto.core import permit
from kurooto.core.tools import tools_for
from kurooto.providers.base import Task
from kurooto.providers.claude import ClaudeCode


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("KUROOTO_HOME", str(tmp_path))
    a = App()
    yield a
    a.close()


def running(app, lane: str = "you") -> str:
    jid = app.jobs.submit("tidy my repo", title="tidy my repo", lane=lane)
    with app.jobs._lock:
        app.jobs._db.execute("update jobs set status='running' where id=?", (jid,))
    app.jobs._stops[jid] = threading.Event()
    return jid


def ask_in_thread(app, jid, tool="Bash", inp=None):
    out = {}
    t = threading.Thread(target=lambda: out.update(r=permit.decide(app, jid, {"tool_name": tool, "input": inp or {}})))
    t.start()
    for _ in range(100):
        open_ = app.ask.pending(source="claude-permission")
        if open_:
            return t, out, open_[-1]
        time.sleep(0.05)
    raise AssertionError("no question was asked")


def test_allow_allow_for_this_run_and_deny(app, monkeypatch):
    monkeypatch.setattr(permit, "POLL_S", 0.05)
    jid = running(app)
    t, out, q = ask_in_thread(app, jid, "Bash", {"command": "make test"})
    assert "make test" in q["text"] and q["choices"] == [permit.ALLOW, permit.ALWAYS, permit.DENY]
    app.ask.answer(q["id"], permit.ALLOW, via="app")
    t.join(5)
    assert json.loads(out["r"]) == {"behavior": "allow", "updatedInput": {"command": "make test"}}
    t, out, q = ask_in_thread(app, jid, "Bash", {"command": "make lint"})
    app.ask.answer(q["id"], permit.ALWAYS, via="telegram")
    t.join(5)
    assert json.loads(out["r"])["behavior"] == "allow"
    again = json.loads(permit.decide(app, jid, {"tool_name": "Bash", "input": {"command": "ls"}}))
    assert again["behavior"] == "allow" and not app.ask.pending(source="claude-permission")  # not asked again
    t, out, q = ask_in_thread(app, jid, "WebFetch", {"url": "https://example.com"})
    app.ask.answer(q["id"], permit.DENY, via="app")
    t.join(5)
    assert json.loads(out["r"])["behavior"] == "deny"
    permit.forget(jid)
    assert jid not in permit._allowed


def test_no_answer_in_time_or_a_cancelled_request_is_deny(app, monkeypatch):
    monkeypatch.setattr(permit, "POLL_S", 0.05)
    jid = running(app)
    clock = [0.0]
    monkeypatch.setattr(permit.time, "monotonic", lambda: clock[0])
    t, out, q = ask_in_thread(app, jid)
    clock[0] = 11 * 60  # past brain.claude.ask_wait_min
    t.join(5)
    assert json.loads(out["r"])["behavior"] == "deny" and app.ask.get(q["id"])["status"] == "expired"
    clock[0] = 0.0
    t, out, q = ask_in_thread(app, jid)
    app.jobs._stops[jid].set()  # cancelled meanwhile
    t.join(5)
    assert json.loads(out["r"])["behavior"] == "deny"


def test_automatic_work_finished_requests_and_the_switch_never_ask(app):
    bg = running(app, lane="bg")
    assert "Automatic work" in json.loads(permit.decide(app, bg, {"tool_name": "Bash"}))["message"]
    assert json.loads(permit.decide(app, "jnone", {"tool_name": "Bash"}))["behavior"] == "deny"
    mine = running(app)
    assert any(t.name == permit.TOOL for t in tools_for(app, mine))
    assert not any(t.name == permit.TOOL for t in tools_for(app, None))
    app.settings.set("brain.claude.ask_permission", False)
    assert json.loads(permit.decide(app, mine, {"tool_name": "Bash"}))["behavior"] == "deny"
    assert not any(t.name == permit.TOOL for t in tools_for(app, mine))
    assert not app.ask.pending(source="claude-permission")


def test_claude_codes_runs_ask_through_the_tool_only_while_its_on(app):
    c = ClaudeCode(app=app)
    with tempfile.TemporaryDirectory() as tmp:
        args = c.args(Task(prompt="p", mcp=["kurooto", "mcp"]), Path(tmp))
        assert args[args.index("--permission-mode") + 1] == "default"
        assert args[args.index("--permission-prompt-tool") + 1] == "mcp__kurooto__ask_permission"
        text = c.args(Task(prompt="p", mcp=["kurooto", "mcp"], text_only=True), Path(tmp))
        assert text[text.index("--permission-mode") + 1] == "dontAsk" and "--permission-prompt-tool" not in text
        app.settings.set("brain.claude.ask_permission", False)
        off = c.args(Task(prompt="p", mcp=["kurooto", "mcp"]), Path(tmp))
        assert off[off.index("--permission-mode") + 1] == "dontAsk" and "--permission-prompt-tool" not in off


def test_a_claude_code_that_has_permission_prompts_is_told_the_host_answers(app, monkeypatch):
    from kurooto.providers import claude

    monkeypatch.setattr(claude, "_has_flag", lambda base, flag: flag == "--permission-prompts")
    with tempfile.TemporaryDirectory() as tmp:
        args = ClaudeCode(app=app).args(Task(prompt="p", mcp=["kurooto", "mcp"]), Path(tmp))
    assert args[args.index("--permission-prompts") + 1] == "host"
