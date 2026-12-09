"""Projects, part two (0.10.2; core/projectspace.py, modules/chat.py, modules/calls): search_project by meaning when
Ollama's embedding model is here (a fake stands in), blended with the words; lines worth keeping from a project chat
gone quiet, kept at once with Undo; and use_project / search_project on calls and at the desk. Each has its switch."""

from __future__ import annotations

import time
from pathlib import Path

from kurooto.core import projectspace as ps
from tests.unit.test_chat_sessions import S1, S2, chat, ops, send  # noqa: F401, F811 (the shared fixture)
from tests.unit.test_phone import phone  # noqa: F401 (the chat fixture's own)

REAL_EMBEDDER = ps._embedder  # before the autouse fixture puts its stand-in in


class Embedder:
    """Two dimensions of meaning: Bayes words and cooking words. Counts the texts it was asked about."""

    tag = "fake:emb:"

    def __init__(self):
        self.seen: list[str] = []

    def __call__(self, texts):
        self.seen += texts
        out = []
        for t in texts:
            low = t.lower()
            bayes = any(w in low for w in ("posterior", "belief", "bayes", "prior"))
            cook = any(w in low for w in ("pasta", "boil", "recipe"))
            out.append([1.0 if bayes else 0.05, 1.0 if cook else 0.05])
        return out


def make(app, name="Ring Model") -> dict:
    rec, _ = ps.create(app, name)
    assert rec is not None
    return rec


def give(app, rec, name, text) -> dict:
    d = Path(app.paths.cache) / "given"
    d.mkdir(parents=True, exist_ok=True)
    f = d / name
    f.write_text(text, encoding="utf-8")
    return ps.add_file(app, rec, f)


# ------------------------------------------------------------------------------------------- search by meaning
def test_search_finds_by_meaning_with_the_model_and_by_words_without(env, monkeypatch):
    app = env.app
    rec = make(app)
    give(app, rec, "stats.md", "# Inference\nThe posterior combines the prior with the likelihood of the data.\n")
    give(app, rec, "food.md", "# Dinner\nBoil the pasta for nine minutes, then drain it.\n")
    # without the model: no word in common, nothing found
    assert "Nothing in the project matches" in ps.search(app, rec["slug"], "updating beliefs")
    emb = Embedder()
    monkeypatch.setattr(ps, "_embedder", lambda a: emb)
    hit = ps.search(app, rec["slug"], "updating beliefs")
    assert "by words and meaning" in hit and "stats.md" in hit and "food.md" not in hit
    # words still count: a word match ranks with the meaning
    both = ps.search(app, rec["slug"], "pasta")
    assert both.index("food.md") < (both.index("stats.md") if "stats.md" in both else len(both))
    # a piece is embedded once: the next search asks only for the query
    n = len(emb.seen)
    ps.search(app, rec["slug"], "updating beliefs")
    assert emb.seen[n:] == ["search_query: updating beliefs"]
    assert all(t.startswith(("search_query: ", "search_document: ")) for t in emb.seen)


def test_the_embedding_switch_and_a_failing_model_leave_the_words(env, monkeypatch):
    app = env.app
    rec = make(app)
    give(app, rec, "stats.md", "The posterior combines the prior with the likelihood.\n")
    app.settings.set("projects.search.embed", False)
    assert ps.embed_on(app) is False and REAL_EMBEDDER(app) is None  # off: Ollama isn't even asked
    app.settings.set("projects.search.embed", True)

    def broken(a):
        raise RuntimeError("no")

    monkeypatch.setattr(ps, "_embedder", broken)
    out = ps.search(app, rec["slug"], "posterior")
    assert "stats.md" in out and "meaning" not in out


