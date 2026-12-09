"""The Chat page's prompt picker (0.10.0, dashboard.chat_prompts; core/promptlib.py): it lists and opens the same
prompt library /prompts and /prompt use (modules/library.py), README and hidden files left out as there; $ARGUMENTS
takes what's given; the switch turns it off. /prompts and /prompt themselves are tested in test_skills.py."""

from __future__ import annotations

from kurooto.core import promptlib
from kurooto.web.api import Api
from tests.unit.test_chat_sessions import chat  # noqa: F401 (the shared fixture)
from tests.unit.test_phone import phone  # noqa: F401 (the chat fixture's own)


def library(app):
    from kurooto.core import layout

    base = layout.path(app, "prompts")
    (base / "study").mkdir(parents=True)
    (base / "study" / "exam-prep.md").write_text("---\ntitle: Exam prep pack\n---\nPrepare me for <course>.\n")
    (base / "critique.md").write_text("---\ntitle: Critique\n---\nCritique this plan: $ARGUMENTS\nScore it.\n")
    return base


def test_the_picker_lists_and_fills_the_prompt_library(chat):  # noqa: F811
    app = chat.app
    library(app)
    rows = {r["name"]: r for r in promptlib.listing(app)}
    assert sorted(rows) == ["critique", "study/exam-prep"]
    assert rows["study/exam-prep"]["title"] == "Exam prep pack"
    assert rows["study/exam-prep"]["description"] == "Prepare me for <course>."
    assert rows["critique"]["args"] is True and rows["study/exam-prep"]["args"] is False
    assert promptlib.text(app, "critique", "L96 forcing") == "Critique this plan: L96 forcing\nScore it."
    assert promptlib.text(app, "exam-prep") == "Prepare me for <course>."  # by file name, as /prompt finds it
    assert promptlib.text(app, "nope") is None
    api = Api(app)
    code, out = api.get("chat/prompts")
    assert code == 200 and [r["name"] for r in out["prompts"]] == ["critique", "study/exam-prep"]
    assert api.get("chat/prompt", {"name": "study/exam-prep"})[1]["text"] == "Prepare me for <course>."
    assert api.get("chat/prompt", {"name": "nope"})[0] == 404
    app.settings.set("dashboard.chat_prompts", False)
    assert promptlib.listing(app) == [] and api.get("chat/prompts")[0] == 403
