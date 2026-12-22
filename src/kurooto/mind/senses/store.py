"""Where the senses keep what they saw: raw events for 7 days, then only daily totals.

    <state>/mind-senses/senses.db     events(t, sensor, kind, target, n), days(day, sensor, key, value) and
                                      seen(sensor, t, value, need, need_t): each sense's last reading (0.10.7)

Only text-free things go in: a sensor name, a kind, a short shape or hash as the target, a number. Raw events older than
`KEEP_DAYS` are folded into per-day totals ("minutes on glacier-flow") and deleted. `forget_today` and `off` remove a
sensor's rows. Nothing here is ever sent anywhere.
"""

from __future__ import annotations

import datetime as dt
import sqlite3
import threading
import time
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

    from kurooto.app import App

KEEP_DAYS = 7
DROPPED = tuple(
    f"phone:{s}" for s in ("steps", "usage", "wifi")
)  # (0.10.7) not senses now: old rows expire
SCHEMA = """
create table if not exists events(
  t real not null, sensor text not null, kind text not null, target text not null default '', n real not null default 0
);
create index if not exists events_t on events(sensor, t);
create table if not exists days(
  day text not null, sensor text not null, key text not null, value real not null, primary key(day, sensor, key)
);
create table if not exists seen(
  sensor text primary key, t real not null default 0, value text not null default '',
  need text not null default '', need_t real not null default 0
);
"""
_lock = threading.Lock()
UPSERT = "insert into days values (?,?,?,?) on conflict(day, sensor, key) do update set value = value + excluded.value"


def path(app: App) -> Path:
    return app.paths.state / "mind-senses" / "senses.db"


def _db(app: App) -> sqlite3.Connection:
    p = path(app)
    p.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(p, timeout=10)
    db.executescript(SCHEMA)
    return db


def add(app: App, sensor: str, kind: str, target: str = "", n: float = 0.0, t: float | None = None) -> None:
    with _lock:
        db = _db(app)
        with db:
            db.execute(
                "insert into events values (?,?,?,?,?)",
                (t or time.time(), sensor[:20], kind[:30], target[:80], float(n)),
            )
        db.close()


def events(app: App, sensor: str, since: float = 0.0, kind: str | None = None) -> list[dict]:
    if not path(app).exists():
        return []
    with _lock:
        db = _db(app)
        q, a = "select t, kind, target, n from events where sensor=? and t>=?", [sensor, since]
        if kind:
            q, a = q + " and kind=?", [*a, kind]
        rows = db.execute(q + " order by t", a).fetchall()
        db.close()
    return [{"t": t, "kind": k, "target": g, "n": n} for t, k, g, n in rows]


def mark(app: App, sensor: str, t: float | None = None, value: str = "") -> None:
    """A sense read: when (the newest wins) and what, in words. Kept past the raw rows' 7 days."""
    t = t or time.time()
    with _lock:
        db = _db(app)
        with db:
            db.execute("insert or ignore into seen(sensor) values (?)", (sensor[:20],))
            db.execute("update seen set t=?, value=? where sensor=? and t<=?", (t, value[:120], sensor[:20], t))
        db.close()


def need(app: App, sensor: str, why: str, t: float | None = None) -> None:
    """A sense said it can't read for want of a permission."""
    with _lock:
        db = _db(app)
        with db:
            db.execute("insert or ignore into seen(sensor) values (?)", (sensor[:20],))
            db.execute("update seen set need=?, need_t=? where sensor=?", (why[:30], t or time.time(), sensor[:20]))
        db.close()


