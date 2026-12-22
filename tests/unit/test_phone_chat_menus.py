"""The phone app's chat menus (0.10.2; calls/sessions.py message and pickable, calls/chat.py _op, worker.js
chatSessionsPut): the "sessions" message tells the app which menus your computer offers (chat_projects,
chat_pick_brain, chat_archive, chat_again) and what they offer (the projects, the AIs with their models); the call line
keeps those and a chat's archived mark; and "again" works from the phone, never from a message kept while the computer
was off. The AIs are faked."""

from __future__ import annotations

from pathlib import Path

from kurooto import providers
from kurooto.core import projectspace as ps
from tests.unit.test_chat_sessions import S1, chat, ops, send  # noqa: F401, F811 (the shared fixture)
from tests.unit.test_phone import phone  # noqa: F401 (the chat fixture's own)
from tests.unit.test_phone_chat import body

WORKER = Path(__file__).resolve().parents[2] / "src" / "kurooto" / "data" / "worker" / "src" / "worker.js"


class Up:
    levels = {"low": ("fast-1", "low"), "high": ("deep-2", "high")}

    def available(self):
        return True, ""


def test_the_sessions_message_offers_the_menus_and_their_choices(chat, monkeypatch):  # noqa: F811
    app = chat.app
    ps.create(app, "Ring Model")
    monkeypatch.setattr(providers, "choices", lambda a: {"main": "Main AI", "claude": "Claude Code"})
    monkeypatch.setattr(providers, "build", lambda a, w: Up())
    app.settings.set("brain.main", "main")
    m = chat.calls.sessions.message()
    sw = m["switches"]
    assert sw["chat_projects"] and sw["chat_pick_brain"] and sw["chat_archive"] and sw["chat_again"]
    assert m["projects"] == [{"slug": "ring-model", "title": "Ring Model", "threads": False}]
    assert [b["id"] for b in m["brains"]] == ["main", "claude"] and m["brains"][0]["main"]
    assert m["brains"][1]["models"] == ["fast-1", "deep-2"]
    # the call line hears them with the list (the app reads them from GET /chat?sessions=1)
    send(chat, op="session.new", args={"session": S1, "title": "Ring talk"})
    pushed = ops(chat, "chat-sessions")[-1]
    assert pushed["projects"] == m["projects"] and [b["id"] for b in pushed["brains"]] == ["main", "claude"]
    # sync answers with them too
    code, out, _ = send(chat, op="sync")
    assert code == 200 and out["projects"] == m["projects"]
    # each switch off: the app hides that menu
    app.settings.set("projects.chat.on", False)
    app.settings.set("chat.pick_brain", False)
    app.settings.set("dashboard.chat_archive", False)
    app.settings.set("dashboard.chat_again", False)
    m = chat.calls.sessions.message()
    assert not any(m["switches"][k] for k in ("chat_projects", "chat_pick_brain", "chat_archive", "chat_again"))
    assert m["projects"] == []


def test_the_ais_are_checked_at_most_once_a_minute(chat, monkeypatch):  # noqa: F811
    asked = []

    def build(a, w):
        asked.append(w)
        return Up()

    monkeypatch.setattr(providers, "choices", lambda a: {"claude": "Claude Code"})
    monkeypatch.setattr(providers, "build", build)
    ss = chat.calls.sessions
    ss._brains_at = 0.0
    ss.pickable()
    ss.pickable()
    assert asked == ["claude"]


def test_again_from_the_phone_and_never_from_the_outbox(chat):  # noqa: F811
    code, out, mid = send(chat, text="what is a ring?")
    n = len(chat.prompts)
    code, out, _ = send(chat, op="msg.again", args={"target": mid})
    assert code == 200 and out["ok"] and len(chat.prompts) == n + 1 and "what is a ring?" in chat.prompts[-1][1]
    code, out = chat.pc.take(body(chat.app, "e" * 16, op="msg.again", args={"target": mid}), queued=True)
    assert code == 409 and len(chat.prompts) == n + 1  # kept on the line while the computer was off: stale
    chat.app.settings.set("dashboard.chat_again", False)
    assert send(chat, op="msg.again", args={"target": mid})[0] == 403


def test_the_call_line_keeps_the_archived_mark_and_the_lists():
    js = WORKER.read_text(encoding="utf-8")
    assert "archived: !!x?.archived" in js  # a chat's mark, so the phones see what the dashboard archived
    assert "await this.store.put('chatSessions', { rev, sessions, commands, switches, projects, brains });" in js
    assert "projects: list.projects || [], brains: list.brains || []" in js  # GET /chat?sessions=1 gives them back


# ---------------------------------------------------------------------------------------- (0.10.3) the catch-up
def test_the_project_sheet_ops_are_sealed_and_go_through_the_projects_page(chat, monkeypatch):  # noqa: F811
    from kurooto.core import projectspace
    from tests.unit.test_chat_sessions import opened

    app = chat.app
    rec, _ = projectspace.create(app, "Ring Model")
    projectspace.remember(app, rec, "The ring has 36 sites", via="you")
    code, out, _ = send(chat, op="project.get", args={"project": "ring"})
    assert code == 200 and "project" not in out and ("k1" in out or "s1" in out)  # the line can't read it
    got = opened(chat, out)
    assert got["project"]["title"] == "Ring Model" and got["project"]["memory"][0]["text"] == "The ring has 36 sites"
    assert opened(chat, send(chat, op="project.instructions", args={"project": "ring", "text": "Be brief."})[1])["ok"]
    assert projectspace.instructions(app, rec["slug"]).strip() == "Be brief."
    assert opened(chat, send(chat, op="project.memory.add", args={"project": "ring", "text": "Use viridis"})[1])["ok"]
    rid = next(r["id"] for r in projectspace.memory(app, rec["slug"]) if r["text"] == "Use viridis")
    send(chat, op="project.memory.forget", args={"project": "ring", "id": rid})
    assert [r["text"] for r in projectspace.memory(app, rec["slug"])] == ["The ring has 36 sites"]
    assert send(chat, sealed=False, op="project.get", args={"project": "ring"})[0] == 403  # only the paired phone


def test_compare_and_call_from_the_phone_and_the_switches(chat, monkeypatch):  # noqa: F811
    app = chat.app
    code, out, mid = send(chat, text="what is a ring?")
    asked = []

    def compare(target, brains):
        asked.append(target)
        return 200, {"ok": True, "op": "msg.compare", "brains": brains}

    monkeypatch.setattr(chat.pc, "compare", compare)
    code, out, _ = send(chat, op="msg.compare", args={"target": mid, "brains": ["agy", "claude"]})
    assert code == 200 and out["brains"] == ["agy", "claude"] and asked == [mid]
    app.settings.set("dashboard.chat_compare", False)
    assert send(chat, op="msg.compare", args={"target": mid, "brains": ["agy"]})[0] == 403
    send(chat, op="session.new", args={"session": S1, "title": "Ring talk"})
    called = []
    monkeypatch.setattr(app.modules["chat"], "call_about", lambda sid: called.append(sid) or (True, "Calling."))
    assert send(chat, op="session.call", args={"session": S1})[1]["note"] == "Calling." and called == [S1]
    code, out = chat.pc.take(body(app, "f" * 16, op="session.call", args={"session": S1}), queued=True)
    assert code == 409 and called == [S1]  # kept while the computer was off: stale
    sw = chat.calls.sessions.message()["switches"]
    assert sw["chat_compare"] is False and sw["chat_inspect"] and sw["chat_handoff"]
