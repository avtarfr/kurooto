"""The AI job queue: requests that may take minutes run in the background and the answer comes back to you.

CLI brains (agy, Claude Code) run one job at a time; API brains may run a few at once. If the main brain can't do a
request (rate-limited, signed out, refused, failed, or no answer) and a fallback brain is set, the job is retried on
the fallback. As a last resort the Gemini key hands over to an agent program that has worked here before; an agent
program doesn't roll over to the Gemini key (its free limit is small). The answer then says so in one line.

Free limits (core/quota.py): background work skips a limit that's kept for you (past quota.background_pct of the day,
or used up) and waits in the queue for its reset (not_before) instead of being dropped; your own requests try a
used-up limit last, and a used-up limit is told in one plain line.

No internet (core/helper.py): a request that needs it waits in the queue (held_until) instead of failing, you're told
once, and it runs when the connection is back, its answer saying it waited; one that waited local_helper.hold_h ends
with a message. A request that failed because the connection went during it waits the same way.

Three lanes, each running one request at a time: yours ("you": what you asked on Telegram, a call, the terminal or
the dashboard), work nobody is waiting for ("bg": background=True, automatic revision packs, routines, the morning
plan), and a second lane of that work ("chk": the concept graph's second looks and linking, so its checking AI runs
beside the first). Your request never waits behind a background one.

A watchdog ends a request that is stuck: no AI at work on it and no program running for jobs.stuck_min minutes
(10), or still going past its time limit plus a grace. It ends as failed with a plain message. You can cancel what's
running or waiting (/jobs, the dashboard's AI jobs page, `kurooto jobs --cancel ID`); a running agent program is
stopped with everything it started.

The plan line (jobs.plan_line, 0.6.0): when one of your text requests is likely to take more than PLAN_S seconds
(the median of your last requests on that AI and effort, from at least 3), one short line comes first ("Searching your
notes, then answering (about 40 s with agy)."), from what's known before it runs: a file you sent, a link, remembered
items, words about your notes. Never on a call (calls' requests are quiet, and none while you're on one), never for
background work.
"""

from __future__ import annotations

import asyncio
import datetime
import json
import os
import re
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, replace
from pathlib import Path
from typing import TYPE_CHECKING

import psutil

from kurooto import providers
from kurooto.core import limits as caps
from kurooto.core import proc
from kurooto.core.config import register_defaults
from kurooto.core.mcp import ENV_JOB, command, run_env
from kurooto.core.state import owner_only
from kurooto.core.tools import run_tool, tools_for
from kurooto.mind import records
from kurooto.providers import effort as effort_mod
from kurooto.providers.agy import Agy
from kurooto.providers.base import DEEP, Result, Task, Verdict, short_model
from kurooto.providers.context import fresh_context, guest_context, headless_context

if TYPE_CHECKING:
    from kurooto.app import App

SCHEMA = """
create table if not exists jobs (
    id text primary key, title text, prompt text, effort_req text, effort text, status text, verdict text,
    brain text, reply_to text, quiet integer, created real, started real, finished real, seconds real,
    result text, detail text, then_action text, then_payload text
);
create index if not exists jobs_status on jobs(status, created);
create index if not exists jobs_created on jobs(created);  -- recent(): the dashboard's every 2 s (0.6.1)
create table if not exists attempts (job text, brain text, verdict text, at real, seconds real, tool_calls integer);
create index if not exists attempts_at on attempts(at);
"""
register_defaults(
    "jobs",
    {
        "stuck_min": 10,  # the watchdog: minutes with no AI at work and no program running
        "receipt": True,  # a quiet last line under each answer: which AI, effort, time, limit used, what it did
        "header": True,  # (0.8.17) a first line on each answer: "[AI · effort] what you asked"; off: the answer alone
        "plan_line": True,  # a short "Searching your notes, then answering" first, when a text answer will take 20 s+
        "inspect": True,  # (0.10.0) what each of the last SENT_KEEP requests was sent, in memory, for "context"
        "nudge": True,  # (0.10.0) add an instruction to a running request: it gets it with its next tool result
        "live_steps": True,
        # (0.10.1) how many requests each lane runs at once (you: your own; bg, chk: automatic work), and at most how
        # many at once per AI ({"agy": 1}; an AI not named: no limit of its own)
        "parallel": {"you": 1, "bg": 1, "chk": 1, "arena": 3},
        "per_brain": {},  # (0.10.0) the AI jobs page shows a running request's last tool uses as they happen
        # (0.10.3) an API brain's long tool loop shortens its oldest tool results to stay within this many characters
        # (0: never); the latest few stay whole
        "compact_tools": 120000,
        "plan": True,  # (0.10.3) /plan <task>: a plan first, shown with Go / Cancel, then done step by step
        # (0.10.4) /loop <goal>: a plan you approve, then rounds of work and a check until it's done or the budget is
        # used (core/loops.py). On since 0.12.1: nothing runs until you type it and press Go. Roles are
        # "<AI>[:<model>][@<effort>]"; an AI that isn't set up is replaced by your main one.
        "loop": True,
        "loop_rounds": 4,
        "loop_minutes": 30,
        "loop_planner": "claude:opus@medium",
        "loop_driver": "claude:sonnet@high",
        "loop_checker": "claude:opus@medium",
        "loop_subagents": False,  # Claude Code's own subagents (brain.claude.subagents) inside a loop's rounds
        # (0.12.1) /agents <task>: split among AIs that work at the same time, then put together (arena/team.py)
        "agents": True,
        "agents_max": 4,
        "agents_ask": True,  # show the parts with Go before any starts
        "agents_who": "",  # "<AI>[:<model>][@<effort>]"; empty: your main AI
        "checkpoints": True,  # (0.10.3) files an AI request changes are kept as they were, step by step (/rewind)
        "scripts": True,  # (0.10.3) `kurooto ask --json/--brain/...`: an AI request from a script (tools_api.py run)
    },
)


def _int(v, default: int) -> int:
    try:
        return max(0, int(v if v is not None else default))
    except (TypeError, ValueError):
        return default


register_defaults(
    "code",
    {
        "on": False,  # (0.10.3) a run_python tool for every AI, in a sandbox with no network (core/coderun.py)
        "python": "",  # the Python it runs (e.g. a conda env's, for numpy and matplotlib); empty: python3
        "timeout_s": 60,  # a run is stopped after this long
    },
)
register_defaults(
    "images",
    {
        "on": False,  # (0.10.3) /image and a make_image tool: pictures from your Gemini key (core/images.py)
        "model": "gemini-2.5-flash-image",  # the Gemini model that draws
    },
)
register_defaults(
    "hooks",
    {
        "on": True,  # (0.10.3) your own commands when the AI uses a tool or a request ends (core/hooks.py)
        "list": [],  # [{"when": "before_tool" | "after_tool" | "job_end", "match": "edit_note|write_*", "run": [...]}]
    },
)

LONG = 7000  # longer answers are also sent as a document
PLAN_S = 20  # a request expected to take longer than this gets the plan line first
PLAN_SAMPLES = 3  # past requests on that AI and effort needed before guessing
NOTES_CUE = re.compile(r"(?i)\b(?:my|the|in|from|of)\s+(?:own\s+)?notes?\b|\bnotes?\s+(?:on|about)\b|\bvault\b")
URL = re.compile(r"https?://\S+")
LANE_DEFAULT = {"arena": 3}  # (0.12.1) Competition's and Ring mode's: side by side, never in front of your own
LANES = (
    "you",
    "bg",
    "chk",
    "arena",
    "thread",  # (0.13.0) what the threads of a project work on by themselves (kurooto/crew), threads.at_once of them
)  # your own requests; work nobody is waiting for; a second kind of that work, so two
# AI programs (agy and Claude Code) can each have a job running at once
FRESH_KEEP_S = 120  # (0.12.1) a fresh chat's answer stays here this long, for a terminal waiting for it
TEXT_WEB = 2  # (0.12.1) submit's text_only: just text, with the web search allowed (kurooto/arena)
GRACE_S = 120  # the watchdog's grace past a try's time limit (and the brain's own grace)
ACTIVE = ("queued", "running")
FOLLOW_GRACE_S = 120  # (settled) a job that ended here this recently may still be on its way to its follow-up
RETRY = (Verdict.RATE_LIMITED, Verdict.AUTH, Verdict.ERROR, Verdict.DENIED, Verdict.EMPTY)  # the next brain tries
GEMINI_KEY = "gemini.api_key"  # also what calls and voice notes use
MAX_STEPS = 200  # tool uses kept per running request (its tool log)
PARALLEL_MAX = 4  # (0.10.1, jobs.parallel) a lane runs at most this many requests at once
NUDGE_MAX = 1000  # (0.10.0, jobs.nudge) an instruction added mid-run, at most this long
SENT_KEEP = 50  # (0.10.0, jobs.inspect) requests whose exact context is kept, in memory only, newest last
DENIED_HELP = Agy.denied_help  # what an AI that was refused says (providers/agy.py); a brain's own is `denied_help`
SHORT = {"agy": "agy", "gemini": "your Gemini key", "claude": "Claude Code"}
_TURN = threading.local()  # (0.8.16) turn_options(): what the next request this thread queues gets
NAMES = {**SHORT, "gemini": "Gemini", "ollama": "Ollama", "custom": "your AI service", "freellmapi": "your AI service"}
GAVE_UP = "It waited for the internet connection"  # the start of the message when a request waited too long
RECEIPT_MAX = 160  # the run receipt is one line, at most this long (who decided and answered, with models)
# the run receipt's "what it did", from its tool log: a tool -> (what it did, the thing it counts; "" = said once)
ACTS = {
    "search_notes": ("searched notes", ""),
    "list_notes": ("searched notes", ""),
    "note_timeline": ("searched notes", ""),
    "search_history": ("searched past answers", ""),
    "read_note": ("read", "note"),
    "write_note": ("wrote", "note"),
    "add_to_note": ("added to", "note"),
    "edit_note": ("edited", "note"),
    "tick_task": ("ticked", "task"),
    "list_files": ("looked through files", ""),
    "read_file": ("read", "file"),
    "read_course_file": ("read", "file"),
    "read_book": ("read books", ""),
    "fetch_url": ("read", "web page"),
    "add_reminder": ("set", "reminder"),
    "change_reminder": ("changed", "reminder"),
    "set_alarm": ("set", "alarm"),
    "add_deadline": ("added", "deadline"),
    "move_deadline": ("moved", "deadline"),
    "mark_deadline_done": ("ticked off", "deadline"),
    "remove_deadline": ("removed", "deadline"),
    "schedule_call": ("set up", "call"),
    "call_now": ("rang", "call"),
    "remember": ("remembered", "preference"),
    "send_message": ("sent", "message"),
    "send_file": ("sent", "file"),
    "send_files": ("sent", "file"),
    "ask_user": ("asked", "question"),
    "draft_reply": ("drafted", "reply"),
}

FRIENDLY = {
    Verdict.DENIED: "The AI stopped without an answer: it tried something unattended runs aren't allowed to do. "
    "Rephrase it, or do that part yourself.",
    Verdict.EMPTY: "The AI gave no answer this time. Try rephrasing.",
    Verdict.TIMEOUT: "No answer in time; the request was stopped.",
    Verdict.AUTH: "{brain} isn't signed in any more (or its key stopped working). Open the setup page "
    "(kurooto open) → AI → Sign in again.",
    Verdict.RATE_LIMITED: "{brain} has hit its usage limit for now.",
    Verdict.ERROR: "Something went wrong talking to {brain}.",
    Verdict.CANCELLED: "Cancelled.",
    Verdict.STUCK: "It got stuck (nothing was happening), so I stopped it. Send it again to try once more.",
}


@dataclass
class Job:
    id: str
    title: str
    prompt: str
    effort_req: str
    effort: str | None
    status: str  # queued | running | ok | failed
    verdict: str | None
    brain: str | None
    reply_to: str | None
    quiet: bool
    created: float
    seconds: float | None
    result: str | None
    started: float | None = None
    lane: str = "you"
    not_before: float | None = None
    background: bool = False
    model: str | None = None  # the model that answered (agy's --model, Claude Code's own report)
    receipt: str | None = None  # the run receipt


