"""Checkpoints and rewind (0.10.3, jobs.checkpoints; core/checkpoints.py, core/tools.py): an AI request's writes
through Kurooto's writer are kept as they were, per step; /rewind <job> [<step>] puts files back (a file it made moves
aside, never deleted), and /rewind undo reverses that; writes outside a request aren't kept; off keeps nothing."""

from __future__ import annotations

from kurooto.core import checkpoints
from kurooto.core.tools import run_tool, write_note_file
from kurooto.modules.calls.tools import Tool


def tools_that_write(monkeypatch, folder):
    def write(a):
        write_note_file(folder / a["name"], a["text"])
        return "written"

    t = Tool("write_it", "write", write, {"name": {"type": "string"}, "text": {"type": "string"}}, (), writes=True)
    monkeypatch.setattr("kurooto.core.tools.agent_tools", lambda app: [t])


def test_a_run_is_wound_back_by_step_and_the_rewind_undone(env, monkeypatch, tmp_path):
    app = env.app
    tools_that_write(monkeypatch, tmp_path)
    (tmp_path / "a.md").write_text("A0")
    run_tool(app, "write_it", {"name": "a.md", "text": "A1"}, job="j1")  # step 1
    run_tool(app, "write_it", {"name": "a.md", "text": "A2"}, job="j1")  # step 2
    run_tool(app, "write_it", {"name": "b.md", "text": "B2"}, job="j1")  # step 3: a new file
    assert (tmp_path / "a.md").read_text() == "A2"
    listed = checkpoints.command(app, "")
    assert "j1" in listed and "2 file(s)" in listed and "steps 1, 2, 3" in listed
    said = checkpoints.command(app, "j1 1")  # keep step 1
    assert (tmp_path / "a.md").read_text() == "A1" and not (tmp_path / "b.md").exists()
    assert "1 it made moved aside (b.md)" in said
    assert list((app.paths.state / "checkpoints" / "j1" / "trash").glob("*b.md"))
    assert checkpoints.command(app, "undo j1").startswith("Put back")
    assert (tmp_path / "a.md").read_text() == "A2"
    checkpoints.command(app, "j1")  # before the whole run
    assert (tmp_path / "a.md").read_text() == "A0"


def test_writes_outside_a_request_and_off_keep_nothing(env, monkeypatch, tmp_path):
    app = env.app
    tools_that_write(monkeypatch, tmp_path)
    run_tool(app, "write_it", {"name": "c.md", "text": "x"})  # not a request's step
    write_note_file(tmp_path / "d.md", "y")
    assert checkpoints.recent(app) == []
    app.settings.set("jobs.checkpoints", False)
    run_tool(app, "write_it", {"name": "c.md", "text": "z"}, job="j2")
    assert checkpoints.changes(app, "j2") == [] and "off" in checkpoints.command(app, "")
    app.settings.set("jobs.checkpoints", True)
    assert "No checkpoints for nope" in checkpoints.command(app, "nope")
    assert "Nothing to wind back" in checkpoints.rewind(app, "j2", 0)[1]
