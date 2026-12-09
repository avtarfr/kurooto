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


def test_deep_research_asks_a_searching_ai_at_high_effort_and_keeps_a_note(chat, monkeypatch):  # noqa: F811
    """(0.10.0, chat.deep) /deep <question>: the research prompt, to agy or Claude Code at high effort, with the note
    follow-up; the finished report lands in the inbox; with neither program ready it says it may not search."""
    from types import SimpleNamespace

    from kurooto.core import jobs as jobs_mod
    from kurooto.modules.base import Incoming
    from kurooto.modules.chat import DEEP_THEN

    app = chat.app
    mod = app.modules["chat"]
    monkeypatch.setattr(providers, "build", lambda app, k: Up() if k == "claude" else None)
    seen = []

    def submit(prompt, **kw):
        seen.append((prompt, dict(getattr(jobs_mod._TURN, "opts", None) or {})))
        return "j1"

    app.jobs.submit = submit
    mod._deep(Incoming("/deep x", via="app"), "Is the Lorenz-96 model chaotic for F=8?")
    prompt, opts = seen[-1]
    assert "Lorenz-96 model chaotic" in prompt and "Never invent a source" in prompt and "no web search" not in prompt
    assert opts["brain"] == "claude" and opts["effort"] == "high" and opts["then"] == DEEP_THEN
    assert app.jobs.then_actions[DEEP_THEN] == mod._deep_saved
    job = SimpleNamespace(title="t")
    mod._deep_saved(
        job, SimpleNamespace(text="Yes: for F=8 it's chaotic [1].\n\n1. https://example.org"), opts["then_payload"]
    )
    from kurooto.core import layout

    notes = list(layout.path(app, "inbox").glob("*.md"))
    assert len(notes) == 1 and "chaotic [1]" in notes[0].read_text()
    monkeypatch.setattr(providers, "build", lambda app, k: None)  # no agent program ready: told it may not search
    app.settings.set("brain.main", "custom")
    mod._deep(Incoming("/deep y", via="app"), "anything")
    assert "no web search" in seen[-1][0]
    app.settings.set("chat.deep", False)
    assert "off" in mod._deep(Incoming("/deep z", via="app"), "z")


def test_flashcards_from_a_deep_report_become_quiz_cards(chat, monkeypatch):  # noqa: F811
    """(0.10.1, chat.deep_cards) The note's message offers Make flashcards; the button asks for Q/A lines (quiet,
    text only, low effort), and each valid line becomes a card in research-<question>, due today."""
    import datetime as dt
    from types import SimpleNamespace

    from kurooto.modules.chat import CARDS_THEN

    app = chat.app
    app.settings.set("modules.enabled", [*(app.settings.get("modules.enabled") or []), "quiz"])
    mod, said, asked = app.modules["chat"], [], []
    monkeypatch.setattr(app, "notify", lambda text, **kw: said.append((text, kw)))
    mod._deep_saved(SimpleNamespace(id="jd1", title="t"), SimpleNamespace(text="Lyapunov exponents measure chaos."),
                    {"q": "Is L96 chaotic?"})  # fmt: skip
    text, kw = said[-1]
    assert text.startswith("Kept the research") and kw["buttons"] == [[("Make flashcards", "dr:jd1:cards")]]
    app.jobs.submit = lambda prompt, **k: asked.append((prompt, k)) or "j2"
    assert mod.callbacks()["dr"]("jd1", "cards").startswith("Making flashcards")
    prompt, k = asked[-1]
    assert "Lyapunov exponents" in prompt and k["then"] == CARDS_THEN and k["quiet"] and k["text_only"]
    answer = '{"q": "What does a positive Lyapunov exponent mean?", "a": "Nearby orbits separate: chaos."}\nnot json\n'
    mod._deep_cards(SimpleNamespace(id="j2"), SimpleNamespace(text=answer), k["then_payload"])
    assert said[-1][0].startswith("Made 1 flashcards") and "/quiz research-is-l96-chaotic" in said[-1][0]
    quiz = app.modules["quiz"]
    subj, items = quiz.due("research-is-l96-chaotic")
    assert len(items) == 1 and items[0][1]["due"] == dt.date.today().isoformat()
    assert mod.callbacks()["dr"]("gone", "cards") == "That report isn't here any more."