# -------------------------------------------------------------------------------- what to keep from a chat
def quiet_chat(env, minutes=40, project="ring"):
    """A chat S1 in the project with two turns, the last `minutes` ago."""
    app = env.app
    send(env, op="session.new", args={"session": S1, "title": "Ring talk", "project": project})
    t = time.time() - minutes * 60
    from kurooto.core.state import jsave

    jsave(app.modules["chat"].session_file(S1), [
        {"user": "Should the ring have 36 or 40 sites?", "assistant": "36 matches the paper.", "at": t - 60},
        {"user": "Fine, 36 sites it is.", "assistant": "Noted: 36 sites.", "at": t},
    ])  # fmt: skip


def capture(app, monkeypatch) -> list[dict]:
    got: list[dict] = []

    def submit(prompt, **kw):
        got.append({"prompt": prompt, **kw})
        return f"j{len(got)}"

    monkeypatch.setattr(app.jobs, "submit", submit)
    return got


def test_a_quiet_project_chat_gets_one_request_and_its_lines_are_kept_with_undo(chat, monkeypatch):  # noqa: F811
    app = chat.app
    rec = make(app)
    ps.remember(app, rec, "Plots use the viridis colour map", via="you")
    quiet_chat(chat)
    sent = capture(app, monkeypatch)
    assert ps.suggest_now(app) == 1
    (req,) = sent
    assert req["text_only"] and req["quiet"] and req["lane"] == "chk" and req["then"] == ps.SUGGEST_THEN
    assert req["then_payload"] == {"session": S1, "project": rec["slug"]}
    assert "36 sites it is" in req["prompt"] and "viridis" in req["prompt"]  # the chat, and what's kept already
    assert ps.suggest_now(app) == 0  # looked at once
    # the answer: two good lines, one already kept, one about money, and noise
    answer = (
        "Here you go:\n- The ring has 36 sites, as in the paper\n- Plots use the viridis colour map\n"
        "- Their bank card PIN is 1234\n- Results go in the appendix\n"
    )
    ok = type("R", (), {"ok": True, "text": answer})()
    ps.suggested(app, None, ok, req["then_payload"])
    lines = [r["text"] for r in ps.memory(app, rec["slug"])]
    assert "The ring has 36 sites, as in the paper" in lines and "Results go in the appendix" in lines
    assert not any("PIN" in x for x in lines) and lines.count("Plots use the viridis colour map") == 1
    said = ops(chat, "chat-say")[-1]["msg"]
    assert said["session"] == S1 and said.get("quiet") is True
    assert said["text"].startswith("Kept for Ring Model from this chat:") and "36 sites" in said["text"]
    assert [b["label"] for b in said["buttons"]] == ["Undo 1", "Undo 2"]
    # Undo forgets that line
    rid = next(r["id"] for r in ps.memory(app, rec["slug"]) if r["text"].startswith("Results"))
    assert ps.button(app, str(rid), "undo").startswith("Forgot")
    assert "Results go in the appendix" not in [r["text"] for r in ps.memory(app, rec["slug"])]


def test_nothing_is_asked_too_soon_out_of_a_project_or_with_the_switches_off(chat, monkeypatch):  # noqa: F811
    app = chat.app
    rec = make(app)
    sent = capture(app, monkeypatch)
    quiet_chat(chat, minutes=10)  # still going
    assert ps.suggest_now(app) == 0
    quiet_chat(chat, minutes=60 * 30)  # quiet over a day: left alone
    assert ps.suggest_now(app) == 0
    quiet_chat(chat, minutes=40)
    app.settings.set("projects.memory.suggest", False)
    assert ps.suggest_now(app) == 0 and app.modules["chat"]._project_keep() == 0
    app.settings.set("projects.memory.suggest", True)
    ps.set_setting(app, rec, "memory_auto", False)  # the project's own switch
    assert ps.suggest_now(app) == 0
    ps.set_setting(app, rec, "memory_auto", True)
    send(chat, op="session.new", args={"session": S2, "title": "Plain"})  # a chat in no project is never looked at
    assert [r["id"] for r, _rec, _t in ps.quiet_chats(app)] == [S1]
    send(chat, op="session.archive", args={"session": S1, "on": True})  # nor is an archived one
    assert ps.quiet_chats(app) == []
    send(chat, op="session.archive", args={"session": S1, "on": False})
    assert sent == []
    # NONE keeps nothing and says nothing
    n = len(ops(chat, "chat-say"))
    assert ps.keep_suggested(app, S1, rec["slug"], "NONE") == []
    assert len(ops(chat, "chat-say")) == n


