"""Hooks (0.10.3; core/hooks.py, core/tools.py run_tool, core/jobs.py): before_tool and after_tool commands get the
tool's name, arguments and result as JSON; a before_tool hook that exits 2 stops the tool and its output is the
result; match picks tools; a hook that fails never blocks; job_end gets the finished request; hooks.on off runs none."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from kurooto.core import hooks
from kurooto.core.tools import run_tool
from kurooto.modules.calls.tools import Tool

HOOK = str(Path(__file__).resolve().parents[1] / "fixtures" / "hook.py")


def setup(app, monkeypatch, tmp_path, *rows):
    log = tmp_path / "hook.log"
    monkeypatch.setenv("HOOK_LOG", str(log))
    app.settings.set("hooks.list", [{**r, "run": [sys.executable, "-I", HOOK]} for r in rows])
    ran = []
    tool = Tool("echo_it", "echo", lambda a: ran.append(a) or f"echoed {a.get('x')}", {"x": {"type": "string"}}, ())
    monkeypatch.setattr("kurooto.core.tools.agent_tools", lambda app: [tool])
    return log, ran


def lines(log):
    return [ln.split(" ", 1) for ln in log.read_text().splitlines()] if log.exists() else []


def test_before_and_after_tool_get_json_and_exit_2_stops_it(env, monkeypatch, tmp_path):
    app = env.app
    log, ran = setup(app, monkeypatch, tmp_path, {"when": "before_tool", "match": "echo_*"},
                     {"when": "after_tool", "match": "echo_it|other"})  # fmt: skip
    assert run_tool(app, "echo_it", {"x": "a"}) == "echoed a" and ran == [{"x": "a"}]
    (b, before), (a, after) = lines(log)
    assert b == "before_tool" and json.loads(before) == {"tool": "echo_it", "args": {"x": "a"}, "job": ""}
    assert a == "after_tool" and json.loads(after)["result"] == "echoed a"
    out = run_tool(app, "echo_it", {"x": "b", "refuse": True})
    assert out == "Refused by the test hook: no writes there." and len(ran) == 1  # not run, and no after_tool
    assert [w for w, _ in lines(log)] == ["before_tool", "after_tool", "before_tool"]


def test_match_a_failing_hook_and_the_switch(env, monkeypatch, tmp_path):
    app = env.app
    log, ran = setup(app, monkeypatch, tmp_path, {"when": "before_tool", "match": "write_*"})
    run_tool(app, "echo_it", {"x": "a", "refuse": True})
    assert ran and lines(log) == []  # not matched: not run
    app.settings.set("hooks.list", [{"when": "before_tool", "run": ["/nonexistent/hook"]}])
    assert run_tool(app, "echo_it", {"x": "c"}) == "echoed c"  # a hook that can't run never blocks
    app.settings.set("hooks.list", [{"when": "before_tool", "run": [sys.executable, "-I", HOOK]}])
    app.settings.set("hooks.on", False)
    assert run_tool(app, "echo_it", {"x": "d", "refuse": True}) == "echoed d" and lines(log) == []
    assert hooks.matches("", "x") and hooks.matches("a|b*", "bee") and not hooks.matches("a|b", "c")


def test_job_end_gets_the_finished_request(env, monkeypatch, tmp_path):
    app = env.app
    log = tmp_path / "hook.log"
    monkeypatch.setenv("HOOK_LOG", str(log))
    app.settings.set("hooks.list", [{"when": "job_end", "match": "main", "run": [sys.executable, "-I", HOOK]}])
    job = type("J", (), {"id": "j1", "title": "A title", "result": "The answer."})()
    hooks.job_end(app, job, True, "main", "m-1", 2.5)
    ((w, body),) = lines(log)
    assert w == "job_end" and json.loads(body) == {"job": "j1", "title": "A title", "ok": True, "brain": "main",
                                                   "model": "m-1", "seconds": 2.5, "answer": "The answer."}  # fmt: skip
    hooks.job_end(app, job, True, "claude", "", 1)  # another AI: not matched
    time.sleep(0.1)
    assert len(lines(log)) == 1