def test_a_chat_keeps_a_model_of_its_ai_and_its_messages_ask_for_it(chat, monkeypatch):  # noqa: F811
    """(0.10.1) session.brain takes a model of the chosen AI; it's in the list the phones get; a message in that chat
    asks for that model; a model needs an AI picked, and a bad name is refused."""
    monkeypatch.setattr(providers, "choices", lambda app: {"claude": "Claude Code", "agy": "agy"})
    send(chat, op="session.new", args={"session": S1, "title": "Proofs"})
    code, out, _ = send(
        chat, op="session.brain", args={"session": S1, "brain": "claude", "effort": "", "model": "opus"}
    )
    assert code == 200 and next(r for r in out["sessions"] if r["id"] == S1)["model"] == "opus"
    got = asked(chat)
    send(chat, text="prove it", session=S1)
    assert got[-1][1]["brain"] == "claude" and got[-1][1]["model"] == "opus"
    assert send(chat, op="session.brain", args={"session": S1, "brain": "", "model": "opus"})[0] == 400
    assert send(chat, op="session.brain", args={"session": S1, "brain": "agy", "model": "bad name!"})[0] == 400
    send(chat, op="session.brain", args={"session": S1, "brain": "agy", "effort": ""})
    send(chat, text="again", session=S1)
    assert "model" not in got[-1][1]  # another AI: its own default


def test_telegram_carries_on_an_app_chat_and_its_turns_come_back_into_it(chat):  # noqa: F811
    """(0.10.1, chat.handoff) /chat lists your app chats; /chat use 1 makes Telegram's messages turns of that chat
    (its context; the answer marked with its name), and each turn also lands in that chat's thread; /chat use none
    ends it."""
    from kurooto.modules.base import Incoming

    app = chat.app
    send(chat, op="session.new", args={"session": S1, "title": "Lorenz-96"})
    mod = app.modules["chat"]
    assert "1. Lorenz-96" in mod._chat_cmd(Incoming("/chat", via="telegram"), "")
    assert mod._chat_cmd(Incoming("/chat", via="telegram"), "use 1").startswith("Carrying on “Lorenz-96”")
    got = asked(chat)
    msg = Incoming("what was the forcing again?", via="telegram", message_id=7)
    mod.ask(msg)
    jid = f"j{len(got)}"
    assert msg.session == S1 and mod._job_session(jid) == S1 and mod.job_via(jid)[0] == "telegram"
    mod.record_turn("what was the forcing again?", "F = 20.", jid)
    thread = chat.calls.chat.thread(S1)
    assert [(m["from"], m["text"], m.get("how")) for m in thread[-2:]] == [
        ("you", "what was the forcing again?", "telegram"),
        ("kurooto", "F = 20.", "telegram"),
    ]
    assert mod.tg_mark(jid) == "(in chat: Lorenz-96)"
    assert mod._chat_cmd(Incoming("/chat", via="telegram"), "use none") == "Back to Kurooto's own chat here."
    msg2 = Incoming("hello", via="telegram", message_id=8)
    mod.ask(msg2)
    assert msg2.session in ("", None, "main")


def test_a_call_about_a_chat_starts_from_it_and_its_transcript_comes_back(chat, monkeypatch):  # noqa: F811
    app = chat.app
    send(chat, op="session.new", args={"session": S1, "title": "Lorenz-96"})
    mod = app.modules["chat"]
    mod.session_turn(S1, "what forcing?", "F = 20.")
    placed = []
    monkeypatch.setattr(chat.calls, "place", lambda reason, **kw: placed.append((reason, kw)) or "Calling you now")
    ok, note = mod.call_about(S1)
    assert ok and placed[-1][0] == "About your chat “Lorenz-96”" and placed[-1][1]["key"] == f"chat:{S1}"
    brief = mod.call_brief()["this_call_continues_their_chat"]
    assert "Lorenz-96" in brief and "They: what forcing?" in brief and "You: F = 20." in brief
    mod.call_transcript(f"chat:{S1}", [
        {"who": "Sam", "text": "Make it F equals 8"}, {"who": "(note)", "text": "[tool]"},
        {"who": app.name, "text": "Done: F = 8."},
    ])  # fmt: skip
    last = chat.calls.chat.thread(S1)[-1]
    assert last["how"] == "call" and last["text"] == f"On the call:\nYou: Make it F equals 8\n{app.name}: Done: F = 8."
    hist = mod.session_file(S1).read_text()
    assert "Done: F = 8." in hist and mod.call_brief() == {}  # the hand-off is used up