def seen(app: App) -> dict[str, dict]:
    """{sensor: {t, value, need, need_t}}; a sense with rows from before 0.10.7 gets its time from them (a day's
    totals give the day only)."""
    if not path(app).exists():
        return {}
    with _lock:
        db = _db(app)
        rows = db.execute("select sensor, t, value, need, need_t from seen").fetchall()
        old = dict(db.execute("select sensor, max(t) from events group by sensor").fetchall())
        days = db.execute("select sensor, max(day) from days group by sensor").fetchall()
        db.close()
    for sensor, day in days:
        old.setdefault(sensor, dt.datetime.fromisoformat(day).timestamp())
    out = {s: {"t": t, "value": v, "need": n, "need_t": nt} for s, t, v, n, nt in rows}
    for sensor, t in old.items():
        row = out.setdefault(sensor, {"t": 0.0, "value": "", "need": "", "need_t": 0.0})
        row["t"] = row["t"] or t
    return out


def day_start(now: float | None = None) -> float:
    d = dt.datetime.fromtimestamp(now or time.time()).replace(hour=0, minute=0, second=0, microsecond=0)
    return d.timestamp()


def bump(app: App, day: str, sensor: str, key: str, value: float) -> None:
    with _lock:
        db = _db(app)
        with db:
            db.execute(
                UPSERT,
                (day, sensor, key[:60], float(value)),
            )
        db.close()


def totals(app: App, sensor: str, day: str) -> dict[str, float]:
    if not path(app).exists():
        return {}
    with _lock:
        db = _db(app)
        rows = db.execute("select key, value from days where day=? and sensor=?", (day, sensor)).fetchall()
        db.close()
    return {k: v for k, v in rows}


def rollup(app: App, now: float | None = None) -> int:
    """Fold raw events older than KEEP_DAYS into the days table (counts per kind:target) and delete them."""
    if not path(app).exists():
        return 0
    cut = (now or time.time()) - KEEP_DAYS * 86400
    with _lock:
        db = _db(app)
        old = db.execute("select t, sensor, kind, target, n from events where t<?", (cut,)).fetchall()
        with db:
            for t, sensor, kind, target, n in old:
                if sensor in DROPPED:
                    continue
                day = dt.datetime.fromtimestamp(t).date().isoformat()
                key = f"{kind}:{target}" if target else kind
                db.execute(
                    UPSERT,
                    (day, sensor, key[:60], n if sensor == "phone:screen" else n or 1.0),  # (0 minutes is 0)
                )
            db.execute("delete from events where t<?", (cut,))
        db.close()
    return len(old)


def forget_range(app: App, lo: float, hi: float) -> int:
    """/forget: every sensor's raw events in [lo, hi) and the daily totals of the days in it."""
    if not path(app).exists():
        return 0
    d0, d1 = dt.date.fromtimestamp(lo).isoformat(), dt.date.fromtimestamp(min(hi, time.time() + 86400)).isoformat()
    with _lock:
        db = _db(app)
        with db:
            n = db.execute("delete from events where t>=? and t<?", (lo, hi)).rowcount
            n += db.execute("delete from days where day>=? and day<?", (d0, d1)).rowcount
            db.execute("delete from seen where t>=? and t<?", (lo, hi))
        db.close()
    return max(0, n)


def forget(app: App, sensor: str | None = None, today_only: bool = True) -> int:
    """Remove a sensor's (or every sensor's) rows: today's, or all of them."""
    if not path(app).exists():
        return 0
    start = day_start() if today_only else 0.0
    with _lock:
        db = _db(app)
        w, a = "t>=?", [start]
        if sensor:
            w, a = w + " and sensor=?", [*a, sensor]
        n = db.execute(f"select count(*) from events where {w}", a).fetchone()[0]  # noqa: S608 (fixed fragments)
        with db:
            db.execute(f"delete from events where {w}", a)  # noqa: S608
            dq = "delete from days where day>=?" if today_only else "delete from days where 1=1"
            da = [dt.date.today().isoformat()] if today_only else []
            if sensor:
                dq, da = dq + " and sensor=?", [*da, sensor]
            db.execute(dq, da)
            sq, sa = "delete from seen where t>=?", [start]
            if sensor:  # ("phone:places:ok" goes with "phone:places")
                sq, sa = sq + " and (sensor=? or sensor like ? || ':%')", [*sa, sensor, sensor]
            db.execute(sq, sa)
        db.close()
    return n
