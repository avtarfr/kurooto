"""(0.10.5) A file sent with a question is answered, not just filed: Files steps aside for Chat."""

from __future__ import annotations

from kurooto.modules.base import Incoming
from kurooto.modules.files import ASKS, Files


def test_what_counts_as_a_question_about_the_file():
    for q in (
        "Explain how the Cholesky Decomposition derivation unfolds",
        "what is this?",
        "please summarise",
        "check it",
    ):
        assert ASKS.search(q), q
    for note in ("linear algebra", "for the ring model project", "week 3 notes"):
        assert not ASKS.search(note), note


def test_a_question_goes_on_to_chat_and_a_note_is_still_filed(env, tmp_path):
    app = env.app
    env.app.settings.set("brain.main", "agy")
    env.on("chat")
    try:
        f = tmp_path / "paper.pdf"
        f.write_bytes(b"%PDF")
        files = Files(app)
        got = []
        app.jobs.submit = lambda prompt, **kw: got.append(prompt)
        ask = Incoming("Explain how the derivation unfolds", files=[f], respond=lambda t, buttons=None: None)
        assert files.take_files(ask) is None and not got
        note = Incoming("for the ring model project", files=[f], respond=lambda t, buttons=None: None)
        assert files.take_files(note) == "Saved; filing it into your notes…" and got
    finally:
        pass
