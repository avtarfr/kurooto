"""/loop (0.10.4, jobs.loop; core/loops.py): a plan with Go / Edit / Cancel and nothing before Go; rounds by the driver
role and a check by the checker role (their AI, model and effort from jobs.loop_*); done ends it, not done goes on with
what's missing until the budget; a failure, a plan limit or a stop ends it with Continue; an unreadable check is asked
once more; subagents stay out of a loop's rounds. And Claude Code's own subagents (brain.claude.subagents): allowed
under the run's permissions, two read-only helpers on the command line, their steps on the request's log. The AI is
faked."""

from __future__ import annotations

import json
from pathlib import Path

from kurooto.core import loops
from kurooto.providers.base import Task, Verdict
from kurooto.providers.claude import AGENTS, ClaudeCode, Lines, permissions


class R:
    def __init__(self, ok, text="", verdict=None):
        self.ok, self.text = ok, text
        self.verdict = verdict or (Verdict.OK if ok else Verdict.ERROR)


def setup(env, monkeypatch):
    app = env.app
    app.settings.set("jobs.loop", True)
    got, told = [], []

    def submit(prompt, **kw):
        got.append((prompt, kw))
        return f"j{len(got)}"

    monkeypatch.setattr(app.jobs, "submit", submit)
    monkeypatch.setattr(app, "notify", lambda text, **kw: told.append((text, kw)))
    return app, got, told


def planned(app, got, steps="1. Fix the bibliography\n2. Rebuild the PDF"):
    loops.start(app, "get the L96 notes to compile with no LaTeX errors")
    lid = got[-1][1]["then_payload"]["loop"]
    loops.planned(app, None, R(True, steps), {"loop": lid})
    return lid


def check(app, lid, n_round, text):
    loops.checked(app, None, R(True, text), {"loop": lid, "try": 0})


def test_a_plan_first_nothing_runs_before_go_and_it_can_be_edited(env, monkeypatch):
    app, got, told = setup(env, monkeypatch)
    assert "Go, Edit and Cancel" in loops.start(app, "get the L96 notes to compile with no LaTeX errors")
    prompt, kw = got[0]
    assert kw["text_only"] and kw["quiet"] and kw["then"] == loops.THEN + "_plan" and kw["brain"] == "claude"
    assert kw["model"] == "opus" and kw["effort"] == "medium"  # the planner role, as set up by default
    lid = kw["then_payload"]["loop"]
    loops.planned(app, None, R(True, "Plan:\n1. Fix keys\n2. **Rebuild** it"), {"loop": lid})
    text, kw2 = told[-1]
    assert "1. Fix keys" in text and "2. Rebuild it" in text
    assert [b for row in kw2["buttons"] for b in row] == [
        ("Go", f"lop:{lid}:go"), ("Edit", f"lop:{lid}:edit"), ("Cancel", f"lop:{lid}:no"),
    ]  # fmt: skip
    assert len(got) == 1  # nothing ran before Go
    assert "Send /loop edit" in loops.button(app, lid, "edit")
    assert loops.command(app, f"edit {lid} 1. only this 2. and that").startswith("The plan now has 2 steps")
    assert "1. only this" in told[-1][0] and loops.load(app, lid)["steps"] == ["only this", "and that"]


