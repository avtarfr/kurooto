"""(0.10.5) A file sent with words goes to Chat (files.chat_first); /file files it into the notes."""

from __future__ import annotations

from kurooto.modules.base import Incoming
from kurooto.modules.files import Files


def make(env, tmp_path):
    env.app.settings.set("brain.main", "agy")
    env.on("chat")
    f = tmp_path / "paper.pdf"
    f.write_bytes(b"%PDF")
    got = []
    env.app.jobs.submit = lambda prompt, **kw: got.append(prompt)
    return Files(env.app), f, got


def msg(text, f=None):
    return Incoming(text, files=[f] if f else [], respond=lambda t, buttons=None: None)


def test_a_file_with_words_goes_to_chat_and_nothing_is_filed(env, tmp_path):
    files, f, got = make(env, tmp_path)
    assert files.take_files(msg("Explain how the derivation unfolds", f)) is None
    assert files.take_files(msg("for the ring model project", f)) is None  # a label too: Chat decides
    assert files.take_files(msg("", f)) is None and not got


def test_the_switch_off_files_every_file_as_before(env, tmp_path):
    files, f, got = make(env, tmp_path)
    env.app.settings.set("files.chat_first", False)
    assert files.take_files(msg("for the ring model project", f)) == "Filing it into your notes…"
    assert got and "for the ring model project" in got[0]


def test_file_command_files_the_attached_or_the_last_sent_file(env, tmp_path):
    files, f, got = make(env, tmp_path)
    assert "No file" in files._file_cmd(msg("/file"), "")
    files.take_files(msg("what is this?", f))  # sent to Chat; remembered
    assert files._file_cmd(msg("/file"), "for the course") == "Filing it into your notes…"
    assert "paper.pdf" in got[0] and "for the course" in got[0]
    got.clear()
    assert files._file_cmd(msg("/file", f), "") == "Filing it into your notes…" and got
    env.app.settings.set("files.recent_minutes", 0.0001)
    import time

    time.sleep(0.05)
    assert files._recent() == []