def fresh_folder(app, jid: str) -> Path:
    """(0.12.1, a fresh chat) An empty working folder for one request; the ones before it are cleared away."""
    import shutil

    top = app.paths.state / "fresh"
    for d in top.glob("j*") if top.is_dir() else ():
        if time.time() - d.stat().st_mtime > 6 * 3600:
            shutil.rmtree(d, ignore_errors=True)
    (top / jid).mkdir(parents=True, exist_ok=True)
    return top / jid


def guest_folder(app) -> Path:
    """(voice id) The working folder of a guest's request: <state>/guest, emptied before each run, so an agent program
    starts somewhere with nothing of yours in it."""
    import shutil

    d = app.paths.state / "guest"
    if d.exists():
        shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True, exist_ok=True)
    return d


def _process(pid: int) -> str:
    """A process's pid and start time: a pid alone can belong to another program after a reboot."""
    return f"{pid}:{psutil.Process(pid).create_time():.2f}"


RUNNER = _process(os.getpid())


def _alive(runner: str | None) -> bool:
    try:
        pid = int(str(runner).split(":")[0])
        return _process(pid) == runner
    except (psutil.Error, ValueError):
        return False


class Jobs:
    def __init__(self, app: App):
        self.app = app
        self.dir = app.paths.state / "jobs"
        self.dir.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(app.paths.state / "jobs.db", check_same_thread=False, isolation_level=None)
        owner_only(app.paths.state / "jobs.db")
        self._db.execute("pragma journal_mode=wal")
        had_attempts = self._db.execute("select 1 from sqlite_master where name='attempts'").fetchone()
        self._db.executescript(SCHEMA)
        if not had_attempts:  # /usage counts every try at a brain; older databases start from their jobs
            self._db.execute(
                "insert into attempts(job, brain, verdict, at, seconds, tool_calls) select id, brain, verdict, "
                "coalesce(finished, created), seconds, 0 from jobs where brain is not null and verdict is not null"
            )
        self._lock = threading.Lock()
        self._wake: asyncio.Event | None = None
        self._loop = None
        self.then_actions: dict = {}  # name -> fn(job, result)
        # fn(job, result, info) after every finished request, its then-action included; info: "steps" (its tool log:
        # [{"name", "args"}]), "then", "payload". Learns from its own work (modules/learning.py) watches here
        self.watchers: list = []
        # (0.11.0) fn(job, result, steps) -> True when a failed request was started again: nothing is said about it here
        self.rescue = None
        self.steps: dict[str, list[dict]] = {}  # a running request's tool log (note_step), dropped when it ends
        self.recalled: dict[str, int] = {}  # a running request's remembered items (core/assembler.py), for its receipt
        # (0.10.0, jobs.inspect) job -> what it was sent (context, its parts, tools, the AIs in order): memory only,
        # never written to disk (it holds memory lines and your profile), the last SENT_KEEP requests
        self.sent: dict[str, dict] = {}
        self.nudges: dict[str, list[str]] = {}  # (0.10.0, jobs.nudge) job -> your notes not yet handed to it
        self.decided: dict[str, dict] = {}  # a running request's quick decision (its effort): who made it, its model
        # (0.8.14) the job gate: fn(info) -> a time to look again (epoch seconds), or None to let it run. Asked before
        # automatic work starts (never your own requests, nor one someone waits for); info: id, lane, why, title, brain
        self.gates: list = []
        # (0.9.0) first in line: name -> fn(info) -> True for a job that goes before others of its kind (after any
        # someone waits for) and, when its effort was picked automatically, one step higher (modules/exam_season.py)
        self.boosts: dict = {}
        if "background" not in [r[1] for r in self._db.execute("pragma table_info(jobs)")]:  # older databases
            self._db.execute("alter table jobs add column background integer default 0")
        if "runner" not in [r[1] for r in self._db.execute("pragma table_info(jobs)")]:  # which process runs it
            self._db.execute("alter table jobs add column runner text")
        if "text_only" not in [r[1] for r in self._db.execute("pragma table_info(jobs)")]:
            self._db.execute("alter table jobs add column text_only integer default 0")
        if "audience" not in [r[1] for r in self._db.execute("pragma table_info(jobs)")]:  # (voice id) "guest"
            self._db.execute("alter table jobs add column audience text default ''")
        if "not_before" not in [r[1] for r in self._db.execute("pragma table_info(jobs)")]:  # waits for a reset
            self._db.execute("alter table jobs add column not_before real")
        if "why" not in [r[1] for r in self._db.execute("pragma table_info(jobs)")]:  # (calm) the answer's reason
            self._db.execute("alter table jobs add column why text")
        have = [r[1] for r in self._db.execute("pragma table_info(jobs)")]
        for col, kind in (
            ("lane", "text default 'you'"),
            ("proc", "text"),
            ("activity", "real"),
            ("deadline", "real"),
            ("brain_req", "text"),
            ("receipt", "text"),
            ("effort_from", "text"),
            ("corrected", "text"),
            ("held", "real"),
            ("held_until", "real"),
            ("model", "text"),
            ("images", "text"),
            ("scratch", "text"),
            ("yield_until", "real"),
            ("project", "text"),
            ("model_req", "text"),
            ("deep", "text"),
            ("bump", "integer default 0"),
            ("alone", "integer default 0"),
        ):
            if col not in have:  # the lane; the agent program running it; the last sign of life; a try's deadline;
                # the AI it was pinned to; the run receipt; what picked its effort and your words when you said its
                # answer missed (both for Dream RSI part three, core/tuning.py); when it first waited for the
                # internet, and until when (core/helper.py); the model that answered; pictures it looks at (a JSON
                # list of paths); (0.10.0) the project a request was made in (core/projectspace.py)
                self._db.execute(f"alter table jobs add column {col} {kind}")
        self._stops: dict[str, threading.Event] = {}  # job -> set when it's cancelled or ended by the watchdog
        self._following: set[str] = set()  # jobs whose follow-up (then_action) is running in this process now
        self._fresh_at = 0.0  # (0.12.1) when fresh chats' words were last cleared from here
        # lane -> [(job, the thread running it)]: up to jobs.parallel of them at once (0.10.1)
        self._lanes: dict[str, list[tuple[str, threading.Thread]]] = {}
        # (0.8.16) job -> its hooks from turn_options: on_text(key, text so far) as the answer is written, on_start(
        # brain id) as each AI starts on it. Memory only; dropped when the job ends
        self.hooks: dict[str, dict] = {}

    # ------------------------------------------------------------------------------------- the queue
    def submit(
        self,
        prompt: str,
        title: str | None = None,
        effort: str = "auto",
        reply_to=None,
        quiet: bool = False,
        then: str | None = None,
        then_payload: dict | None = None,
        background: bool = False,
        text_only: bool = False,
        why: str | None = None,
        lane: str | None = None,
        brain: str | None = None,
        offline: bool = False,
        images: list | None = None,
        scratch: str | None = None,
        audience: str = "",
        project: str = "",
        model: str | None = None,
        alone: bool = False,
    ) -> str:
        """Queue an AI request. background=True: work nobody is waiting for, which waits for the charger when the
        laptop is on battery. text_only=True: the answer is just text (agent programs are told to use no tools);
        TEXT_WEB (0.12.1): the same, but it may search the web.
        why: the answer's reason when it comes by itself (core/calm.py, e.g. "research.papers"); otherwise it's an
        answer to something asked, never held.
        lane: "you" (your own request), "bg" / "chk" (automatic work) or "arena" (kurooto/arena); unset, background
        work goes in "bg".
        brain: run it on this AI (agy, claude, gemini, ...) instead of the main one; another AI program takes over if
        it can't.
        alone: (0.16.10) with `brain`: that AI or none. No other AI stands in, at a limit or signed out either.
        offline: the internet is down and the caller told you it waits (modules/chat.py): it waits from now.
        images: pictures it looks at (paths): an API brain gets them with the request; the prompt says where they are
        for agent programs, which open them.
        scratch: the id of the scratch folder it works in (core/scratch.py): it may write there and nowhere else.
        audience: "guest" (Voice ID: someone else's voice, core/guest.py): a sealed run with none of your data, no
        tools, no MCP, an empty working folder and a guest context; "fresh" (0.12.1, modules/chat.py): you, asking
        with none of your notes, memory or profile, the web allowed, and its words blanked here once it's answered;
        "" is you.
        model: (0.10.1) run it on this model of the AI it's pinned to (`brain`), e.g. a chat's model; another AI
        standing in uses its own.
        project: (0.10.0) the slug of the project this request is made in (modules/chat.py): it gets that project's
        instructions, memory and files and its tools (core/projectspace.py); never for a guest."""
        opts = getattr(_TURN, "opts", None)
        if opts is not None and "jid" not in opts:  # (turn_options) the first request queued on this thread only
            brain = opts.get("brain") or brain
            text_only = text_only or bool(opts.get("text_only"))
            if effort == "auto" and opts.get("effort") in ("low", "medium", "high", *DEEP):
                effort = opts["effort"]
            model = model or str(opts.get("model") or "") or None
            lane = lane or str(opts.get("lane") or "") or None
            if then is None and opts.get("then"):  # (0.10.0) a follow-up for it, e.g. /deep's note (modules/chat.py)
                then, then_payload = str(opts["then"]), opts.get("then_payload") or then_payload
        forced, prompt_clean = effort_mod.strip_forced(prompt)
        deep = ""
        if effort in DEEP:  # (0.10.4) Claude Code's own levels above high: counted as high, asked of it as itself
            deep, effort = effort, "high"
        jid = "j" + uuid.uuid4().hex[:8]
        if opts is not None and "jid" not in opts:
            opts["jid"] = jid
            hooks = {k: opts[k] for k in ("on_text", "on_start") if callable(opts.get(k))}
            if hooks:
                self.hooks[jid] = hooks
        lane = lane if lane in LANES else ("bg" if background else "you")
        if why and why != "asked":  # work Kurooto starts by itself: its decision record first (Brain, mind/records.py)
            records.decide(self.app, f"job:{why}"[:80], scored_reason=why, source="rules", risk_class="")
        with self._lock:
            self._db.execute(
                "insert into jobs(id,title,prompt,effort_req,status,reply_to,quiet,created,then_action,then_payload,"
                "background,text_only,why,lane,brain_req,held,held_until,images,scratch,audience,project) "
                "values(?,?,?,?, 'queued',?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    jid,
                    (title or prompt_clean.split("\n")[0])[:80],
                    prompt_clean,
                    forced or effort,
                    None if reply_to is None else str(reply_to),
                    int(quiet),
                    time.time(),
                    then,
                    json.dumps(then_payload or {}),
                    int(background),
                    int(text_only),
                    why,
                    lane,
                    brain,
                    time.time() if offline else None,
                    time.time() + 120 if offline else None,  # core/helper.py:RETRY_S
                    json.dumps([str(p) for p in images]) if images else None,
                    scratch,
                    audience if audience in ("guest", "fresh") else "",
                    "" if audience else str(project or ""),
                ),
            )
            if model and brain and audience != "guest":  # (0.10.1) a model of the AI it's pinned to
                self._db.execute("update jobs set model_req=? where id=?", (str(model)[:120], jid))
            if alone and brain:
                self._db.execute("update jobs set alone=1 where id=?", (jid,))
            if deep and audience != "guest" and not forced:
                self._db.execute("update jobs set deep=? where id=?", (deep, jid))
        self.app.events.emit("job_queued", job=jid, chars=len(prompt_clean), lane=lane)
        if self._wake is not None and self._loop is not None:
            self._loop.call_soon_threadsafe(self._wake.set)
        return jid

    def recover(self) -> int:
        """Jobs cut off by a crash or a restart run again. Only the daemon's worker does this, and only for jobs whose
        process is gone: anything else that opens the queue (`kurooto doctor`, the CLI) leaves running jobs alone."""
        with self._lock:
            rows = self._db.execute("select id, runner from jobs where status='running'").fetchall()
            gone = [jid for jid, runner in rows if not _alive(runner)]
            for jid in gone:
                self._db.execute(
                    "update jobs set status='queued', proc=null, deadline=null where id=? and status='running'", (jid,)
                )
        return len(gone)

    def poke(self) -> None:
        """Look at the queue now (e.g. a pause just ended)."""
        if self._wake is not None and self._loop is not None:
            self._loop.call_soon_threadsafe(self._wake.set)

    def _read(self, sql: str, args: tuple = (), one: bool = True):
        """A read under the queue's lock: the web page, the worker and tests share one connection, and two threads
        stepping the same cached statement at once can lose a row (seen on Windows)."""
        with self._lock:
            cur = self._db.execute(sql, args)
            return cur.fetchone() if one else cur.fetchall()

    @staticmethod
    def _job(r) -> Job:
        return Job(*r[:9], bool(r[9]), *r[10:14], r[14] or "you", r[15], bool(r[16]), r[17], r[18])

    def audience(self, jid: str | None) -> str:
        """(voice id) "guest" for a guest's request (core/guest.py), "fresh" for a fresh chat's (0.12.1), else ""."""
        if not jid:
            return ""
        row = self._read("select audience from jobs where id=?", (str(jid),))
        return (row[0] if row else "") or ""

    def forget_guest(self, jid: str | None) -> bool:
        """(voice id) A guest's request once Voice is done waiting for it: stopped if it's still going (nobody hears
        the answer now), then its words blanked, so they aren't in your request list and nothing (tuning, the gists,
        the search index) learns from them. Only the row stays, titled "Guest". False for any other request."""
        if self.audience(jid) != "guest":
            return False
        j = self.get(str(jid))
        if j is not None and j.status in ("queued", "running"):
            self.cancel(str(jid))
        with self._lock:
            self._db.execute(
                "update jobs set prompt='', result=null, detail=null, then_payload=null "
                "where id=? and audience='guest' and status not in ('queued','running')",
                (str(jid),),
            )
        return True

    def project_of(self, jid: str | None) -> str:
        """(0.10.0) The slug of the project this request was made in (core/projectspace.py), or ""."""
        if not jid:
            return ""
        row = self._read("select project from jobs where id=?", (str(jid),))
        return (row[0] if row else "") or ""

    def scratch_of(self, jid: str) -> str | None:
        """The scratch folder this request works in (core/scratch.py), or None."""
        row = self._read("select scratch from jobs where id=?", (str(jid),))
        return row[0] if row and row[0] else None

    def set_scratch(self, jid: str, sid: str) -> None:
        with self._lock:
            self._db.execute("update jobs set scratch=? where id=?", (sid, jid))

    def get(self, jid: str) -> Job | None:
        row = self._read(f"select {self._cols} from jobs where id=?", (jid,))
        return self._job(row) if row else None

    def settled(self, jid: str) -> bool:
        """Nothing more will come of this job: there's no such job (a database replaced or cleared), or it ended and
        its follow-up (then_action) isn't running in this process, nor about to (it ended here in the last
        FOLLOW_GRACE_S). A job a restart cut off while it ran is still "running" until the worker queues it again
        (recover), so it isn't settled. What waits on a follow-up that never came (the concept graph's ledger after a
        restart, modules/integrate.py) may give up on it."""
        row = self._read("select status, runner, finished from jobs where id=?", (jid,))
        if not row:
            return True
        status, runner, finished = row
        if status in ACTIVE or jid in self._following:
            return False
        here = runner in (RUNNER, None)  # None: ended while it waited (a cancel), in whichever process did it
        return not (here and finished and time.time() - float(finished) < FOLLOW_GRACE_S)

    def recent(self, n: int = 10) -> list[Job]:
        rows = self._read(f"select {self._cols} from jobs order by created desc limit ?", (n,), one=False)
        return [self._job(r) for r in rows]

    def finished_since(self, t: float, limit: int = 500) -> list[tuple]:
        """Requests that ended well after time t, oldest first, for the search index (modules/learning.py):
        (id, title, prompt, result, finished, lane, then_action)."""
        return self._read(
            "select id, title, prompt, result, finished, coalesce(lane, 'you'), coalesce(then_action, '') from jobs "
            "where status='ok' and finished > ? and prompt != '' order by finished limit ?",  # not forgotten ones
            (t, limit),
            one=False,
        )

    def ending(self, lo: float, hi: float) -> list[tuple]:
        """(gists) Your own requests forget() would blank in [lo, hi), before it does, oldest first: (title, status,
        verdict, receipt, when). core/gists.py."""
        return self._read(
            "select title, status, coalesce(verdict, ''), coalesce(receipt, ''), coalesce(finished, created) from jobs "
            "where status not in ('queued','running') and prompt != '' and coalesce(lane, 'you') = 'you' "
            "and coalesce(finished, created) >= ? and coalesce(finished, created) < ? order by 5",
            (lo, hi),
            one=False,
        )

    def forget(self, lo: float, hi: float) -> int:
        """(retention) Blank what was asked and answered in finished requests that ended in [lo, hi): the row stays,
        without its words, for /usage and the Space keeper. How many were forgotten (core/retention.py)."""
        with self._lock:
            n = self._db.execute(
                "update jobs set title='(forgotten)', prompt='', result=null, detail=null, then_payload=null, "
                "corrected=case when coalesce(corrected,'')='' then corrected else '-' end "
                "where status not in ('queued','running') and prompt != '' and coalesce(finished, created) >= ? "
                "and coalesce(finished, created) < ?",
                (lo, hi),
            ).rowcount
            if n:  # the old words don't linger in the write-ahead log
                self._db.execute("pragma wal_checkpoint(truncate)")
        return n

    def active(self) -> list[Job]:
        """What's running, then what's waiting, oldest first."""
        rows = self._read(
            f"select {self._cols} from jobs where status in ('running','queued') order by status='queued', created",
            one=False,
        )
        return [self._job(r) for r in rows]

    _cols = (
        "id,title,prompt,effort_req,effort,status,verdict,brain,reply_to,quiet,created,seconds,result,started,lane,"
        "not_before,background,model,receipt"
    )

    # queued, allowed on this power, not waiting for a free limit's reset (core/quota.py) nor for the internet
    _READY = (
        "status='queued' and (background=0 or ?) and coalesce(not_before, 0) <= ? and coalesce(held_until, 0) <= ? "
        "and coalesce(yield_until, 0) <= ?"
    )

    def _ready_args(self) -> tuple:
        q = self.app.quota  # with the reserve turned off (quota.on = false), work that waited goes at once
        t = time.time()
        return int(self.app.power.current == "normal"), q.clock() if q.on() else 1e18, t, t

    def _gated(self, row) -> float | None:
        """(0.8.14) Automatic work a gate holds back: until when (at least a minute). Your own requests, and any with
        someone waiting for the answer, never are; a gate that fails lets it run."""
        jid, lane, why, title, brain, reply_to = row
        if not self.gates or (lane or "you") == "you" or reply_to is not None:
            return None
        info = {"id": jid, "lane": lane, "why": why or "", "title": title or "", "brain": brain or ""}
        for gate in list(self.gates):
            try:
                until = gate(info)
            except Exception as e:
                self.app.events.emit("jobs_failed", error=f"gate: {type(e).__name__}: {e}"[:300])
                continue
            if until:
                return max(float(until), time.time() + 60)
        return None

    def boosted(self, info: dict) -> bool:
        """(0.9.0) Does a boost (self.boosts) put this job first? info: id, lane, why, title. A boost that fails
        doesn't."""
        for name, fn in list(self.boosts.items()):
            try:
                if fn(info):
                    return True
            except Exception as e:
                self.app.events.emit("jobs_failed", error=f"boost {name}: {type(e).__name__}: {e}"[:300])
        return False

    def _claim(self, lane: str | None = None) -> str | None:
        """Mark the oldest ready job (of one lane, or of any) as running; its id, or None."""
        with self._lock:
            which = " and coalesce(lane, 'you')=?" if lane else ""
            rows = self._db.execute(
                # one you moved up first (0.10.1), then a request with someone waiting for the answer (a reply target)
                # before automatic work (0.7.3)
                f"select id, lane, why, title, brain_req, reply_to, coalesce(bump, 0) from jobs "
                f"where {self._READY}{which} order by 7 desc, (reply_to is null), created limit 20",
                (*self._ready_args(), *((lane,) if lane else ())),
            ).fetchall()
            if self.boosts and rows:  # (0.9.0) boosted ones first, each kind still oldest first (a stable sort)
                rows.sort(
                    key=lambda r: (
                        -r[6],
                        r[5] is None,
                        not self.boosted({"id": r[0], "lane": r[1] or "you", "why": r[2] or "", "title": r[3] or ""}),
                    )
                )
            rows = [r[:6] for r in rows]
            full = self._brains_full()  # (0.10.1, jobs.per_brain) AIs already running as many as they may
            talking = self._talking() if self.parallel("you") > 1 else set()
            row = None
            for r in rows:
                if talking and (r[1] or "you") == "you" and self._chat(r[0], r[5]) in talking:
                    continue  # (0.15.0) one chat stays in order: its next message waits for this one's answer
                if full and (r[4] or self.app.settings.get("brain.main") or "") in full:
                    continue
                until = self._gated(r)
                if until is None:
                    row = r
                    break
                self._db.execute("update jobs set yield_until=? where id=?", (until, r[0]))
                self.app.events.emit("job_yielded", job=r[0], lane=r[1])
            if not row:
                return None
            t = time.time()
            self._db.execute(
                "update jobs set status='running', started=?, runner=?, activity=?, proc=null, deadline=null "
                "where id=?",
                (t, RUNNER, t, row[0]),
            )
            self._stops[row[0]] = threading.Event()
            return row[0]

    def _subagents(self, jid: str) -> bool:
        """(0.10.4, brain.claude.subagents) May Claude Code use its own subagents in this request? Not in a loop's
        rounds (core/loops.py) unless jobs.loop_subagents: a loop of subagents is a lot of the plan's limit."""
        s = self.app.settings
        if not s.get("brain.claude.subagents"):
            return False
        from kurooto.core import loops

        return bool(s.get("jobs.loop_subagents")) or not loops.in_round(self.app, jid)

    def _step_up(self, job: Job, level: str, brain) -> str:
        """(0.9.0) A boosted job whose effort was picked automatically goes one step up (low -> medium -> high),
        unless the free limit that step uses is kept for you or used up (core/quota.py). A forced or asked-for effort
        never gets here."""
        if not self.boosts or level == "high":
            return level
        row = self._read("select why from jobs where id=?", (job.id,))
        info = {"id": job.id, "lane": job.lane or "you", "why": (row[0] if row else "") or "", "title": job.title or ""}
        if not self.boosted(info):
            return level
        up = {"low": "medium", "medium": "high"}.get(level, level)
        q = self.app.quota
        try:
            if brain is not None and q.wait_until(q.pool(brain, up)) is not None:
                return level
        except Exception:
            return level
        self.app.events.emit("job_effort_up", job=job.id, effort=up)
        return up

    def run_next(self, lane: str | None = None) -> str | None:
        """Run the oldest queued job (of a lane, or of any) to completion here. Its id, or None if none is ready."""
        jid = self._claim(lane)
        if jid:
            self._run_safe(jid)
        return jid

    def _running(self, lane: str) -> list[tuple[str, threading.Thread]]:
        """The jobs of this lane running now. One ended by a cancel or the watchdog doesn't count, even while its
        thread is still finishing (stuck in a request): the lane goes on without it."""
        live = []
        for jid, t in self._lanes.get(lane, []):
            if not t.is_alive():
                continue
            row = self._read("select status from jobs where id=?", (jid,))
            if row and row[0] == "running":
                live.append((jid, t))
        self._lanes[lane] = live
        return live

    def parallel(self, lane: str) -> int:
        """(0.10.1, jobs.parallel) How many jobs this lane may run at once (1 to PARALLEL_MAX)."""
        if lane == "thread":
            from kurooto import crew

            return crew.number(self.app, "at_once", 1, 6, 3)
        try:
            n = int((self.app.settings.get("jobs.parallel") or {}).get(lane, LANE_DEFAULT.get(lane, 1)))
        except (TypeError, ValueError, AttributeError):
            n = 1
        return max(1, min(PARALLEL_MAX, n))

    def _busy(self, lane: str) -> bool:
        """Is this lane running as many jobs as it may (jobs.parallel)?"""
        return len(self._running(lane)) >= self.parallel(lane)

    def _chat(self, jid: str, reply_to: str | None) -> str:
        """(0.15.0) The chat a request of yours was made in (its session), "main", or "" for one from no chat."""
        chat, calls = self.app.modules.get("chat"), self.app.modules.get("calls")
        try:
            sid = chat._job_session(jid) if chat is not None else ""  # noqa: SLF001
            if not sid and str(reply_to or "").startswith("app:") and calls is not None:
                sid = calls.chat._session_of(str(reply_to)[4:])  # noqa: SLF001
        except Exception:
            sid = ""
        return sid or ("main" if reply_to is not None else "")

    def _talking(self) -> set[str]:
        """The chats a request of yours is being answered in right now."""
        rows = self._db.execute(
            "select id, reply_to from jobs where status='running' and coalesce(lane, 'you')='you'"
        ).fetchall()
        return {c for c in (self._chat(*r) for r in rows) if c}

    def _brains_full(self) -> set[str]:
        """(0.10.1, jobs.per_brain) The AIs running as many requests as their limit allows."""
        limits = self.app.settings.get("jobs.per_brain") or {}
        if not isinstance(limits, dict) or not limits:
            return set()
        rows = self._db.execute(
            "select coalesce(brain, brain_req, ''), count(*) from jobs where status='running' group by 1"
        ).fetchall()
        out = set()
        for b, n in rows:
            try:
                if b in limits and n >= max(1, int(limits[b])):
                    out.add(b)
            except (TypeError, ValueError):
                continue
        return out

    def _start(self, lane: str, jid: str) -> None:
        t = threading.Thread(target=self._run_safe, args=(jid,), name=f"job-{lane}", daemon=True)
        self._lanes.setdefault(lane, []).append((jid, t))
        t.start()

    def _forget_fresh(self, after: float = FRESH_KEEP_S) -> None:
        """(0.12.1) Blank what fresh chats' requests said, this many seconds after they ended."""
        with self._lock:
            self._db.execute(
                "update jobs set prompt='', result=null, detail=null, then_payload=null where audience='fresh' "
                "and status not in ('queued','running') and (result is not null or detail is not null) "
                "and coalesce(finished, created) <= ?",
                (time.time() - after,),
            )
        self._fresh_at = time.time()

    def _tick(self) -> None:
        """One look at the queue: the watchdog, then jobs for each lane while it has room (jobs.parallel)."""
        self.watchdog()
        if time.time() - self._fresh_at > 60:
            self._forget_fresh()
        if self.app.power.current == "paused":
            return
        for lane in LANES:
            while not self._busy(lane):
                jid = self._claim(lane)
                if not jid:
                    break
                self._start(lane, jid)

    def first(self, jid: str) -> tuple[bool, str]:
        """(0.10.1) "run next" on the AI jobs page: a waiting request goes before the rest of the queue (when it may
        run: power, limits and the internet still hold it as before)."""
        with self._lock:
            row = self._db.execute("select status from jobs where id=?", (jid,)).fetchone()
            if not row or row[0] != "queued":
                return False, "That request isn't waiting."
            top = self._db.execute("select coalesce(max(bump), 0) from jobs where status='queued'").fetchone()[0]
            self._db.execute("update jobs set bump=? where id=?", (int(top or 0) + 1, jid))
        if self._loop is not None and self._wake is not None:
            self._loop.call_soon_threadsafe(self._wake.set)
        return True, "It runs next."

    async def worker(self, stop: asyncio.Event) -> None:
        self._loop = asyncio.get_running_loop()
        self._wake = asyncio.Event()
        self.recover()
        while not stop.is_set():
            self._wake.clear()
            try:
                await asyncio.to_thread(self._tick)
            except Exception as e:  # the queue never stops over one mistake
                self.app.events.emit("jobs_failed", error=f"{type(e).__name__}: {e}"[:300])
            try:
                await asyncio.wait_for(self._wake.wait(), timeout=5)
            except TimeoutError:
                pass

    # ------------------------------------------------------------------------------------- running
    def _classifier(self, main, jid: str | None = None):
        """Who answers "how hard is this": brain.classify's choice; the offline helper (core/helper.py) where the
        rules would otherwise decide alone (rules, its limit kept for you or reached, the internet down); else the
        rules (None). The run receipt names the model that decided (self.decided)."""
        helper = getattr(self.app, "helper", None)
        quick = self._helper_classifier(helper, jid)
        how = self.app.settings.get("brain.classify") or "rules"
        if how == "rules" or main is None or (helper is not None and helper.holds()):
            return quick
        brain = main if how == "main" else providers.build(self.app, how)
        quota = self.app.quota
        if brain is not None and quota.wait_until(quota.pool(brain, "low")) is not None:  # its limit is kept for you
            brain = providers.local(self.app) if quota.setting("local") != "off" else None  # else the helper or rules
        if brain is not None and providers.fallback.cooling(self.app, brain.id):  # at its limit: the helper or rules
            return quick
        if brain is None or not brain.available()[0]:
            return quick

        def ask(q: str) -> str:
            r = brain.complete(q, effort="low", timeout=30)
            if jid and r.ok and r.text:
                self.decided[jid] = {"brain": brain.id, "model": r.model, "who": who(brain, r.model, "low")}
            return r.text

        return ask

    def _helper_classifier(self, helper, jid: str | None):
        """The offline helper's "how hard is this" (None when it isn't ready), noting it as the one that decided."""
        ask = helper.classifier() if helper is not None else None
        if ask is None or not jid:
            return ask

        def decide(q: str) -> str:
            word = ask(q)
            if word:
                tag = str(helper.model().get("tag") or "")
                self.decided[jid] = {"brain": "helper", "model": tag, "who": who(None, tag, "low")}
            return word

        return decide

    @contextmanager
    def turn_options(self, **opts):
        """(0.8.16, Voice) Within this, the first request queued on this thread (app.handle -> Chat.ask -> submit)
        gets: brain (run on that AI), lane, text_only, effort (instead of "auto"; a typed prefix still wins), then and
        then_payload (0.10.0: a follow-up when it's done, as submit's), and the hooks
        on_text(key, text so far) (its answer as it's written, from a brain that can stream: providers/base.py) and
        on_start(brain id). Yields the dict, whose "jid" is set once it's queued. Nothing else changes."""
        old = getattr(_TURN, "opts", None)
        _TURN.opts = opts
        try:
            yield opts
        finally:
            _TURN.opts = old

    def _conversation(self, jid: str) -> str:
        """(0.8.17) The conversation a request is a turn of (modules/chat.py), or "" for one on its own."""
        chat = self.app.modules.get("chat")
        try:
            return str(chat.conversation(jid)) if chat is not None and hasattr(chat, "conversation") else ""
        except Exception:
            return ""

    def nudge(self, jid: str, text: str) -> tuple[bool, str]:
        """(0.10.0, jobs.nudge) An instruction for a request that's running here ("also update the tests"): kept until
        its next tool use, whose result carries it (core/tools.py run_tool), so it reaches any AI that works through
        Kurooto's tools. A request that uses no more tools never sees it, and the answer says nothing of it."""
        if self.app.settings.get("jobs.nudge") is False:
            return False, "Adding to a running request is off (Settings: jobs.nudge)."
        text = str(text or "").strip()[:NUDGE_MAX]
        if not text:
            return False, "What should it add?"
        job = self.get(jid)
        if job is None or job.status != "running" or jid not in self._stops:
            return False, "That request isn't running here now."
        with self._lock:
            self.nudges.setdefault(jid, []).append(text)
        self.app.events.emit("job_nudged", chars=len(text))
        return True, "Noted: it gets this with its next step (if it takes no more steps, it won't see it)."

    def take_nudges(self, jid: str) -> list[str]:
        """Your notes for a running request, handed over once (core/tools.py run_tool)."""
        with self._lock:
            return self.nudges.pop(jid, [])

    def live_steps(self, jid: str, n: int = 6) -> list[dict]:
        """(0.10.0, jobs.live_steps) A running request's last n tool uses ({name, args}), for the AI jobs page."""
        if self.app.settings.get("jobs.live_steps") is False:
            return []
        with self._lock:
            return list(self.steps.get(jid, ()))[-n:]

    def _sent(self, jid: str, rec: dict) -> None:
        self.sent.pop(jid, None)
        self.sent[jid] = rec
        while len(self.sent) > SENT_KEEP:
            self.sent.pop(next(iter(self.sent)))

    def inspect(self, jid: str) -> dict | None:
        """(0.10.0, jobs.inspect) What one request was sent and what came of it: its prompt, the exact context (and its
        parts: project, remembered items, Kurooto's own docs, scratch folder), its tools, the AIs in the order they'd
        be tried, and from the jobs table the AI and model that answered, effort, time and receipt, with each try.
        Sizes in characters and about how many tokens (characters / 4: an estimate, not the AI's count). None when the
        request is unknown; `kept` False when it ran before the last restart or more than SENT_KEEP requests ago."""
        job = self.get(jid)
        if job is None:
            return None
        rec = self.sent.get(jid) or {}
        tries = [
            {"brain": b, "verdict": v, "seconds": round(sec or 0, 1), "tool_calls": n or 0}
            for b, v, sec, n in self._read(
                "select brain, verdict, seconds, tool_calls from attempts where job=? order by at", (jid,), one=False
            )
        ]
        size = len(rec.get("prompt") or job.prompt or "") + len(rec.get("context") or "")
        return {
            "id": jid, "title": job.title, "status": job.status, "verdict": job.verdict,
            "brain": job.brain, "model": job.model, "effort": job.effort, "seconds": job.seconds,
            "receipt": job.receipt, "created": job.created, "tries": tries, "kept": bool(rec),
            "prompt": rec.get("prompt") or job.prompt or "", "context": rec.get("context", ""),
            "parts": rec.get("parts", {}), "tools": rec.get("tools", []), "images": rec.get("images", 0),
            "order": rec.get("order", []), "recalled": rec.get("recalled", 0), "inherit": rec.get("inherit", True),
            "guest": rec.get("guest", False), "chars": size, "tokens_about": size // 4,
            "items": rec.get("items", []),
        }  # fmt: skip

    def forget_item(self, jid: str, rid) -> tuple[bool, str]:
        """(0.10.0, jobs.inspect) "forget" on a remembered item a request was sent: that ledger row is forgotten
        (core/ledger.py forget, the same as /memory forget), so no later request gets it. Only an item that request
        was sent."""
        rec = self.sent.get(jid) or {}
        if not any(str(i.get("id")) == str(rid) for i in rec.get("items", [])):
            return False, "That wasn't one of the items this request was sent."
        from kurooto.core import ledger

        try:
            row = ledger.of(self.app).get(int(rid))
        except (ValueError, ledger.Locked):
            row = None
        if row is None:
            return False, "It's gone already."
        said = ledger.forget(self.app, row)
        rec["items"] = [i for i in rec["items"] if str(i.get("id")) != str(rid)]
        return True, said

    def for_reply(self, reply_to: str, at: float) -> str:
        """(0.10.0) The request that answered the message `reply_to` (as the job keeps it, e.g. "app:<id>"), made at or
        before `at`: the latest such. "" when none."""
        row = self._read(
            "select id from jobs where reply_to=? and created<=? order by created desc limit 1", (reply_to, at + 1)
        )
        return str(row[0]) if row else ""

    def _hook(self, jid: str, name: str, *args) -> None:
        fn = (self.hooks.get(jid) or {}).get(name)
        if fn is not None:
            try:
                fn(*args)
            except Exception:  # a listener's mistake never costs the request
                pass

    def _streamer(self, jid: str, attempt: str):
        """task.on_text for one try at one AI: the key carries the try, so a stand-in's answer is a new message."""
        if "on_text" not in (self.hooks.get(jid) or {}):
            return None
        return lambda key, text: self._hook(jid, "on_text", (attempt, key), text)

    def _run_safe(self, jid: str) -> None:
        """Run a job; a mistake anywhere ends it as failed (and tells you) instead of leaving it "running"."""
        try:
            self._run(jid)
        except Exception as e:
            self.app.events.emit("job_crashed", job=jid, error=f"{type(e).__name__}: {e}"[:300])
            self._end(jid, Verdict.ERROR, f"{type(e).__name__}: {e}")
        finally:
            self._stops.pop(jid, None)
            self.steps.pop(jid, None)
            self.nudges.pop(jid, None)
            from kurooto.core import permit

            permit.forget(jid)  # (0.10.1) "Allow for this run" ends with the run
            self.recalled.pop(jid, None)
            self.decided.pop(jid, None)
            self.hooks.pop(jid, None)
            self.poke()

    def _project(self, job: Job) -> dict | None:
        """(0.10.0) What a request made in a project is told and may read (core/projectspace.py:for_job), or None: not
        in a project, projects.chat.on off, or something went wrong (never at the cost of the request)."""
        slug = self.project_of(job.id)
        if not slug:
            return None
        try:
            from kurooto.core import projectspace

            return projectspace.for_job(self.app, job, slug)
        except Exception as e:
            self.app.events.emit("project_context_failed", job=job.id, error=f"{type(e).__name__}: {e}"[:200])
            return None

    def _run(self, jid: str) -> None:
        job = self.get(jid)
        stop = self._stops.get(jid) or threading.Event()
        s = self.app.settings
        main = providers.build(self.app, s.get("brain.main") or "")
        chosen = providers.fallback.chosen(self.app)  # brain.fallback: one AI, or a list of them (yours, in order)
        fallbacks = [b for k in chosen if (b := providers.build(self.app, k)) is not None]
        fallback = fallbacks[0] if fallbacks else None
        want, model_req, deep = self._read("select brain_req, model_req, deep from jobs where id=?", (jid,)) or (
            None,
            None,
            "",
        )
        if want:  # pinned to an AI (a role in the concept graph): another AI program stands in if it can't
            pinned = providers.build(self.app, want)
            if pinned is not None:
                other = next(
                    (
                        b
                        for k in providers.agent_programs(self.app)
                        if k != want and (b := providers.build(self.app, k)) is not None and b.available()[0]
                    ),
                    None,
                )
                main, fallback = pinned, other or fallback
                fallbacks = [other] if other is not None else fallbacks
        alone = bool(want and (self._read("select alone from jobs where id=?", (jid,)) or (0,))[0])
        if alone:  # (0.16.10) the AI it was given or none: gone meanwhile, nothing answers
            main, fallbacks, fallback = providers.build(self.app, want), [], None
        fresh = self.audience(jid) == "fresh"  # (0.12.1) you, with none of your notes or memory (modules/chat.py)
        guest = self.audience(jid) == "guest"  # (voice id) someone else's voice: a sealed run (core/guest.py)
        if guest:  # only the AI it was given (the local model with guest_brain: local), never a stand-in
            if want:  # gone meanwhile: nothing answers (never your main AI instead)
                main = providers.build(self.app, want)
            fallbacks, fallback = [], None
        origin = None  # what picked the effort (providers/effort.py); none when it was asked for
        if job.effort_req in ("low", "medium", "high"):
            level = job.effort_req
        else:
            level, origin = effort_mod.pick_with_origin(job.prompt, self._classifier(main, jid))
            if job.lane == "you":  # tuned while dreaming, for your own requests only (core/tuning.py)
                level = effort_mod.tuned(level, origin, s.get("brain.effort_map"))
            level = self._step_up(job, level, main)
        self._mark(jid, effort_from=origin or "")
        minutes = (s.get("brain.timeout_min") or {}).get(level, 15)
        tools = tools_for(self.app, jid)  # in a scratch folder: writing only there (core/scratch.py)
        text_only, pics = self._read("select text_only, images from jobs where id=?", (jid,))
        web = fresh or text_only == TEXT_WEB
        text_only = bool(text_only)
        from kurooto.core import assembler, scratch, selfdoc  # what's remembered that your message refers to

        proj = None
        used_rows: list[dict] = []  # (0.10.0, jobs.inspect) the remembered items that went in, for "forget"
        if guest:  # (voice id) none of your memory, notes, profile, tools or scratch; an empty folder
            sc, tools, text_only, pics = None, [], True, None
            memory, self.recalled[jid] = "", 0
            extra = doc = scx = ""
        elif fresh:  # (0.12.1) the same, but it may search the web
            sc, text_only, pics = None, True, None
            memory, self.recalled[jid] = "", 0
            extra = doc = scx = ""
        else:
            sc = scratch.for_job(self.app, jid)
            sc = sc if sc is not None and not sc.lazy else None  # a change request: it writes in its scratch folder
            proj = self._project(job)  # (0.10.0) made in a project: its instructions, memory and files
            if proj is not None and not proj["inherit"]:  # its own context only: no recall of the rest
                memory, self.recalled[jid] = "", 0
            else:
                memory, self.recalled[jid] = assembler.for_request(self.app, job, used_rows)
            doc = selfdoc.for_request(self.app, job.prompt)
            scx = scratch.context(self.app, sc) if sc else ""
            from kurooto.crew import threads as crew_threads  # (0.13.0) a main chat's or a thread's part in it

            role = "" if sc else crew_threads.for_request(self.app, job)
            block = proj["block"] if proj is not None else ""
            extra = "\n\n".join(x for x in (block, role, memory, doc, scx) if x)
        if text_only:  # just text: no tools (and agent programs no MCP), but the web search when that's allowed
            tools = [t for t in tools if t.name == "web_search"] if web else []
        task = Task(
            prompt=job.prompt,
            effort=level,
            deep=deep or "",
            subagents=not guest and not text_only and self._subagents(jid),
            on_step=lambda name, args=None: self.note_step(jid, name, args),
            title=job.title,
            cwd=guest_folder(self.app)
            if guest
            else fresh_folder(self.app, jid)
            if fresh
            else sc.work
            if sc is not None
            else self.app.workspace,
            scratch=sc.work if sc is not None else None,
            reads=[sc.src] if sc is not None else (proj["reads"] if proj is not None else []),
            timeout_s=minutes * 60,
            context=guest_context(self.app)
            if guest
            else fresh_context(web=True)
            if fresh
            else headless_context(
                self.app, extra, lane=job.lane or "you", bare=proj is not None and not proj["inherit"]
            ),
            tools=tools,
            run_tool=(lambda name, args: "Not allowed.")
            if guest
            else (lambda name, args: run_tool(self.app, name, args, tools, job=jid)),
            mcp=None if text_only else mcp_command(),
            # its tool uses come back as steps; a guest's run is marked too, so an agent program with Kurooto's MCP
            # server set up in its own settings (agy) gets no tools listed and every call refused (core/tools.py)
            mcp_env={ENV_JOB: jid} if guest or fresh else {**run_env(self.app.paths), ENV_JOB: jid},
            text_only=text_only,
            web=web,
            images=[Path(p) for p in json.loads(pics or "[]")],
            on_process=lambda pid: self._started(jid, pid, job),
            stop=stop,
            session="" if guest or fresh or sc is not None else self._conversation(jid),
            compact_chars=_int(s.get("jobs.compact_tools"), 120000),
            rounds=caps.of(self.app, "providers.openai_compat:MAX_ROUNDS"),
        )
        if s.get("jobs.inspect") is not False and not fresh:
            parts = {"project": proj["block"] if proj is not None else "", "memory": memory, "selfdoc": doc,
                     "scratch": scx}  # fmt: skip
            self._sent(jid, {
                "at": time.time(), "effort": level, "prompt": job.prompt, "context": task.context,
                "parts": {k: v for k, v in parts.items() if v}, "recalled": self.recalled.get(jid, 0),
                "tools": sorted(str(getattr(t, "name", "")) for t in task.tools), "images": len(task.images),
                "guest": guest, "inherit": proj is None or bool(proj["inherit"]),
                "items": [{"id": r.get("id"), "kind": r.get("kind"), "text": str(r.get("text") or "")[:300]}
                          for r in used_rows if r.get("id") is not None],
            })  # fmt: skip
        chain = []
        if guest:  # (voice id) the one AI it was given; no stand-ins, no last resort
            chain = [main] if main is not None else []
            fallbacks = []
        for b in (main, *fallbacks) if not guest else ():  # the AIs you picked take over on any failure, as before
            if b is not None and b.id not in {c.id for c in chain}:
                chain.append(b)
        if not want and fallback is not None and level in (s.get("brain.fallback_first") or []):
            chain = [fallback, *[b for b in chain if b is not fallback]]  # tuned while dreaming (core/tuning.py)
        last = None if guest or alone else self._last_resort(main)
        if last is not None and last.id not in {b.id for b in chain}:
            chain.append(last)
        # none picked: at a limit (brain.fallback_on) the automatic order takes over (providers/fallback.py)
        auto = [] if chosen or guest or alone else providers.fallback.candidates(self.app, {b.id for b in chain})
        chain += auto
        auto_ids = {b.id for b in auto}
        on = providers.fallback.triggers(self.app)
        kept, skipped = providers.fallback.skip_cooling(self.app, chain)  # still at a limit: straight to the next
        if any(b.id not in auto_ids or "rate_limited" in on for b in kept):  # ...when one that will run is left
            chain = kept
        else:
            skipped = []
        chain, wait = self.app.quota.arrange(chain, level, job.background)  # free limits kept for you (core/quota.py)
        if wait is not None and not chain:
            self._defer(jid, wait)
            return
        helper = getattr(self.app, "helper", None)
        if helper is not None and chain and helper.holds():  # no internet: only an AI on this computer can run it
            here = [b for b in chain if helper.here(b)]
            waited = (self._read("select held from jobs where id=?", (jid,)) or [None])[0]
            if here:
                chain = here
            elif not waited or helper.sure():  # one that waited already tries, unless it's down for certain
                self._hold(jid, job)
                return
        if chain:
            self.plan_line(job, chain[0], level, self.recalled.get(jid, 0))
            if jid in self.sent:
                self.sent[jid]["order"] = [b.id for b in chain]
        tried = time.time()
        before = scratch.fingerprint(self.app, sc) if sc is not None else None  # what changed outside it, after
        used, result, first = None, Result(Verdict.ERROR, detail="no AI model is set up"), None
        retried: set[str] = set()  # the brains that had a refused run tried again
        limits: list[dict] = []  # every limit hit on the way, also one a stand-in then answered for
        moved = bool(skipped) and "rate_limited" in on  # a limit already moves this request on
        for i, brain in enumerate(chain):
            if stop.is_set():  # cancelled, or ended by the watchdog: it was told already
                return
            if brain.id in auto_ids and not moved:  # the automatic order: only at a limit (or what fallback_on says)
                continue
            ok, why = brain.available()
            if not ok:
                result, used = Result(Verdict.ERROR, detail=why), brain
                first = first or (brain, result)
                continue
            used = brain
            if brain.kind == "cli":
                brain.prepare(self.app)
            # which AI is at work, and until when (the watchdog's limit: its time plus the brain's grace and ours)
            limit = task.timeout_s + getattr(brain, "grace_s", 0) + GRACE_S
            self._mark(jid, brain=brain.id, deadline=time.time() + limit)
            self._hook(jid, "on_start", brain.id)
            task.on_text = self._streamer(jid, f"{i}:{brain.id}")
            task.model = model_req if model_req and brain.id == want else ""  # (0.10.1) the chat's model, its AI only
            try:
                result = brain.run(task)
                if result.verdict == Verdict.DENIED and brain.id not in retried and not stop.is_set():
                    # it tried a command unattended runs refuse, which ends the whole run: once more, told what's
                    # done already and not to run commands (0.7.3; the evening journal had written its note first)
                    retried.add(brain.id)
                    self._attempt(jid, brain.id, result)
                    self.app.events.emit("job_retried", job=jid, brain=brain.id, why="denied")
                    done = list(dict.fromkeys(s["name"] for s in self.steps.get(jid, ())))
                    note = (
                        "\n\nYour first try was stopped because it ran a command that unattended runs refuse. Don't "
                        "run commands or scripts. "
                        + (
                            f"Kurooto's tools you already used (don't repeat what they did): {', '.join(done)}. "
                            if done
                            else ""
                        )
                        + "Finish now with Kurooto's tools and what you know, then answer."
                    )
                    result = brain.run(
                        replace(task, prompt=task.prompt + note, on_text=self._streamer(jid, f"{i}:{brain.id}:again"))
                    )
            finally:
                self._mark(jid, proc=None, deadline=None)
            if stop.is_set():
                return
            steps = len(self.steps.get(jid, ()))  # agent programs' tool uses arrive through `kurooto mcp`
            if steps and isinstance(result.usage, dict) and not result.usage.get("tool_calls"):
                result.usage = {**result.usage, "tool_calls": steps}
            self._attempt(jid, brain.id, result)
            if result.verdict == Verdict.RATE_LIMITED:
                limits.append(
                    {"brain": brain.id, "retry_after_s": result.retry_after_s, "detail": result.detail[-500:]}
                )
                providers.fallback.cool(self.app, brain.id, result)  # skipped until its reset (or a back-off)
            elif result.ok and providers.fallback.cooling(self.app, brain.id):
                providers.fallback.clear(self.app, brain.id)  # it answered before the reset we thought
            if brain.kind == "cli" and result.ok:
                brain.mark_worked(self.app)
            if (
                result.verdict in (Verdict.ERROR, Verdict.TIMEOUT)
                and helper is not None
                and not helper.here(brain)
                and helper.lost(tried)
            ):
                break  # the connection went: the request waits for it (below); that's no fallback case
            hand_on = result.verdict.value in on
            moved = moved or hand_on
            if result.verdict not in RETRY and not hand_on:
                break
            first = first or (brain, result)
            nxt = next((b for b in chain[i + 1 :] if b.id not in auto_ids or moved), None)
            self._problem(brain, result, nxt, level)
        if limits:  # the follow-up sees them (the concept graph's reading budget: core/readbudget.py)
            result.usage = {**result.usage, "limits": limits}
        if sc is not None and before is not None:
            try:
                scratch.audit(self.app, sc, before)
            except Exception as e:  # never at the cost of the answer
                self.app.events.emit("scratch_audit_failed", job=jid, error=f"{type(e).__name__}: {e}"[:200])
        if wait is not None and not result.ok:  # moved to the model here, which couldn't: it waits for the reset
            self._defer(jid, wait)
            return
        if (
            not result.ok
            and result.verdict in (Verdict.ERROR, Verdict.TIMEOUT)
            and helper is not None
            and not (used is not None and helper.here(used))
            and helper.lost(tried)
        ):  # the connection went while it tried: it waits for it to come back (not another AI's turn)
            self._hold(jid, job)
            return
        fell = ""  # who couldn't and who answered instead, for the run receipt
        before = first[0] if first else skipped[0][0] if skipped else None
        if used is not None and result.ok and before is not None and before is not used:
            fell = handed(first, None if first else skipped[0], used)
        if last is not None and used is last and result.ok and first:
            note = f"(Answered with {SHORT.get(last.id, last.label)}: {_why(*first)}.)"
            result.usage = {**result.usage, "note": note}
        waited = (self._read("select held from jobs where id=?", (jid,)) or [None])[0]
        if waited and result.ok:
            line = f"(It waited for the internet connection from {_clock(waited)}.)"
            note = (result.usage or {}).get("note")
            result.usage = {**result.usage, "note": f"{note}\n{line}" if note else line}
        if (
            result.verdict == Verdict.DENIED
            and getattr(used, "denied_help", "")
            and not self.app.secrets.get(GEMINI_KEY)
        ):
            result.detail = used.denied_help
        ok = result.ok
        took = time.time() - (job.started or time.time())
        shown = level  # (0.10.4) what the receipt and the jobs list say: xhigh or max when Claude Code ran at it
        if (
            deep
            and used is not None
            and used.id.split(":")[0] == "claude"
            and result.model
            and "haiku" not in result.model
            and "stepped_down_from" not in (result.usage or {})
            and s.get("brain.claude.efforts_extra") is not False
        ):
            shown = deep
        receipt = self._receipt(jid, used, shown, took, result.model, fell) if used else None
        with self._lock:
            done = self._db.execute(
                "update jobs set status=?, verdict=?, brain=?, effort=?, finished=?, seconds=?, result=?, detail=?, "
                "receipt=?, model=?, proc=null, deadline=null where id=? and status='running'",
                (
                    "ok" if ok else "failed",
                    result.verdict.value,
                    used.id if used else None,
                    shown,
                    time.time(),
                    round(result.seconds, 1),
                    result.text,
                    result.detail[:2000],
                    receipt,
                    result.model or None,
                    jid,
                ),
            ).rowcount
        if not done:  # cancelled or ended by the watchdog while it ran: that was told already
            return
        self.app.events.emit(
            "job_done",
            job=jid,
            ok=ok,
            verdict=result.verdict.value,
            effort=level,
            brain=used.id if used else None,
            model=result.model or None,
            seconds=round(result.seconds),
            **({"fallback": True} if fell else {}),
        )
        done_job = self.get(jid)
        from kurooto.core import hooks  # (0.10.3, hooks.on) your job_end hooks, on a thread of their own

        if hooks.on(self.app) and hooks.hooks(self.app, "job_end"):
            threading.Thread(
                target=hooks.job_end, args=(self.app, done_job, ok, used.id if used else None, result.model,
                                            round(result.seconds, 1)), daemon=True,
            ).start()  # fmt: skip
        self._after(done_job, result, used)

    def _after(self, job: Job, result: Result, used=None, tell: bool = True) -> None:
        """A finished job: the answer to you (unless it's quiet), then its follow-up (then_action)."""
        aud = self.audience(job.id)
        if tell and not result.ok and self.rescue is not None and not aud:  # (0.11.0, alive.restart)
            try:
                if self.rescue(job, result, list(self.steps.get(job.id, ()))):
                    return
            except Exception as e:
                self.app.events.emit("job_then_failed", job=job.id, error=str(e)[:300])
        if tell and not job.quiet:
            self._deliver(job, result, used)
        then = self._read("select then_action, then_payload from jobs where id=?", (job.id,))
        if then and then[0] and then[0] in self.then_actions:
            self._following.add(job.id)
            try:
                self.then_actions[then[0]](job, result, json.loads(then[1] or "{}"))
            except Exception as e:
                self.app.events.emit("job_then_failed", job=job.id, error=str(e)[:300])
            finally:
                self._following.discard(job.id)
        with self._lock:
            steps = self.steps.pop(job.id, [])
        if aud == "fresh":  # (0.12.1) its words stay in its chat only: nothing here to learn from or look up
            with self._lock:
                self._db.execute("update jobs set prompt='' where id=?", (job.id,))  # finished_since leaves it out
            # the terminal still has to read a quiet one's answer
            self._forget_fresh(FRESH_KEEP_S if job.quiet or not tell else 0)
        if self.watchers and not aud:  # (voice id) nothing learns from a guest's turn, nor a fresh chat's
            try:
                payload = json.loads((then[1] if then else None) or "{}")
            except ValueError:
                payload = {}
            info = {"steps": steps, "then": (then[0] if then else None) or "", "payload": payload}
            for fn in list(self.watchers):
                try:
                    fn(job, result, info)
                except Exception as e:  # a watcher's mistake never touches the answer, which is delivered already
                    self.app.events.emit("job_watcher_failed", job=job.id, error=f"{type(e).__name__}: {e}"[:300])

    def expected(self, brain: str, level: str) -> float | None:
        """How long a request of yours on this AI and effort usually takes: the median of the last 9 that answered,
        or None with fewer than PLAN_SAMPLES."""
        rows = self._read(
            "select seconds from jobs where lane='you' and status='ok' and brain=? and effort=? "
            "and seconds is not null order by finished desc limit 9",
            (brain, level),
            one=False,
        )
        secs = sorted(float(r[0]) for r in rows or [])
        return secs[len(secs) // 2] if len(secs) >= PLAN_SAMPLES else None

    def plan_line(self, job: Job, brain, level: str, recalled: int = 0) -> str:
        """The plan line before a long text answer of yours (jobs.plan_line); "" when there's none. Never for quiet or
        background work (a call's requests are quiet) or while you're on a call."""
        if not self.app.settings.get("jobs.plan_line") or job.quiet or job.background or job.lane != "you":
            return ""
        try:
            if self.app.availability.on_call_until():
                return ""
        except Exception:  # no availability: no reason to hold it
            pass
        est = self.expected(brain.id, level)
        if est is None or est <= PLAN_S:
            return ""
        prompt = job.prompt.split("Current request:\n", 1)[-1]
        steps = []
        if "Files they sent with it" in prompt:
            steps.append("Opening the file you sent")
        if URL.search(prompt):
            steps.append("Reading the link")
        if NOTES_CUE.search(prompt):
            steps.append("Searching your notes")
        if recalled:
            steps.append(f"going over {recalled} remembered {_plural('item', recalled)}")
        first = (", ".join(steps[:2]) or "Thinking it through").capitalize()
        line = f"{first}, then answering (about {_took(est)} with {SHORT.get(brain.id, brain.label)})."
        reply_to = int(job.reply_to) if job.reply_to and job.reply_to.isdigit() else job.reply_to
        self.app.notify(line, kind="info", reply_to=reply_to, why="asked")
        self.app.events.emit("job_plan_line", job=job.id, expected=round(est))
        return line

    def note_step(self, jid: str, name: str, args: dict | None = None) -> None:
        """One tool use by a request that is running in this process (from core/tools.py:run_tool): its tool log."""
        with self._lock:
            if jid not in self._stops:  # not one of ours, or over already
                return
            log = self.steps.setdefault(jid, [])
            if len(log) < MAX_STEPS:
                log.append(
                    {
                        "name": str(name)[:60],
                        "args": json.dumps(args or {}, ensure_ascii=False, default=str)[:300],
                        "at": time.time(),  # (0.10.1) when, for the AI jobs page's step times
                    }
                )

    def _receipt(self, jid: str, used, level: str, seconds: float, model: str = "", fell: str = "") -> str:
        """The run receipt of a request that just ran: who decided and who answered (with their models; a fallback
        says why), effort, time, the share of today's limit (when core/quota.py knows the limit) and what it did from
        its tool log."""
        with self._lock:
            steps = list(self.steps.get(jid, ()))
        pct = None
        try:
            pool = self.app.quota.pool(used, level)
            pct = self.app.quota.status(pool)["pct"] if pool else None
        except Exception:  # a broken count never stops the answer
            pass
        d = self.decided.get(jid) or {}
        same = d.get("brain") == used.id and (d.get("model") or "") == (model or "")
        decided = "" if same else d.get("who", "")  # the same model decided and answered: nothing to tell apart
        return receipt(used, level, seconds, pct, steps, self.recalled.get(jid, 0), model, decided, fell)

    def receipt(self, jid: str) -> str:
        """A finished request's run receipt, to show under its answer ("" when jobs.receipt is off or no AI ran)."""
        if not self.app.settings.get("jobs.receipt"):
            return ""
        return (self._read("select receipt from jobs where id=?", (jid,)) or [None])[0] or ""

    def _started(self, jid: str, pid: int, job) -> None:
        """An AI program started for this job: its pid noted; (0.9.2, a fix) automatic work's (background, or a lane
        that isn't yours) runs niced (+10), so a spoken turn's transcriber never waits behind it."""
        self._mark(jid, proc=_process(pid))
        if getattr(job, "background", False) or (getattr(job, "lane", "you") or "you") != "you":
            from kurooto.core import proc

            proc.run_nicer(pid)

    def _mark(self, jid: str, **cols) -> None:
        """Note how a running job is doing (which AI, its program, its deadline); each note is a sign of life."""
        cols["activity"] = time.time()
        sets = ", ".join(f"{k}=?" for k in cols)  # constant column names only
        with self._lock:
            self._db.execute(f"update jobs set {sets} where id=? and status='running'", (*cols.values(), jid))

    # ------------------------------------------------------------------------------------- ending early
    def _end(self, jid: str, verdict: Verdict, detail: str, tell: bool = True) -> bool:
        """End a queued or running job as failed now: its program (and what that started) is stopped, the thread
        running it stops at its next step and its late answer is dropped. You're told unless tell=False or it's
        quiet; its follow-up runs with the failure. False if it wasn't queued or running."""
        t = time.time()
        with self._lock:
            row = self._db.execute("select status, proc from jobs where id=?", (jid,)).fetchone()
            if not row or row[0] not in ACTIVE:
                return False
            self._db.execute(
                "update jobs set status='failed', verdict=?, finished=?, detail=?, proc=null, deadline=null, "
                "seconds=case when started is null then 0 else round(? - started, 1) end where id=?",
                (verdict.value, t, detail[:2000], t, jid),
            )
        ev = self._stops.get(jid)
        if ev is not None:
            ev.set()
        if row[1] and _alive(row[1]):
            proc.kill_tree(int(str(row[1]).split(":")[0]))
        self.app.events.emit("job_ended", job=jid, verdict=verdict.value, was=row[0])
        self._after(self.get(jid), Result(verdict, detail=detail), tell=tell)
        self.poke()
        return True

    def cancel(self, jid: str) -> Job | None:
        """Cancel a queued or running request (a running agent program is stopped with everything it started). The
        job, or None if it wasn't waiting or running."""
        if not self._end(jid, Verdict.CANCELLED, "cancelled by you", tell=False):
            return None
        self.app.events.emit("job_cancelled", job=jid)
        return self.get(jid)

    def find(self, ref: str) -> Job | None:
        """A running or waiting job by its id, or by the start of it when only one matches."""
        ref = str(ref or "").strip().lower()
        act = self.active()
        hit = [j for j in act if j.id == ref] or [j for j in act if ref and j.id.startswith(ref)]
        return hit[0] if len(hit) == 1 else None

    def halt(self) -> None:
        """Kurooto is stopping: running jobs take no more steps and give no answer. They stay "running" with this
        process gone, so the next start runs them again (recover)."""
        for ev in list(self._stops.values()):
            ev.set()

    def watchdog(self) -> list[str]:
        """End this process's stuck jobs as failed: no AI at work on it and no program running for jobs.stuck_min
        minutes, or a try still going past its time limit plus grace. Returns their ids."""
        try:
            stuck = max(1.0, float(self.app.settings.get("jobs.stuck_min") or 10)) * 60
        except (TypeError, ValueError):
            stuck = 600.0
        t, out = time.time(), []
        rows = self._read(
            "select id, proc, activity, started, deadline from jobs where status='running' and runner=?",
            (RUNNER,),
            one=False,
        )
        for jid, pr, act, started, deadline in rows:
            if deadline is not None:
                if t > deadline and self._end(jid, Verdict.TIMEOUT, "still going past its time limit; stopped"):
                    out.append(jid)
                continue
            if pr and _alive(pr):
                continue
            if t - float(act or started or t) > stuck:
                why = f"nothing happened for {round(stuck / 60)} min, with no AI at work on it; stopped"
                if self._end(jid, Verdict.STUCK, why):
                    out.append(jid)
        return out

    def corrected(self, said: str, within_s: float = 600) -> str | None:
        """You said "that's not what I asked" (core/tuning.py:heard): your last request answered in the last
        `within_s` seconds keeps your words (300 characters; forgotten with the request), once. Its id, or None."""
        with self._lock:
            row = self._db.execute(
                "select id from jobs where status in ('ok','failed') and coalesce(lane,'you')='you' and finished >= ? "
                "and coalesce(corrected,'')='' order by finished desc limit 1",
                (time.time() - within_s,),
            ).fetchone()
            if row:
                self._db.execute("update jobs set corrected=? where id=?", ((said or "").strip()[:300] or "-", row[0]))
        return row[0] if row else None

    def _attempt(self, jid: str, brain: str, result: Result) -> None:
        tools = result.usage.get("tool_calls") if isinstance(result.usage, dict) else 0
        with self._lock:
            self._db.execute(
                "insert into attempts(job, brain, verdict, at, seconds, tool_calls) values(?,?,?,?,?,?)",
                (jid, brain, result.verdict.value, time.time(), round(result.seconds, 1), int(tools or 0)),
            )

    def usage(self, days: int = 7) -> list[dict]:
        """AI requests per day (local time) per brain over the last `days` days, with usage-limit hits."""
        start = datetime.datetime.combine(
            datetime.date.today() - datetime.timedelta(days=days - 1), datetime.time()
        ).timestamp()
        rows = self._read(
            "select date(at, 'unixepoch', 'localtime'), brain, count(*), sum(verdict = 'rate_limited'), "
            "sum(coalesce(tool_calls, 0)) from attempts where at >= ? group by 1, 2 order by 1, 2",
            (start,),
            one=False,
        )
        return [
            {"day": d, "brain": b, "requests": n, "limited": lim or 0, "tool_calls": tc or 0}
            for d, b, n, lim, tc in rows
        ]

    def _last_resort(self, main):
        """When the main AI can't do a request: Gemini hands over to an agent program (agy, Claude Code) that is
        installed and has worked here before. Agent programs do NOT roll over to the free Gemini key (its limit)."""
        if main is None:
            return None
        if main.id == "gemini":
            for key in providers.agent_programs(self.app):
                brain = providers.build(self.app, key)
                if (
                    brain is not None
                    and brain.available()[0]
                    and getattr(brain, "has_worked", lambda a: False)(self.app)
                ):
                    return brain
        return None

    def _problem(self, brain, result: Result, nxt=None, level: str = "medium") -> None:
        """Tell the user about a usage limit or a sign-out, at most once an hour per brain."""
        if result.verdict not in (Verdict.RATE_LIMITED, Verdict.AUTH):
            return
        flag = self.dir / f"told-{brain.id}-{result.verdict.value}"
        if flag.exists() and time.time() - flag.stat().st_mtime < 3600:
            return
        flag.touch()
        text = FRIENDLY[result.verdict].format(brain=brain.label)
        pool = self.app.quota.pool(brain, level)
        if result.verdict == Verdict.RATE_LIMITED and self.app.quota.used_up(pool):  # the day's limit: one plain line
            text = self.app.quota.line(pool, brain.label) + (
                f" Requests go to the fallback ({nxt.label}) meanwhile." if nxt is not None else ""
            )
        elif result.verdict == Verdict.RATE_LIMITED:
            text += (
                f" Requests go to the fallback ({nxt.label}) meanwhile."
                if nxt is not None
                else (" Requests will fail until it resets. You can set a fallback brain in Settings.")
            )
        self.app.notify(
            text,
            title=f"{brain.label}: action needed" if result.verdict == Verdict.AUTH else None,
            kind="info",
            urgent=True,
            why="ai.limit",
        )

    def _deliver(self, job: Job, result: Result, used) -> None:
        label = used.label if used else "AI"
        why = (self._read("select why from jobs where id=?", (job.id,)) or [None])[0] or "asked"  # core/calm.py
        pool = self.app.quota.pool(used, job.effort or "medium")
        head = f"[{label} · {job.effort or '?'}{'' if result.ok else ' · failed'}] {job.title}"
        if not self.app.settings.get("jobs.header", True) and result.ok:  # (0.8.17) the answer alone
            head = ""
        if result.ok:
            note = (result.usage or {}).get("note")
            body = f"{result.text}\n\n{note}" if note else result.text
        elif result.detail == DENIED_HELP:
            body = DENIED_HELP
        elif result.verdict == Verdict.RATE_LIMITED and self.app.quota.used_up(pool):
            body = self.app.quota.line(pool, label)  # "Google's free limit for today is used up, resets at 12:30; ..."
        elif result.detail.startswith(GAVE_UP):  # it waited local_helper.hold_h for the internet
            body = result.detail
        else:
            body = FRIENDLY.get(result.verdict, "It failed.").format(brain=label)
        reply_to = int(job.reply_to) if job.reply_to and job.reply_to.isdigit() else job.reply_to
        cases = self.app.modules.get("cases") if self.app.is_on("cases") else None  # (wrong) a Wrong button on it
        buttons = cases.answer_buttons(job.id) if cases is not None else None
        if result.ok:  # (0.10.0) a project request: what it kept for the project (Undo) and, scoped, its name
            try:
                from kurooto.core import projectspace

                foot, undo = projectspace.footer(self.app, job)
            except Exception:
                foot, undo = "", []
            if foot:
                body = f"{body}\n\n{foot}"
                buttons = [*(buttons or []), *undo] or None
            chat = self.app.modules.get("chat")  # (0.10.1, /chat use) Telegram carrying on an app chat: which one
            where = chat.tg_mark(job.id) if chat is not None and hasattr(chat, "tg_mark") else ""
            if where:
                body = f"{body}\n\n{where}"
        tail = self.receipt(job.id) or None  # the run receipt, last (Telegram shows it in italics)
        end = f"\n\n{tail}" if tail else ""
        if len(body) > LONG:
            md = self.dir / f"{job.id}-result.md"
            md.write_text(body, encoding="utf-8")
            self.app.notify(
                f"{head}\n\n{body[:1500]}\n\n[…the full answer is attached]{end}".lstrip(),
                kind="result",
                reply_to=reply_to,
                buttons=buttons,
                why=why,
                tail=tail,
            )
            # the file follows the answer (the phone app's chat gets a link: calls/chat.py:send_file)
            self.app.notify(job.title, kind="result", file=str(md), reply_to=reply_to, why=why)
        else:
            self.app.notify(
                f"{head}\n\n{body}{end}".lstrip(), kind="result", reply_to=reply_to, buttons=buttons, why=why, tail=tail
            )
        chat = self.app.modules.get("chat")
        if chat is not None and result.ok and result.text and getattr(chat, "owns", lambda _j: True)(job.id):
            try:  # only chat's own requests: a digest's or a research run's prompt isn't something you said
                chat.record_turn(job.prompt, result.text, jid=job.id)  # a phone app chat keeps its own
            except Exception:
                pass

    def _defer(self, jid: str, until: float) -> None:
        """Background work whose free limits are kept for you: back in the queue until the reset, never dropped."""
        until = max(float(until), self.app.quota.clock() + 60)
        with self._lock:
            self._db.execute(
                "update jobs set status='queued', not_before=?, runner=null, started=null, proc=null, deadline=null "
                "where id=? and status='running'",
                (until, jid),
            )
        self.app.events.emit("job_deferred", job=jid, until=datetime.datetime.fromtimestamp(until).isoformat())

    def again(self, jid: str) -> bool:
        """(0.11.0) A request that failed goes back in the queue as it was: its id, words, chat and follow-up."""
        with self._lock:
            n = self._db.execute(
                "update jobs set status='queued', verdict=null, detail=null, finished=null, runner=null, started=null, "
                "proc=null, deadline=null where id=? and status='failed' and prompt != ''",
                (jid,),
            ).rowcount
        self.steps.pop(jid, None)
        if n:
            self.app.events.emit("job_again", job=jid)
            self.poke()
        return bool(n)

    def _hold(self, jid: str, job: Job) -> None:
        """No internet (core/helper.py): back in the queue, looked at again every RETRY_S and at once when the
        connection is back (unhold). You're told the first time it waits (your own requests); one that waited
        local_helper.hold_h ends with a message. Never dropped silently."""
        from kurooto.core import helper as helper_mod

        t = time.time()
        first = (self._read("select held from jobs where id=?", (jid,)) or [None])[0]
        hold_s = self.app.helper.hold_s()
        if first and t - float(first) > hold_s:
            h = round(hold_s / 3600)
            self._end(
                jid,
                Verdict.TIMEOUT,
                f"{GAVE_UP} for {h} h and didn't run, as the internet stayed down. Send it again once you're online.",
            )
            return
        with self._lock:
            self._db.execute(
                "update jobs set status='queued', held=coalesce(held, ?), held_until=?, runner=null, started=null, "
                "proc=null, deadline=null where id=? and status='running'",
                (t, t + helper_mod.RETRY_S, jid),
            )
        self.app.events.emit("job_held", job=jid, lane=job.lane, first=not first)
        if not first and job.lane == "you" and not job.quiet:
            from kurooto.core.calm import ASKED

            reply_to = int(job.reply_to) if job.reply_to and job.reply_to.isdigit() else job.reply_to
            self.app.notify(self.app.helper.waiting_line(job.title), kind="info", reply_to=reply_to, why=ASKED)

    def unhold(self) -> list[str]:
        """The internet is back: what waited for it runs now. The titles of your own requests among them."""
        with self._lock:
            rows = self._db.execute(
                "select title, coalesce(lane, 'you'), quiet from jobs where status='queued' and held_until is not null"
            ).fetchall()
            self._db.execute("update jobs set held_until=null where status='queued' and held_until is not null")
        if rows:
            self.poke()
        return [title for title, lane, quiet in rows if lane == "you" and not quiet]

    def held(self) -> int:
        """Requests waiting for the internet connection."""
        row = self._read("select count(*) from jobs where status='queued' and held_until is not null")
        return int(row[0]) if row else 0

    def resume(self) -> int:
        """A free limit answers again before its reset: waiting work gets another look now (core/quota.py)."""
        with self._lock:
            n = self._db.execute(
                "update jobs set not_before=null where status='queued' and not_before is not null"
            ).rowcount
        if n:
            self.poke()
        return n

    def waiting(self) -> int:
        """Background requests waiting for a free limit's reset."""
        row = self._read(
            "select count(*) from jobs where status='queued' and not_before > ?", (self.app.quota.clock(),)
        )
        return int(row[0]) if row else 0

    # ------------------------------------------------------------------------------------- /jobs
    def line(self, j: Job) -> str:
        """One running or waiting job, for /jobs and `kurooto jobs`."""
        t = time.time()
        if j.status == "running":
            who = providers.label(j.brain or "", j.brain or "")
            what = f"{SHORT.get(j.brain or '', who) or 'starting'} · {_mins(t - (j.started or t))}"
        else:
            what = f"waiting {_mins(t - j.created)}"
            if j.not_before and j.not_before > t:
                what += f", until a free limit resets ({datetime.datetime.fromtimestamp(j.not_before):%H:%M})"
            elif (self._read("select held_until from jobs where id=?", (j.id,)) or [None])[0]:
                what += ", for the internet connection"
            elif j.background and self.app.power.current != "normal":
                what += ", for the charger"
        lane = "" if j.lane == "you" else " · background"
        return f"- {j.title} · {what}{lane} ({j.id})"

    def command(self, arg: str = "") -> tuple[str, list | None]:
        """/jobs: what's running and waiting, each with a Cancel button, then the last few that finished.
        /jobs cancel <id|all> does it from the keyboard."""
        words = arg.split()
        if words and words[0].lower() in ("cancel", "stop"):
            return self.cancel_text(words[1] if len(words) > 1 else ""), None
        act = self.active()
        run = [self.line(j) for j in act if j.status == "running"]
        wait = [self.line(j) for j in act if j.status == "queued"]
        lines = (["Running:", *run] if run else []) + (["Waiting:", *wait] if wait else [])
        if not act:
            lines.append("Nothing running or waiting.")
        done = [j for j in self.recent(12) if j.status not in ACTIVE][:5]
        if done:
            lines += ["", "Last finished:"] + [
                f"{j.status:7} {j.effort or '-':6} {f'{j.seconds:.0f}s' if j.seconds else '':>5}  {j.title}"
                + (f" · {NAMES.get(j.brain) or providers.label(j.brain)}" if j.brain else "")
                + (f" {short_model(j.model, j.effort or '')}" if j.brain and j.model else "")
                + (f" ({j.verdict})" if j.status == "failed" and j.verdict else "")
                for j in done
            ]
        if len(act) > 1:
            lines.append("\n/jobs cancel <id> (or all) cancels from here too.")
        buttons = [[(f"Cancel: {j.title[:40]}", f"job:{j.id}:cancel")] for j in act[:8]]
        if len(act) > 1:
            buttons.append([("Cancel all", "job:all:cancel")])
        return "\n".join(lines), buttons or None

    def cancel_text(self, ref: str) -> str:
        """/jobs cancel <id|all>, a Cancel button, `kurooto jobs --cancel`: what happened, in one line."""
        ref = str(ref or "").strip()
        if not ref:
            return "Which one? /jobs lists them with their ids: /jobs cancel <id>, or /jobs cancel all."
        if ref.lower() == "all":
            gone = [j for j in self.active() if self.cancel(j.id)]
            if not gone:
                return "Nothing was running or waiting."
            return f"Cancelled {len(gone)}: " + "; ".join(j.title for j in gone)[:600] + "."
        j = self.find(ref)
        if j is None:
            return f"No running or waiting request {ref} (it may have finished: /jobs)."
        return f"Cancelled: {j.title}." if self.cancel(j.id) else f"{j.title} had finished already."

    def button(self, ref: str, act: str) -> str:
        """The Cancel buttons under /jobs ("job:<id>:cancel", "job:all:cancel")."""
        if act != "cancel":
            return "unknown button"
        return self.cancel_text(ref)[:190]

    def close(self) -> None:
        self._db.close()


FROM = {  # Incoming.via -> the words the AI jobs tab shows (source)
    "telegram": "Telegram",
    "app": "phone chat",
    "terminal": "talk box or terminal",
    "setup": "setup page",
    "voice": "voice at the desk",
    "routine": "a routine",
}


def source(app, j: Job) -> dict:
    """(0.9.0) Where a request came from, for the dashboard's AI jobs tab (look.jobs_source): {"from": words} and, for
    the phone app's chat, {"session": its chat}, so the tab can jump there. From what Chat recorded (modules/chat.py:
    job_via), else the job itself: an answer for the app's chat, work that started by itself."""
    chat = app.modules.get("chat")
    via, sid = ("", "")
    if chat is not None and hasattr(chat, "job_via"):
        try:
            via, sid = chat.job_via(j.id)
        except Exception:
            pass
    rt = str(j.reply_to or "")
    if via == "app" or rt.startswith("app:"):
        return {"from": FROM["app"], "session": sid or "main"}
    if via in FROM:
        return {"from": FROM[via]}
    if j.background or j.lane != "you":
        return {"from": "by itself"}
    return {"from": "Telegram"} if rt else {"from": ""}


def public(j: Job) -> dict:
    """A job for the dashboard and `kurooto jobs`: what it is and how it's going (not what was asked or answered)."""
    keys = ("id", "title", "status", "verdict", "effort", "seconds", "created", "started", "brain", "lane", "model")
    return {k: getattr(j, k) for k in keys} | {"receipt": j.receipt or ""}


def _clock(ts: float) -> str:
    """14:02, or Mon 14:02 on another day."""
    d = datetime.datetime.fromtimestamp(float(ts))
    return f"{d:%H:%M}" if d.date() == datetime.date.today() else f"{d:%a %H:%M}"


def _mins(secs: float) -> str:
    m = int(max(0, secs) // 60)
    return "under a minute" if m < 1 else f"{m} min" if m < 120 else f"{m // 60} h"


def mcp_command() -> list[str]:
    """How an agent program starts Kurooto's tool server (`kurooto mcp`), with this version's own Python."""
    return command()


def who(brain, model: str = "", effort: str = "") -> str:
    """An AI and its model, short: "Claude Code opus-4.5", "agy 3.8-flash"; a model on this computer or behind an API
    key by its model alone ("gemma4:e4b")."""
    if brain is None:
        return short_model(model, effort)
    m = short_model(model, effort)
    if brain.kind != "cli" and m:
        return m
    name = NAMES.get(brain.id, brain.label)
    return f"{name} {m}" if m else name


def handed(first: tuple | None, skipped: tuple | None, used) -> str:
    """Why another AI answered, for the run receipt: "Claude Code hit its limit; agy answered", "Claude Code is at its
    limit until 15:00; agy answered"."""
    them = SHORT.get(used.id, NAMES.get(used.id, used.label))
    if first is not None:
        return f"{_why(*first)}; {them} answered"
    brain, until = skipped
    name = SHORT.get(brain.id, NAMES.get(brain.id, brain.label))
    return f"{name} is at its limit until {_clock(until)}; {them} answered"


def _clock(ts: float) -> str:
    d = datetime.datetime.fromtimestamp(ts)
    return f"{d:%H:%M}" if d.date() == datetime.date.today() else f"{d:%a %H:%M}"


def receipt(
    brain,
    effort: str,
    seconds: float,
    pct: int | None,
    steps: list[dict],
    recalled: int = 0,
    model: str = "",
    decided: str = "",
    fell: str = "",
) -> str:
    """The run receipt: one line built from the run's own record, never from the answer's words, e.g.
    "agy · 3.8-flash · medium · 42 s · 12% of today's limit · searched notes, wrote 1 note · used 2 remembered items".
    The model is the one it ran with (agy's --model, the one Claude Code says it used), shortened. decided: the model
    that made the quick decision (the effort), when it isn't the one that answered ("decided by gemma4:e4b, answered
    by Claude Code · opus-4.5 · ..."). fell: why another AI answered ("Claude Code hit its limit; agy answered"). An
    agent program may also work with tools of its own, which Kurooto doesn't see: with none of Kurooto's, it "did
    nothing through Kurooto". recalled: how many remembered items it was told (core/assembler.py)."""
    name = NAMES.get(brain.id, brain.label)
    lead = fell or name
    if decided:
        lead = f"decided by {decided}; {fell}" if fell else f"decided by {decided}, answered by {name}"
    m = short_model(model, effort)
    head = [lead, *([m] if m else []), effort, _took(seconds)]
    if pct is not None:
        head.append(f"{pct}% of today's limit")
    did = _did(steps) or ["did nothing" if brain.kind != "cli" else "did nothing through Kurooto"]
    tail = f" · used {recalled} remembered item{'s' if recalled != 1 else ''}" if recalled else ""
    line = " · ".join(head) + " · " + ", ".join(did) + tail
    while len(line) > RECEIPT_MAX and len(did) > 1:
        did = did[:-1]
        line = " · ".join(head) + " · " + ", ".join(did) + " and more" + tail
    if len(line) > RECEIPT_MAX:  # long model names: what it did goes first, never half a word
        line = " · ".join(head) + tail
    return line if len(line) <= RECEIPT_MAX else line[: RECEIPT_MAX - 1] + "…"


def _did(steps: list[dict]) -> list[str]:
    """What a run did, from its tool log, in the order it first did each: ["searched notes", "wrote 2 notes"]."""
    counts: dict[tuple[str, str], int] = {}
    other = 0
    for s in steps:
        act = ACTS.get(str(s.get("name") or ""))
        if act is None:
            other += 1
        else:
            counts[act] = counts.get(act, 0) + 1
    out = [f"{verb} {n} {_plural(noun, n)}" if noun else verb for (verb, noun), n in counts.items()]
    if other:
        out.append(f"used {other} other tool{'s' if other > 1 else ''}")
    return out


def _plural(noun: str, n: int) -> str:
    if n == 1:
        return noun
    return noun[:-1] + "ies" if noun.endswith("y") else noun + "s"


def _took(secs: float) -> str:
    s = max(1, round(secs))
    if s < 60:
        return f"{s} s"
    return f"{round(s / 60)} min" if s < 3600 else f"{s // 3600} h {round(s % 3600 / 60)} min"


def _why(brain, result: Result) -> str:
    """Why the main AI didn't answer, for the line under an answer from the last-resort one."""
    who = SHORT.get(brain.id, brain.label)
    return {
        Verdict.DENIED: f"{who} couldn't do this unattended",
        Verdict.RATE_LIMITED: f"{who} hit its limit",
        Verdict.AUTH: f"{who} isn't signed in" if brain.kind == "cli" else f"{who} stopped working",
        Verdict.EMPTY: f"{who} gave no answer",
    }.get(result.verdict, f"{who} failed")


def result_path(app: App, jid: str) -> Path:
    return app.paths.state / "jobs" / f"{jid}-result.md"