def test_rounds_until_the_check_says_done_with_roles_and_budget(env, monkeypatch):
    app, got, told = setup(env, monkeypatch)
    lid = planned(app, got)
    assert loops.button(app, lid, "go").startswith("Going: up to 4 rounds")
    prompt, kw = got[1]
    assert kw["brain"] == "claude" and kw["model"] == "sonnet" and kw["effort"] == "high"  # the driver role
    assert kw["then"] == loops.THEN + "_do" and "1. Fix the bibliography" in prompt and "text_only" not in kw
    assert loops.in_round(app, "j2") and not loops.in_round(app, "j1")
    loops.did(app, None, R(True, "Fixed two keys."), {"loop": lid})
    prompt, kw = got[2]  # the check: text only, the checker role, and it sees what the driver said
    assert kw["text_only"] and kw["model"] == "opus" and "Fixed two keys." in prompt and kw["then_payload"]["try"] == 0
    check(
        app,
        lid,
        1,
        '```json\n{"done": false, "missing": ["the PDF has 3 undefined references"], "next": "run latexmk"}\n```',
    )
    prompt, kw = got[3]  # round 2 with what's missing
    assert "3 undefined references" in prompt and "run latexmk" in prompt and kw["then"] == loops.THEN + "_do"
    loops.did(app, None, R(True, "Ran latexmk, no errors."), {"loop": lid})
    check(app, lid, 2, 'Looks right. {"done": true, "missing": [], "next": ""}')
    text, kw = told[-1]
    assert "done after 2 round(s)" in text and "Ran latexmk, no errors." in text and "buttons" not in kw
    assert loops.load(app, lid)["state"] == "done" and f"/rewind {loops.load(app, lid)['rounds_jobs'][-1]}" in text


def test_the_budget_a_failure_a_limit_and_a_stop_end_it_with_continue(env, monkeypatch):
    app, got, told = setup(env, monkeypatch)
    app.settings.set("jobs.loop_rounds", 2)
    lid = planned(app, got)
    loops.button(app, lid, "go")
    for n in (1, 2):
        loops.did(app, None, R(True, f"round {n}"), {"loop": lid})
        check(app, lid, n, '{"done": false, "missing": ["still wrong"], "next": ""}')
    text, kw = told[-1]
    assert "the rounds are used up" in text and "- still wrong" in text
    assert kw["buttons"] == [[("Continue", f"lop:{lid}:more")]] and len(got) == 5  # no round 3
    assert loops.button(app, lid, "more").startswith("Going on")
    assert got[-1][1]["then"] == loops.THEN + "_do" and loops.load(app, lid)["cap"] == 4  # two more rounds
    loops.did(app, None, R(False, "", Verdict.RATE_LIMITED), {"loop": lid})
    assert "a plan limit was reached" in told[-1][0]  # at once, no check
    loops.button(app, lid, "more")
    loops.did(app, None, R(False, "", Verdict.CANCELLED), {"loop": lid})
    assert "you stopped it" in told[-1][0] and told[-1][1]["buttons"]
    n = len(got)
    loops.button(app, lid, "more")
    loops.button(app, lid, "no")  # Cancel while a round runs: nothing follows it
    loops.did(app, None, R(True, "late"), {"loop": lid})
    assert len(got) == n + 1 and loops.load(app, lid)["state"] == "cancelled"


def test_an_unreadable_check_is_asked_again_once_then_it_stops(env, monkeypatch):
    app, got, told = setup(env, monkeypatch)
    lid = planned(app, got)
    loops.button(app, lid, "go")
    loops.did(app, None, R(True, "did it"), {"loop": lid})
    loops.checked(app, None, R(True, "all good, I think"), {"loop": lid, "try": 0})
    prompt, kw = got[-1]
    assert "JSON only" in prompt and kw["then_payload"]["try"] == 1 and kw["text_only"]
    loops.checked(app, None, R(True, "still prose"), {"loop": lid, "try": 1})
    assert "couldn't read the check" in told[-1][0] and loops.load(app, lid)["state"] == "stopped"
    assert loops.verdict_of('{"done": "yes"}') is None and loops.verdict_of('{"done": true}')["done"] is True


