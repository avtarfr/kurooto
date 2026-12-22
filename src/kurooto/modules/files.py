"""Files: photos, PDFs and documents you send land in your notes folder's inbox, or in your files folder's inbox when
you set one (files.folder: big files stay out of your notes and their history). With Chat on they go to Chat (0.10.5,
files.chat_first): the AI reads the file and answers what you wrote. /file files one into your notes properly (a note
that describes and links the file, in the right place); with chat_first off every file is filed like that."""

from __future__ import annotations

import os
import shutil
import time
from pathlib import Path

from kurooto.core import layout, places
from kurooto.core.config import register_defaults
from kurooto.core.state import jload, jsave
from kurooto.modules.base import Command, Incoming, Module

register_defaults(
    "files",
    {
        "chat_first": True,  # a file you send goes to Chat (the AI reads it and answers what you wrote); off: filed
        "recent_minutes": 120,  # /file with nothing attached files the files you sent in the last this many minutes
    },
)


class Files(Module):
    id = "files"
    title = "Files into notes"
    description = "Send a photo or PDF: the AI reads it and answers; /file files it into your notes."
    requires = ("telegram",)  # or the phone app's chat standing in for it (app.met)
    privacy = "Files are saved on this computer. With Chat on, the AI you picked reads them to answer or to file them."

    def take_files(self, msg: Incoming) -> str | None:
        caption = msg.text.strip()
        if self.app.is_on("chat") and self.setting("chat_first") is not False:
            self._remember(msg.files)  # (/file files them later) the AI reads them with what you wrote, in Chat
            return None
        files = self._kept(msg.files)
        rel = [layout.shown(self.app, f) for f in files]
        self.app.events.emit("files_in", n=len(rel))
        if not self.app.is_on("chat"):
            return f"Saved to {', '.join(rel)}."
        return self.file_them(files, caption, msg.message_id)

    def _kept(self, files) -> list[Path]:
        """(0.10.8) A file attached on the dashboard waits in Kurooto's own state: what's filed or saved is a copy of
        it in the inbox, where the other files you send are."""
        held, out = places.chat_files(self.app), []
        for f in map(Path, files or []):
            if Path(os.path.abspath(f)).parent == held:
                inbox = layout.file_dir(self.app, "inbox")
                inbox.mkdir(parents=True, exist_ok=True)
                dest = inbox / f.name  # the time, a random id and its name: never another file's
                if not dest.exists():
                    shutil.copyfile(f, dest)
                f = dest
            out.append(f)
        return out

    def file_them(self, files: list, what: str = "", reply_to=None) -> str:
        """Ask the AI to file these files: a note in the right place that says what each is and links to it."""
        files = self._kept(files)
        rel = [layout.shown(self.app, f) for f in files]
        outside = layout.files_root(self.app) is not None  # files.folder: files stay out of the notes
        where = "outside the notes folder" if outside else "in the notes folder"
        tidy = (
            "where it is (never copy a file into the notes folder)"
            if outside
            else "(move the file next to that note if that's tidier)"
        )
        prompt = (
            f"These files were just sent and saved {where}: {', '.join(rel)}."
            + (f" The sender wrote: {what}." if what else "")
            + " File them sensibly: create or update a note in the right place that says what each file is "
            f"and links to it {tidy}, then reply with where it went in one line."
        )
        self.app.jobs.submit(prompt, title=f"File: {Path(files[0]).name}", reply_to=reply_to, effort="medium")
        self.app.events.emit("files_filed", n=len(files))
        return "Filing it into your notes…"

    # ----------------------------------------------------------------------------------------------- /file
    def _recent_file(self):
        return self.app.paths.state / "files-recent.json"

    def _remember(self, files) -> None:
        paths = [str(f) for f in files or []]
        if paths:
            jsave(self._recent_file(), {"at": time.time(), "files": paths})

    def _recent(self) -> list[Path]:
        row = jload(self._recent_file(), {}) or {}
        if time.time() - float(row.get("at") or 0) > 60 * float(self.setting("recent_minutes") or 120):
            return []
        return [Path(f) for f in row.get("files") or [] if Path(f).is_file()]

    def _file_cmd(self, msg: Incoming, arg: str) -> str:
        files = [Path(f) for f in msg.files] or self._recent()
        if not files:
            return "No file to file: send one with /file, or use /file just after sending it."
        if not self.app.is_on("chat"):
            return "Filing needs Chat on (an AI to write the note)."
        return self.file_them(files, arg.strip(), msg.message_id)

    def commands(self):
        return [
            Command(
                "file",
                "file the file you sent into your notes (a note that says what it is and links to it): "
                "/file with the file, or just after sending it; /file for the linear algebra course says where",
                self._file_cmd,
            )
        ]
