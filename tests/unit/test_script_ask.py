"""One AI request from a script (0.10.3, jobs.scripts; web/tools_api.py run, cli.py script_ask): the prompt as
given on the AI, model and effort asked for, text only with --no-tools, in a project, quiet; refusals; and the CLI's
--json output. The AI and the running Kurooto are faked."""

from __future__ import annotations

import argparse
import json

from kurooto import cli, providers
from kurooto.core import projectspace as ps
from kurooto.web import tools_api


class Up:
    def available(self):
        return True, ""


def test_run_queues_one_quiet_request_as_asked(env, monkeypatch):
    app = env.app
    monkeypatch.setattr(providers, "choices", lambda a: {"main": "Main", "claude": "Claude Code"})
    got = []
    monkeypatch.setattr(app.jobs, "submit", lambda prompt, **kw: got.append((prompt, kw)) or "j1")
    ps.create(app, "Ring Model")
    code, out = tools_api.post(app, "run", {"prompt": "count to 3", "brain": "claude", "model": "opus",
                                            "effort": "high", "tools": False, "project": "ring"})  # fmt: skip
    assert code == 200 and out == {"ok": True, "job": "j1"}
    prompt, kw = got[0]
    assert prompt == "count to 3" and kw["quiet"] and kw["text_only"] and kw["brain"] == "claude"
    assert kw["model"] == "opus" and kw["effort"] == "high" and kw["project"] == "ring-model"
    tools_api.post(app, "run", {"prompt": "x"})
    assert got[1][1]["brain"] is None and got[1][1]["text_only"] is False and got[1][1]["effort"] == "auto"
    assert "no AI skynet" in tools_api.post(app, "run", {"prompt": "x", "brain": "skynet"})[1]["error"]
    assert "needs --brain" in tools_api.post(app, "run", {"prompt": "x", "model": "m"})[1]["error"]
    assert "no project" in tools_api.post(app, "run", {"prompt": "x", "project": "nope"})[1]["error"]
    assert tools_api.post(app, "run", {"prompt": " "})[0] == 400
    app.settings.set("jobs.scripts", False)
    assert tools_api.post(app, "run", {"prompt": "x"})[0] == 403


def args(**kw):
    base = dict(text=["hello"], json=True, brain="", model="", effort="", no_tools=False, project="", file="",
                job="", no_wait=False, timeout=1)  # fmt: skip
    return argparse.Namespace(**{**base, **kw})


def test_the_cli_prints_one_json_object(monkeypatch, capsys):
    calls = []

    def running(path, body=None):
        calls.append((path, body))
        if path == "run":
            return {"ok": True, "job": "j9"}
        return {"ok": True, "status": "ok", "text": "Hi.", "answer": "Hi.\n\nreceipt", "brain": "claude",
                "model": "opus", "effort": "low", "seconds": 1.5, "verdict": "ok"}  # fmt: skip

    monkeypatch.setattr(cli, "ask_running", running)
    monkeypatch.setattr(cli, "wait_job", lambda jid, m: (True, "Hi.\n\nreceipt"))
    assert cli.script_ask(args(brain="claude", no_tools=True)) == 0
    obj = json.loads(capsys.readouterr().out)
    assert obj == {"ok": True, "job": "j9", "answer": "Hi.", "brain": "claude", "model": "opus", "effort": "low",
                   "seconds": 1.5, "verdict": "ok"}  # fmt: skip
    assert calls[0] == ("run", {"prompt": "hello", "brain": "claude", "model": "", "effort": "", "project": "",
                                "tools": False})  # fmt: skip
    monkeypatch.setattr(cli, "ask_running", lambda p, b=None: {"ok": False, "error": "nope"} if p == "run" else {})
    assert cli.script_ask(args()) == 1 and json.loads(capsys.readouterr().out)["error"] == "nope"