def test_a_failed_plan_the_switch_and_roles_that_are_not_set_up(env, monkeypatch):
    app, got, told = setup(env, monkeypatch)
    loops.start(app, "tidy the whole notes folder please")
    loops.planned(app, None, R(True, "no steps"), {"loop": got[0][1]["then_payload"]["loop"]})
    assert "couldn't make a plan" in told[-1][0]
    assert "What's the goal" in loops.start(app, "x")
    app.settings.set(
        "jobs.loop_planner", "skynet:x@max"
    )  # nothing by that name: your main AI, effort as given if legal
    assert loops.role(app, "planner") == {"brain": "", "model": "", "effort": "auto"}
    app.settings.set("jobs.loop_driver", "agy@max")  # max is Claude Code's alone
    assert loops.role(app, "driver")["effort"] == "auto"
    lid = planned(app, got)
    app.settings.set("jobs.loop", False)
    assert "off" in loops.start(app, "tidy the whole notes folder please")
    assert "off" in loops.go(app, lid)


def test_subagents_stay_out_of_a_loops_rounds_unless_allowed(env, monkeypatch):
    app, got, _ = setup(env, monkeypatch)
    lid = planned(app, got)
    loops.button(app, lid, "go")  # round job j2
    app.settings.set("brain.claude.subagents", True)
    assert app.jobs._subagents("j9") is True and app.jobs._subagents("j2") is False
    app.settings.set("jobs.loop_subagents", True)
    assert app.jobs._subagents("j2") is True
    app.settings.set("brain.claude.subagents", False)
    assert app.jobs._subagents("j9") is False


def test_claude_code_gets_subagents_only_when_asked_under_the_same_permissions(env, tmp_path):
    app = env.app
    off = permissions(app, Task(prompt="x"))[0]["permissions"]["allow"]
    assert "Agent" not in off and "Task" not in off
    on = permissions(app, Task(prompt="x", subagents=True))[0]["permissions"]
    assert "Agent" in on["allow"] and on["deny"] == permissions(app, Task(prompt="x"))[0]["permissions"]["deny"]
    assert "Agent" not in permissions(app, Task(prompt="x", subagents=True, text_only=True))[0]["permissions"]["allow"]
    c = ClaudeCode(exe="claude", app=app)
    a = c.args(Task(prompt="x"), tmp_path)
    assert "--agents" not in a and "stream-json" not in a
    a = c.args(Task(prompt="x", subagents=True, on_step=lambda n, g=None: None), tmp_path)
    assert json.loads(a[a.index("--agents") + 1]) == AGENTS and "stream-json" in a  # read for the subagents' steps
    assert all(set(v["tools"]) <= {"Read", "Grep", "Glob", "WebFetch", "WebSearch"} for v in AGENTS.values())
    app.settings.set("brain.claude.subagent_roles", False)
    assert "--agents" not in c.args(Task(prompt="x", subagents=True), tmp_path)
    assert not any(p.name == "settings.json" and "agents" in p.read_text() for p in Path(tmp_path).iterdir())


def test_subagent_steps_reach_the_log_and_never_the_answer():
    steps, said = [], []
    lines = Lines(lambda k, t: said.append(t), lambda n, a=None: steps.append((n, a)))
    spawn = {"subagent_type": "researcher", "description": "find the key"}
    start = {"type": "assistant", "message": {"id": "m1", "content": [
        {"type": "tool_use", "name": "Agent", "input": spawn}]}}  # fmt: skip
    inner = {"type": "assistant", "parent_tool_use_id": "tu1", "message": {"id": "m2", "content": [
        {"type": "text", "text": "the subagent's words"},
        {"type": "tool_use", "name": "Read", "input": {"file_path": "/notes/a.md", "x": 1}}]}}  # fmt: skip
    final = {"type": "assistant", "message": {"id": "m3", "content": [{"type": "text", "text": "Done."}]}}
    for d in (start, inner, final):
        lines.line(json.dumps(d))
    assert steps == [
        ("subagent started", {"subagent_type": "researcher", "description": "find the key"}),
        ("subagent: Read", {"file_path": "/notes/a.md"}),
    ]
    assert said == ["Done."]  # the subagent's own words stay out of the answer
