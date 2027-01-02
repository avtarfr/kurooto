"""(0.16.11, dashboard.chat_history) Chat messages that have left the app's window (calls/chat.json keeps the last 100
of each chat for 7 days) are moved here instead of being dropped, and the Chat page and the terminal load them as you
scroll up. SQLite in <state>/calls/chat-older.db; nothing here is sent anywhere."""

from __future__ import annotations

import contextlib
import json
import sqlite3
from collections.abc import Iterator
from pathlib import Path

from kurooto.core.state import owner_only

TABLE = (
    "CREATE TABLE IF NOT EXISTS msgs "
    "(seq INTEGER PRIMARY KEY, id TEXT NOT NULL UNIQUE, session TEXT NOT NULL, at INTEGER NOT NULL, body TEXT NOT NULL)"
)
SAVE = (
    "INSERT INTO msgs (id, session, at, body) VALUES (?, ?, ?, ?) "
    "ON CONFLICT(id) DO UPDATE SET session=excluded.session, at=excluded.at, body=excluded.body"
)


def _kept(m: dict) -> dict:
    """A message as it's kept: without its buttons' data (they've expired), so only links stay as buttons."""
    out = {k: v for k, v in m.items() if k != "_data"}
    if out.get("buttons"):
        out["buttons"] = [b for b in out["buttons"] if "url" in b]
    out["pushed"] = True  # never sent to the call line again by itself
    return out


class Older:
    def __init__(self, folder: Path):
        self.file = folder / "chat-older.db"

    @contextlib.contextmanager
    def _db(self) -> Iterator[sqlite3.Connection]:
        self.file.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.file, timeout=10)
        try:
            with db:
                db.execute(TABLE)
                db.execute("CREATE INDEX IF NOT EXISTS msgs_session ON msgs (session, at, seq)")
                yield db
        finally:
            db.close()
            owner_only(self.file)

    def keep(self, msgs: list[dict]) -> None:
        """Save these, oldest first; one already here is replaced."""
        rows = [
            (str(m["id"]), str(m.get("session") or "main"), int(m.get("at") or 0),
             json.dumps(_kept(m), ensure_ascii=False))
            for m in msgs
            if m.get("id")
        ]  # fmt: skip
        if rows:
            with self._db() as db:
                db.executemany(SAVE, rows)

    def keys(self, sid: str) -> list[tuple[int, str]]:
        """(at, id) of one chat's messages here, oldest first: enough to page without reading them all."""
        if not self.file.exists():
            return []
        with self._db() as db:
            return db.execute("SELECT at, id FROM msgs WHERE session = ? ORDER BY at, seq", (sid,)).fetchall()

    def some(self, ids: list[str]) -> dict[str, dict]:
        if not ids or not self.file.exists():
            return {}
        out = {}
        with self._db() as db:
            for i in range(0, len(ids), 500):
                part = ids[i : i + 500]
                marks = ",".join("?" * len(part))
                sql = f"SELECT id, body FROM msgs WHERE id IN ({marks})"  # noqa: S608 (marks: only "?")
                for mid, body in db.execute(sql, part):
                    out[mid] = json.loads(body)
        return out

    def get(self, mid: str) -> dict | None:
        return self.some([mid]).get(mid)

    def all(self) -> list[dict]:
        """Every chat's messages here, oldest first (search)."""
        if not self.file.exists():
            return []
        with self._db() as db:
            return [json.loads(body) for (body,) in db.execute("SELECT body FROM msgs ORDER BY at, seq")]

    def forget(self, sid: str) -> None:
        """A chat was deleted: its messages go from here too."""
        if self.file.exists():
            with self._db() as db:
                db.execute("DELETE FROM msgs WHERE session = ?", (sid,))