def test_the_local_helper_answers_when_its_ready(chat, monkeypatch):  # noqa: F811
    app = chat.app
    rec = make(app)
    quiet_chat(chat)
    sent = capture(app, monkeypatch)
    monkeypatch.setattr(app.helper, "ready", lambda: True)
    monkeypatch.setattr(app.helper, "text", lambda prompt, tokens=240, timeout=60.0: "- The ring has 36 sites")
    assert ps.suggest_now(app) == 1 and sent == []  # no AI request: the model here answered
    assert [r["text"] for r in ps.memory(app, rec["slug"])] == ["The ring has 36 sites"]


def test_the_suggestion_lines_are_read_from_the_answer():
    assert ps.suggested_lines("NONE") == []
    assert ps.suggested_lines("- a one\n* b two\n• c three\nnot a line\n- NONE.") == ["a one", "b two", "c three"]
    assert len(ps.suggested_lines("\n".join(f"- line {i}" for i in range(9)))) == ps.SUGGEST_LINES


# ------------------------------------------------------------------------------------- calls and desk voice
def test_use_project_gives_instructions_and_memory_not_files_and_search_follows_it(phone):  # noqa: F811
    app = phone.app
    assert ps.call_tools(app) == []  # no project yet: no tools
    rec = make(app)
    ps.set_instructions(app, rec, "Answer with equations in words.")
    ps.remember(app, rec, "The ring has 36 sites", via="you")
    give(app, rec, "notes.md", "# Forcing\nThe forcing F is 8 in the chaotic regime.\n")
    names = [t.name for t in phone.calls.tools()]
    assert "use_project" in names and "search_project" in names  # calls and desk Live share these
    assert "Which project?" in phone.calls.run_tool("search_project", {"query": "forcing"})
    got = phone.calls.run_tool("use_project", {"name": "ring"})
    assert got["project"] == "Ring Model" and "equations in words" in got["instructions"]
    assert "36 sites" in got["kept_for_it"] and "chaotic regime" not in str(got)  # memory, never the files
    assert ps.voice_scope(app) == rec["slug"]
    assert phone.calls.pending()["working_in_project"]["project"] == "Ring Model"
    hit = phone.calls.run_tool("search_project", {"query": "forcing chaotic"})
    assert "notes.md" in hit and "chaotic regime" in hit
    assert "no project called" in str(phone.calls.run_tool("use_project", {"name": "thesis"}))
    assert "Out of the project" in phone.calls.run_tool("use_project", {"name": "none"})
    assert ps.voice_scope(app) == "" and "working_in_project" not in phone.calls.pending()
    assert "notes.md" in phone.calls.run_tool("search_project", {"query": "forcing", "project": "Ring Model"})


def test_the_voice_scope_ends_after_two_hours_and_the_switch_removes_the_tools(phone):  # noqa: F811
    app = phone.app
    rec = make(app)
    ps.use_project(app, "ring")
    from kurooto.core.state import jsave

    jsave(ps._voice_file(app), {"slug": rec["slug"], "at": time.time() - ps.VOICE_S - 5})
    assert ps.voice_scope(app) == ""
    app.settings.set("projects.voice", False)
    assert not {"use_project", "search_project"} & {t.name for t in phone.calls.tools()}
    app.settings.set("projects.voice", True)
    app.settings.set("projects.chat.on", False)  # the whole feature off: none either
    assert ps.call_tools(app) == []
