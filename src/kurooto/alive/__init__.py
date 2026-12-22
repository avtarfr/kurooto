"""Alive (0.11.0): Kurooto acts when something happens instead of only when its timetable says so.

    state.py    the one answer to "where are they now?": asleep, just woke, at the desk, on the phone, walking, in
                class, out, away, with the reason
    choose.py   how to bring something up: quietly, later, aloud, as a message, as a call
    loop.py     what happened that may matter, and carrying out the choice; what was kept for later

The feature is modules/alive.py (off by default); each part has its own switch under alive.*. It sits on Brain: what it
wants to say goes through Brain's gate and door and through Calm like any other message, so nothing here can be louder
than those allow.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from kurooto.app import App


def on(app: App) -> bool:
    """The Alive feature is on."""
    try:
        return bool(app.is_on("alive"))
    except Exception:
        return False


def part_on(app: App, part: str) -> bool:
    """One part of it: the feature and alive.<part> both on."""
    return on(app) and bool(app.settings.get(f"alive.{part}"))
