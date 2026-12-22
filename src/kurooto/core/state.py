"""Small JSON state files, written atomically. Always UTF-8: Windows would otherwise default to a code page."""

from __future__ import annotations

import copy
import json
import os
import threading
import time
from pathlib import Path


def jload(path, default=None):
    """The file's JSON, or a copy of `default` if it is missing or unreadable."""
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return copy.deepcopy(default)


def jsave(path, obj, mode: int = 0o600) -> None:
    """Write JSON atomically: a temporary file, then a rename over the target.

    On Windows an antivirus scanner or the search indexer can hold the target for a moment, which makes the
    rename fail with PermissionError, so it is retried briefly. File modes only mean something on POSIX.
    """
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f"{p.name}.tmp{os.getpid()}")
    tmp.write_text(json.dumps(obj, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    if os.name != "nt":
        os.chmod(tmp, mode)
    for attempt in range(10):
        try:
            os.replace(tmp, p)
            return
        except PermissionError:
            if attempt == 9:
                tmp.unlink(missing_ok=True)
                raise
            time.sleep(0.05 * (attempt + 1))


class Store:
    """One small file of a feature, read and changed under a lock: Store("x.json", rows=list, last=float) always has
    its keys, each of that kind (what the file has of another kind is put right)."""

    def __init__(self, name: str, **kinds: type):
        self.name, self.kinds, self._lock = name, kinds, threading.RLock()

    def load(self, app) -> dict:
        d = jload(app.paths.state / self.name, {})
        d = d if isinstance(d, dict) else {}
        for k, kind in self.kinds.items():
            if kind is float and isinstance(d.get(k), int):
                d[k] = float(d[k])
            elif not isinstance(d.get(k), kind):
                d[k] = kind()
        return d

    def change(self, app, fn):
        """fn(d) changes it in place; what fn returns comes back."""
        with self._lock:
            d = self.load(app)
            out = fn(d)
            jsave(app.paths.state / self.name, d)
            return out


def owner_only(db) -> None:
    """A database, and SQLite's -wal and -shm files beside it, readable by this account only (like the JSON files):
    it holds what you asked the AI and your reminders. File modes only mean something on POSIX."""
    if os.name == "nt":
        return
    for p in (Path(db), Path(f"{db}-wal"), Path(f"{db}-shm")):
        try:
            os.chmod(p, 0o600)
        except OSError:
            pass
