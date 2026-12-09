"""Which AI answers, per chat and per message (0.10.0, chat.pick_brain; calls/sessions.py set_brain, op
session.brain, modules/chat.py pick, web/chat_api.py brains): a chat's AI and effort round-trip through the ops and the
list the call line gets, its messages go to that AI with that effort, "@claude ..." at a message's start sends that
one message to Claude Code (the name taken off), an @word that names no AI stays in the text, and the switch turns
it all off. The AIs are faked."""

from __future__ import annotations

from kurooto import providers
from kurooto.web.api import Api
from tests.unit.test_chat_sessions import S1, chat, ops, send  # noqa: F401 (the shared fixture)
from tests.unit.test_phone import phone  # noqa: F401 (the chat fixture's own)


class Up:
    def available(self):
        return True, ""


def asked(chat_env) -> list[tuple[str, dict]]:  # noqa: F811
    got: list[tuple[str, dict]] = []
    chat_env.app.jobs.submit = lambda prompt, **kw: got.append((prompt, kw)) or f"j{len(got)}"
    return got


def test_a_chats_ai_and_effort_round_trip_and_its_messages_use_them(chat):  # noqa: F811
    send(chat, op="session.new", args={"session": S1, "title": "Proofs"})
    code, out, _ = send(chat, op="session.brain", args={"session": S1, "brain": "claude", "effort": "high"})
    assert code == 200 and out["ok"] and out["note"].startswith("This chat: Claude Code")
    row = next(r for r in out["sessions"] if r["id"] == S1)
    assert (row["brain"], row["effort"]) == ("claude", "high")
    pushed = next(r for r in ops(chat, "chat-sessions")[-1]["sessions"] if r["id"] == S1)
    assert (pushed["brain"], pushed["effort"]) == ("claude", "high")  # the phones hear it through the call line
    got = asked(chat)
    send(chat, text="prove it", session=S1)
    assert got[-1][1]["brain"] == "claude" and got[-1][1]["effort"] == "high"
    # back to the defaults
    send(chat, op="session.brain", args={"session": S1, "brain": "", "effort": ""})
    send(chat, text="again", session=S1)
    assert "brain" not in got[-1][1] and "effort" not in got[-1][1]


def test_refusals(chat):  # noqa: F811
    send(chat, op="session.new", args={"session": S1})
    assert "no AI" in send(chat, op="session.brain", args={"session": S1, "brain": "skynet"})[1]["note"]
    assert "low, medium, high" in send(chat, op="session.brain", args={"session": S1, "effort": "max"})[1]["note"]
    assert "@claude" in send(chat, op="session.brain", args={"session": "main", "brain": "claude"})[1]["note"]


def test_an_at_name_sends_one_message_to_that_ai(chat):  # noqa: F811
    got = asked(chat)
    send(chat, text="@claude what is a compact set?")
    prompt, kw = got[-1]
    assert kw["brain"] == "claude" and "@claude" not in prompt and "what is a compact set?" in prompt
    send(chat, text="@gemini: summarise this")
    assert got[-1][1]["brain"] == "gemini" and "@gemini" not in got[-1][0]
    send(chat, text="@sam can you check this")  # no AI by that name: a normal message, the word stays
    assert "brain" not in got[-1][1] and "@sam" in got[-1][0]


def test_the_switch_turns_it_off(chat):  # noqa: F811
    chat.app.settings.set("chat.pick_brain", False)
    send(chat, op="session.new", args={"session": S1})
    assert "off" in send(chat, op="session.brain", args={"session": S1, "brain": "claude"})[1]["note"]
    got = asked(chat)
    send(chat, text="@claude hi")
    assert "brain" not in got[-1][1] and "@claude" in got[-1][0]
    assert Api(chat.app).get("chat")[1]["brains"] == []


def test_the_chat_page_offers_the_ais_set_up_here_main_first(chat, monkeypatch):  # noqa: F811
    chat.app.settings.set("brain.main", "gemini")
    monkeypatch.setattr(providers, "build", lambda a, w: Up() if w in ("claude", "gemini") else None)
    brains = Api(chat.app).get("chat")[1]["brains"]
    assert [b["id"] for b in brains] == ["gemini", "claude"] and brains[0]["main"] is True
