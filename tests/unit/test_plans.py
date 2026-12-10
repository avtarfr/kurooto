"""Plan, then do (0.10.3, jobs.plan; core/plans.py): /plan asks for a plan (quiet, text only), shows it with Go and
Cancel, runs nothing before Go; Go runs it with plan_step in its own request only; a stop before the last step offers
Continue, which starts from the next step with the done ones noted; Cancel and the switch. The AI is faked."""

from __future__ import annotations

from kurooto.core import plans
from kurooto.core.tools import run_tool, tools_for


class R:
    def __init__(self, ok, text=""):
        self.ok, self.text = ok, text


def setup(env, monkeypatch):
    app = env.app
    got = []

    def submit(prompt, **kw):
        got.append((prompt, kw))
        return f"j{len(got)}"

    monkeypatch.setattr(app.jobs, "submit", submit)
    told = []
    monkeypatch.setattr(app, "notify", lambda text, **kw: told.append((text, kw)))
    return app, got, told


def test_plan_go_steps_and_continue(env, monkeypatch):
    app, got, told = setup(env, monkeypatch)
    assert "Go and Cancel" in plans.start(app, "tidy my thesis bibliography and fix citations")
    prompt, kw = got[0]
    assert kw["text_only"] and kw["quiet"] and kw["then"] == plans.THEN and "tidy my thesis" in prompt
    pid = kw["then_payload"]["plan"]
    plans.planned(app, None, R(True, "Here:\n1. Find broken keys\n2. **Fix** them\n3. Rebuild the PDF"), {"plan": pid})
    text, kw2 = told[-1]
    assert "1. Find broken keys" in text and "2. Fix them" in text
    assert [b for row in kw2["buttons"] for b in row] == [("Go", f"pln:{pid}:go"), ("Cancel", f"pln:{pid}:no")]
    assert len(got) == 1  # nothing runs before Go
    assert plans.button(app, pid, "go").startswith("Going: 3 steps")
    prompt, kw = got[1]
    assert "1. Find broken keys" in prompt and kw["then"] == plans.THEN + "_end"
    assert "plan_step" in {t.name for t in tools_for(app, "j2")} and "plan_step" not in {
        t.name for t in tools_for(app, "j9")
    }
    assert (
        run_tool(app, "plan_step", {"n": "1", "note": "found 4"}, tools_for(app, "j2"), job="j2")
        == "Step 1 ticked off; 2 left."
    )
    plans.ended(app, None, R(False), {"plan": pid})
    text, kw3 = told[-1]
    assert "2 step(s) left" in text and kw3["buttons"] == [[("Continue", f"pln:{pid}:more")]]
    plans.button(app, pid, "more")
    prompt, _kw = got[2]
    assert "from step 2" in prompt and "[done: found 4]" in prompt


def test_cancel_a_failed_plan_and_off(env, monkeypatch):
    app, got, told = setup(env, monkeypatch)
    plans.start(app, "reorganise the course notes folder")
    pid = got[0][1]["then_payload"]["plan"]
    plans.planned(app, None, R(True, "no numbered steps here"), {"plan": pid})
    assert "couldn't make a plan" in told[-1][0]
    plans.start(app, "reorganise the course notes folder")
    pid = got[1][1]["then_payload"]["plan"]
    plans.planned(app, None, R(True, "1. a\n2. b"), {"plan": pid})
    assert plans.button(app, pid, "no").startswith("Cancelled") and plans.go(app, pid) == "That plan was cancelled."
    assert "What's the task" in plans.start(app, "x")
    app.settings.set("jobs.plan", False)
    assert "off" in plans.start(app, "reorganise the course notes folder")
