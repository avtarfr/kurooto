"""Your prompt library (0.10.0, chat.prompts.on; core/promptlib.py): prompts are Markdown files in the notes' prompts
folder, named by their `skill` or file name, README and hidden files left out; $ARGUMENTS takes the text after the
name; /prompts lists them, /p sends one as your message, the dashboard lists and opens them; a folder outside what the
AI may read is refused, and the switch turns it all off."""

from __future__ import annotations

from pathlib import Path

from kurooto.core import promptlib
from kurooto.modules.base import Incoming
from kurooto.web.api import Api
from tests.unit.test_chat_sessions import chat  # noqa: F401 (the shared fixture)
from tests.unit.test_phone import phone  # noqa: F401 (the chat fixture's own)


def library(app) -> Path:
    base = Path(app.workspace) / "prompts"
    (base / "study").mkdir(parents=True)
    (base / "README.md").write_text("# Prompts\nhow to use this folder\n")
    (base / "study" / "exam-prep.md").write_text(
        "---\ntitle: Exam prep pack\ndescription: notes and problems per subtopic\n---\nPrepare me for <course>.\n"
    )
    (base / "critique.md").write_text("---\nskill: research-critique\n---\nCritique this plan: $ARGUMENTS\nScore it.\n")
    (base / ".hidden.md").write_text("secret draft\n")
    (base / "huge.md").write_text("x" * (promptlib.MAX_BYTES + 1))
    return base


def test_the_library_lists_and_fills_prompts(chat):  # noqa: F811
    app = chat.app
    library(app)
    rows = {r["name"]: r for r in promptlib.listing(app)}
    assert sorted(rows) == ["exam-prep", "research-critique"]
    assert rows["exam-prep"]["title"] == "Exam prep pack" and rows["exam-prep"]["where"] == "study/exam-prep.md"
    assert rows["research-critique"]["args"] is True and rows["exam-prep"]["args"] is False
    assert promptlib.text(app, "research-critique", "L96 forcing inference") == (
        "Critique this plan: L96 forcing inference\nScore it."
    )
    assert promptlib.text(app, "exam-prep", "Bayesian") == "Prepare me for <course>.\n\nBayesian"
    assert promptlib.text(app, "nope") is None
    app.settings.set("chat.prompts.folder", "/etc")  # outside what the AI may read
    assert promptlib.listing(app) == []
    app.settings.set("chat.prompts.folder", "prompts")
    app.settings.set("chat.prompts.on", False)
    assert promptlib.listing(app) == [] and promptlib.text(app, "exam-prep") is None


def test_p_sends_the_prompt_as_your_message_and_prompts_lists_them(chat):  # noqa: F811
    app = chat.app
    library(app)
    mod = app.modules["chat"]
    asked: list[str] = []
    mod.ask = lambda msg: asked.append(msg.text) or "ok"
    assert "/p research-critique" in mod._prompts(Incoming("/prompts"), "")
    assert mod._prompts(Incoming("/prompts"), "exam").count("/p ") == 1
    assert mod._prompt(Incoming("/p"), "research-critique my thesis plan") == "ok"
    assert asked == ["Critique this plan: my thesis plan\nScore it."]
    assert "no prompt" in mod._prompt(Incoming("/p"), "missing")
    app.settings.set("chat.prompts.on", False)
    assert "off" in mod._prompt(Incoming("/p"), "exam-prep") and len(asked) == 1


def test_the_dashboard_lists_and_opens_prompts(chat):  # noqa: F811
    app = chat.app
    library(app)
    api = Api(app)
    code, out = api.get("chat/prompts")
    assert code == 200 and [r["name"] for r in out["prompts"]] == ["exam-prep", "research-critique"]
    code, out = api.get("chat/prompt", {"name": "exam-prep"})
    assert code == 200 and out["text"] == "Prepare me for <course>."
    assert api.get("chat/prompt", {"name": "nope"})[0] == 404
    app.settings.set("chat.prompts.on", False)
    assert api.get("chat/prompts")[0] == 403
