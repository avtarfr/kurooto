"""The box a plugin Kurooto made for itself lives in, for good (0.15.0). It's what lets one be added without a tap.

The plugin runs in a process of its own inside bubblewrap, in the same pretend Kurooto its tests use (testing.py):

    sees      the system's programs, the Python Kurooto runs on, its own files (read-only)
    writes    only <state>/boxes/<name>/home: its home, and what it keeps
    never     the internet, your files, notes, settings or keys, other programs' processes, any other feature's data

Kurooto never imports its code. It puts a stand-in feature (Boxed) in its place, held to the card like any add-on by
link, and passes text to and fro, one JSON line each way:

    in    a command you typed, a sentence an intent of its may be meant by, what the AI gave one of its tools, a job
    out   the answer, and what it wants to tell you (app.notify)

One call at a time, CALL_S seconds each. It starts when it's needed and ends after IDLE_S without work, so one at rest
costs nothing. Its files are the ones that were checked (core/addons.py's digest), its limits are set before its code
loads, and one that floods you is stopped. With no working bubblewrap here nothing is boxed and nothing is added by
itself: Kurooto asks (make.py).
"""

from __future__ import annotations

import contextlib
import functools
import itertools
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any

from kurooto.core import config
from kurooto.modules.base import Command, Incoming, Intent, Module
from kurooto.modules.calls.tools import Tool

if TYPE_CHECKING:
    from kurooto.app import App

CALL_S = 30  # the longest one call may take, its start among it
IDLE_S = 600  # ends after this long without work
MATCH_S = 4  # a sentence that may be meant for it waits no longer than this
LINE = 400_000  # characters of one answer line
SAY = 3500  # characters of one message or answer
FLOOD, FLOOD_S = 30, 600  # more messages than this in ten minutes: something runs wild in it
MEM, FILE, FILES = 1024**3, 32 * 1024**2, 256  # its memory, the largest file, how many open
BOXED = "KUROOTO_BOXED"  # set in the box: testing.Plugin takes away what doesn't work there
PLUGIN, HOME = "/plugin", "/box"
NOT_WORDS = frozenset(
    "a an and are as at be by can could did do does for from get give had has have how i if in into is it its just me "
    "my now of on or our please put say set show so some tell that the then there this to up us was we what when where "
    "which who will with would you your".split()
)


class BoxError(RuntimeError):
    """It couldn't answer; says why."""


# --------------------------------------------------------------------------------------------- the sandbox
def _argv(app: App | None, folder: Path, home: Path, cmd: list[str]) -> list[str]:
    import kurooto
    from kurooto.core import coderun

    exe = shutil.which("bwrap") or "bwrap"
    a = [exe, "--die-with-parent", "--new-session", "--unshare-all", "--hostname", "box", "--clearenv",
         "--ro-bind", "/usr", "/usr", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp"]  # noqa: S108  # fmt: skip
    for d in ("/bin", "/sbin", "/lib", "/lib64"):
        p = Path(d)
        if p.is_symlink():
            a += ["--symlink", os.readlink(d), d]
        elif p.is_dir():
            a += ["--ro-bind", d, d]
    for f in coderun.ETC:
        if f not in ("/etc/passwd", "/etc/group"):  # they hold your name
            a += ["--ro-bind-try", f, f]
    code = str(Path(kurooto.__file__).resolve().parent.parent)
    seen = list(dict.fromkeys([*coderun._prefixes(sys.executable), code]))
    for d in seen:
        a += ["--ro-bind-try", d, d]
    if app is not None:  # whatever of yours lies inside one of those stays out
        p = app.paths
        for d in (p.config, p.state, p.data):
            if any(Path(d).is_relative_to(s) for s in seen):
                a += ["--tmpfs", str(d)]
    a += ["--ro-bind", str(folder), PLUGIN, "--bind", str(home), HOME, "--chdir", HOME]
    env = {"HOME": HOME, "PATH": "/usr/local/bin:/usr/bin:/bin", "LANG": "C.UTF-8", "PYTHONPATH": code, BOXED: "1",
           "PYTHONDONTWRITEBYTECODE": "1", "TMPDIR": "/tmp"}  # noqa: S108  # fmt: skip
    if os.environ.get("TZ"):
        env["TZ"] = os.environ["TZ"]
    for k, v in env.items():
        a += ["--setenv", k, v]
    return [*a, *cmd]


@functools.lru_cache(maxsize=1)
def works() -> bool:
    """bubblewrap is here and may make a sandbox (some systems don't let it). Asked once."""
    exe = shutil.which("bwrap")
    if not sys.platform.startswith("linux") or not exe:
        return False
    try:
        r = subprocess.run(  # noqa: S603 (a fixed command)
            [exe, "--unshare-all", "--die-with-parent", "--ro-bind", "/", "/", shutil.which("true") or "true"],
            capture_output=True, timeout=10, check=False,
        )  # fmt: skip
    except (OSError, subprocess.TimeoutExpired):
        return False
    return r.returncode == 0


def unfit(manifest: dict, folder: Path) -> list[str]:
    """What on its card or in its files a boxed plugin can't have, in words for the AI that writes it."""
    out = [f"it runs without the internet, so it can't have the site {h}" for h in manifest.get("hosts") or []]
    out += [f"it can't start programs, so not {p['name']}" for p in manifest.get("programs") or []]
    if manifest.get("classify"):
        out.append('"classify" can\'t be true')
    out += [f"it can't bring a {d} folder" for d in ("skills", "prompts") if (folder / d).exists()]
    return out


# ------------------------------------------------------------------------------------------- inside the box
def _limits() -> None:
    import resource

    for what, most in ((resource.RLIMIT_DATA, MEM), (resource.RLIMIT_FSIZE, FILE), (resource.RLIMIT_NOFILE, FILES)):
        with contextlib.suppress(OSError, ValueError):
            resource.setrlimit(what, (most, most))
    with contextlib.suppress(OSError):
        os.nice(5)


def _plain(x: Any) -> Any:
    return json.loads(json.dumps(x, default=str))


def _spec(k) -> list[dict]:
    """What its features offer, as text: all Kurooto ever learns of them."""
    out = []
    for mid in k.features:
        m = k.app.modules[mid]
        tools = {t.name: t for kind in ("agent_tools", "call_tools") for t in (getattr(m, kind, list)() or [])}
        jobs = [{"name": j.key.partition(":")[2], "spec": j.spec} for j in k.app.scheduler.jobs(f"{mid}:") if j.spec]
        out.append({
            "id": mid, "title": m.title, "description": m.description, "privacy": m.privacy, "jobs": jobs,
            "commands": [{"name": c.name, "help": c.help, "usage": c.usage} for c in m.commands()],
            "intents": [{"name": i.name, "description": i.description, "examples": list(i.examples or ())}
                        for i in m.intents()],
            "tools": [{"name": t.name, "description": t.description, "params": t.params, "required": list(t.required),
                       "writes": bool(t.writes), "hint": t.hint} for t in tools.values()],
            "defaults": k.app.settings.defaults(mid),
        })  # fmt: skip
    return _plain(out)


def _do(k, req: dict) -> Any:
    """One thing asked of it."""
    do, mid, name = req["do"], str(req.get("of") or ""), str(req.get("name") or "")
    if do == "hello":
        return {"features": _spec(k), "problems": k.errors()}
    m = k.app.modules[mid]
    for key, v in (req.get("settings") or {}).items():
        if k.app.settings.get(f"{mid}.{key}") != v:
            k.app.settings.set(f"{mid}.{key}", v)
    if do == "job":
        return k.run(f"{mid}:{name}")
    if do == "tool":
        tools = {t.name: t for kind in ("agent_tools", "call_tools") for t in (getattr(m, kind, list)() or [])}
        return str(tools[name].run(req.get("args") or {}) or "")[:SAY]
    text, got = str(req.get("text") or ""), []
    if do == "match":
        return _plain(next(i for i in m.intents() if i.name == name).match(text))
    msg = Incoming(text, via=str(req.get("via") or "app"), respond=lambda t, buttons=None: got.append(str(t)))
    if do == "command":
        said = next(c for c in m.commands() if c.name == name).handler(msg, str(req.get("arg") or ""))
    elif do == "intent":
        said = next(i for i in m.intents() if i.name == name).run(msg, req.get("slots") or {})
    else:
        raise ValueError(f"unknown request {do}")
    return "\n".join(x for x in [*got, str(said or "")] if x)[:SAY]


def serve() -> int:
    """The program in the box: one JSON line in, one out, until Kurooto closes the pipe."""
    from kurooto.core import overlay
    from kurooto.selfbuild.testing import Plugin

    out = os.fdopen(os.dup(1), "w", encoding="utf-8")
    os.dup2(2, 1)  # what its code prints must not look like an answer
    lock = threading.Lock()

    def send(d: dict) -> None:
        with lock:
            out.write(json.dumps(d) + "\n")
            out.flush()

    _limits()
    with Plugin(Path(PLUGIN), home=HOME) as k:
        k.app.notify = lambda text, **kw: send({"says": str(text)[:SAY]})
        for raw in sys.stdin:
            req = json.loads(raw)
            failed = overlay.status(k.app).setdefault("errors", [])
            if req["do"] != "hello":
                failed.clear()
            try:
                got = {"out": _do(k, req)}
            except (Exception, SystemExit) as e:
                got = {"error": f"{type(e).__name__}: {e}"[:600]}
            now = overlay.status(k.app).get("errors") or []
            if req["do"] != "hello" and now and "error" not in got:  # it was caught on the way (overlay.guard)
                got = {"error": str(now[-1]["error"])[:600]}
            send({"id": req["id"], **got})
    return 0


# --------------------------------------------------------------------------------------- from Kurooto's side
class Box:
    """One plugin's process: started when needed, one call at a time."""

    def __init__(self, app: App, name: str, folder: Path, title: str = "", home: Path | None = None):
        self.app, self.name, self.folder, self.title = app, name, Path(folder), title or name
        self.top = Path(app.paths.state) / "boxes" / name
        self.home = home or self.top / "home"
        self._turn = threading.RLock()
        self._n = itertools.count(1)
        self._p: subprocess.Popen | None = None
        self._got: queue.Queue = queue.Queue()
        self._idle: threading.Timer | None = None
        self._said: list[float] = []

    def running(self) -> bool:
        return self._p is not None and self._p.poll() is None

    def _up(self) -> subprocess.Popen:
        if self.running():
            return self._p  # type: ignore[return-value]
        self.home.mkdir(parents=True, exist_ok=True)
        cmd = [sys.executable, "-m", "kurooto.selfbuild.box"]
        self._got, ready = queue.Queue(), queue.Queue()
        threading.Thread(target=self._keep, args=(_argv(self.app, self.folder, self.home, cmd), self._got, ready),
                         name=f"box-{self.name}", daemon=True).start()  # fmt: skip
        got = ready.get()
        if isinstance(got, Exception):
            raise BoxError(f"its box couldn't start: {got}")
        self._p = got
        return got

    def _keep(self, argv: list[str], answers: queue.Queue, ready: queue.Queue) -> None:
        """Starts it and reads it until it ends. The thread that starts it must live as long as it does: bubblewrap's
        --die-with-parent means the thread, not the program."""
        try:
            with (self.home.parent / f"{self.home.name}.err").open("wb") as err:
                p = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err)  # noqa: S603
        except OSError as e:
            ready.put(e)
            return
        ready.put(p)
        while raw := p.stdout.readline(LINE):  # type: ignore[union-attr]
            try:
                d = json.loads(raw)
            except ValueError:
                d = None
            if not isinstance(d, dict):
                p.kill()  # not a line of ours, or one far too long
                break
            if "says" in d:
                threading.Thread(target=self._says, args=(str(d["says"]),), name="box-says", daemon=True).start()
            else:
                answers.put(d)
        p.wait()
        answers.put(None)

    def _says(self, text: str) -> None:
        t = time.time()
        self._said = [x for x in self._said if t - x < FLOOD_S] + [t]
        if len(self._said) > FLOOD:
            if len(self._said) == FLOOD + 1:
                self.stop()
                self.failed("notify", BoxError(f"it sent more than {FLOOD} messages in ten minutes"))
            return
        if text.strip():
            self.used()
            self.app.notify(text[:SAY], kind="info", why="selfbuild.says", about=self.title[:60])

    def used(self) -> None:
        from kurooto.alive import wants

        with contextlib.suppress(Exception):
            wants.used(self.app, self.name)

    def failed(self, where: str, e: Exception) -> None:
        from kurooto.core import overlay

        mid = next((m.id for m in self.app.modules.values() if getattr(m, "box", None) is self), self.name)
        overlay._fail(self.app, f"{mid}.{where}", e)

    def call(self, do: str, wait: float = CALL_S, **kw) -> Any:
        """Ask it one thing. Raises BoxError with its own error, or when it takes too long (then it's ended)."""
        end = time.monotonic() + wait
        if not self._turn.acquire(timeout=wait):
            raise BoxError(f"it was busy for more than {wait:g} seconds")
        try:
            p, rid = self._up(), next(self._n)
            try:
                p.stdin.write((json.dumps({"id": rid, "do": do, **kw}, default=str) + "\n").encode())  # type: ignore[union-attr]
                p.stdin.flush()  # type: ignore[union-attr]
            except OSError:
                raise BoxError(self._last_words()) from None
            while True:
                try:
                    d = self._got.get(timeout=max(0.0, end - time.monotonic()))
                except queue.Empty:
                    self.stop()
                    raise BoxError(f"it took more than {wait:g} seconds") from None
                if d is None:
                    raise BoxError(self._last_words())
                if d.get("id") == rid:
                    break
            if d.get("error"):
                raise BoxError(str(d["error"]))
            return d.get("out")
        finally:
            self._rest()
            self._turn.release()

    def _last_words(self) -> str:
        try:
            said = (self.home.parent / f"{self.home.name}.err").read_bytes()[-1500:].decode("utf-8", "replace").strip()
        except OSError:
            said = ""
        return f"it stopped: {said.splitlines()[-1][:300]}" if said else "it stopped without a word"

    def _rest(self) -> None:
        if self._idle is not None:
            self._idle.cancel()
        self._idle = threading.Timer(IDLE_S, self._doze)
        self._idle.daemon = True
        self._idle.start()

    def _doze(self) -> None:
        if self._turn.acquire(blocking=False):  # busy: the call under way starts the wait anew
            try:
                self.stop()
            finally:
                self._turn.release()

    def stop(self) -> None:
        if self._idle is not None:
            self._idle.cancel()
        p, self._p = self._p, None
        if p is not None and p.poll() is None:
            p.kill()
            with contextlib.suppress(subprocess.TimeoutExpired):
                p.wait(3)


class Boxed(Module):
    """The stand-in for one feature of a boxed plugin: everything it offers is asked of the box."""

    def __init__(self, app: App, box: Box, spec: dict):
        super().__init__(app)
        self.box, self.spec = box, spec
        self.id, self.title = spec["id"], str(spec.get("title") or spec["id"])[:80]
        self.description = str(spec.get("description") or "")[:400]
        self.privacy = "It runs shut off in a sandbox: no internet, and none of your files."

    def _ask(self, do: str, wait: float = CALL_S, **kw) -> Any:
        own = self.app.settings.get(self.id) if self.id in _SECTIONS else {}
        if do in ("command", "intent", "tool"):
            self.box.used()
        return self.box.call(do, wait, of=self.id, settings=own if isinstance(own, dict) else {}, **kw)

    def commands(self) -> list[Command]:
        def one(c: dict) -> Command:
            run = lambda m, arg: self._ask("command", name=c["name"], arg=arg, text=m.text, via=m.via)  # noqa: E731
            return Command(c["name"], str(c.get("help") or "")[:160], usage=str(c.get("usage") or "")[:80], handler=run)

        return [one(c) for c in self.spec.get("commands") or []]

    def intents(self) -> list[Intent]:
        def one(i: dict) -> Intent:
            words = {w for x in i.get("examples") or [] for w in _words(x)}

            def match(text: str) -> dict | None:
                if not words & _words(text):  # nothing in it sounds like this: the box needn't wake up
                    return None
                got = self._ask("match", MATCH_S, name=i["name"], text=text)
                return got if isinstance(got, dict) else None

            return Intent(i["name"], str(i.get("description") or "")[:200], match,
                          lambda m, s: self._ask("intent", name=i["name"], text=m.text, via=m.via, slots=s),
                          examples=tuple(str(x)[:120] for x in (i.get("examples") or [])[:5]))  # fmt: skip

        return [one(i) for i in self.spec.get("intents") or [] if i.get("examples")]

    def agent_tools(self) -> list[Tool]:
        def one(t: dict) -> Tool:
            return Tool(t["name"], str(t.get("description") or "")[:600], params=t.get("params") or {},
                        required=tuple(t.get("required") or ()), writes=bool(t.get("writes")),
                        hint=str(t.get("hint") or "")[:200],
                        run=lambda a: self._ask("tool", name=t["name"], args=a))  # fmt: skip

        return [one(t) for t in self.spec.get("tools") or []]

    def start(self) -> None:
        for j in self.spec.get("jobs") or []:
            self.every(j["name"], j["spec"], functools.partial(self._job, j["name"]), thread=True)

    def _job(self, name: str, _payload: dict | None = None) -> None:
        try:
            self._ask("job", name=name)
        except BoxError as e:
            self.box.failed(name, e)


_SECTIONS: set[str] = set()  # settings sections that are a boxed plugin's own


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[^\W\d_]{3,}", str(text).lower()) if w not in NOT_WORDS}


def checked(spec: Any) -> list[dict]:
    """What the box said it offers, kept only where it has the shape it should: it's the plugin's own word."""
    out = []
    for f in spec if isinstance(spec, list) else []:
        if not isinstance(f, dict) or not re.fullmatch(r"[a-z][a-z0-9_]{1,39}", str(f.get("id") or "")):
            continue
        named = lambda x: isinstance(x, dict) and re.fullmatch(r"[\w.:-]{1,60}", str(x.get("name")))  # noqa: E731
        rows = {k: [x for x in f.get(k) or [] if named(x)] for k in ("commands", "intents", "tools", "jobs")}
        rows["tools"] = [t for t in rows["tools"] if isinstance(t.get("params") or {}, dict)]
        d = f.get("defaults")
        out.append({**f, **rows, "defaults": d if isinstance(d, dict) else {}})
    return out


def _known(app: App, box: Box, digest: str) -> list[dict]:
    """What it offers: asked of it once for these files, then kept (outside the box), so a start wakes nothing up."""
    from kurooto import __version__
    from kurooto.core.state import jload, jsave

    f = box.top / "offers.json"
    kept = jload(f, {})
    key = f"{__version__} {digest}"
    if isinstance(kept, dict) and kept.get("key") == key:
        return checked(kept.get("features"))
    got = box.call("hello", 60)
    if got.get("problems"):
        raise BoxError("; ".join(map(str, got["problems"]))[:400])
    jsave(f, {"key": key, "features": got.get("features")})
    return checked(got.get("features"))


def boxes(app: App) -> dict[str, Box]:
    return app.__dict__.setdefault("_boxes", {})


def load(app: App, rec: dict, folder: Path) -> list[str]:
    """A boxed add-on's stand-ins, in Kurooto's feature list (core/overlay.py load_linked). Never runs its code here."""
    from kurooto.core import overlay

    name, man = rec["name"], rec.get("manifest") or {}
    if not works():
        raise BoxError("it only runs in a sandbox, and bubblewrap doesn't work here any more")
    box = Box(app, name, folder, str(man.get("title") or name))
    feats = _known(app, box, str(rec.get("digest") or ""))
    boxes(app)[name] = box
    out = []
    for f in feats:
        mid = f["id"]
        if mid in app.modules or mid not in (man.get("features") or []):
            overlay._fail(app, f"{name}: {mid}", ValueError(f"the feature {mid!r} is taken, or isn't on its card"))
            continue
        if mid in _SECTIONS or not config.defaults(mid):  # never over a section of Kurooto's own
            _SECTIONS.add(mid)
            config.register_defaults(mid, f["defaults"])
        m = Boxed(app, box, f)
        overlay.guard(app, m)
        overlay.held(app, m, man)
        app.modules[mid] = m
        out.append(mid)
    return out


def stop_all(app: App) -> None:
    have = app.__dict__.get("_boxes") or {}
    for b in list(have.values()):
        b.stop()
    have.clear()


def trial(app: App, folder: Path, say: str = "") -> tuple[list[str], str]:
    """Start it as it will run, with an empty home of its own, and send your example: (what's wrong, its answer)."""
    import tempfile

    base = Path(app.paths.state) / "builds-try"
    base.mkdir(parents=True, exist_ok=True)
    top = Path(tempfile.mkdtemp(dir=base))
    box = Box(app, "trial", folder, home=top / "home")
    box._says = lambda text: None  # type: ignore[method-assign]
    try:
        got = box.call("hello", 60)
        bad = [str(x) for x in got.get("problems") or []]
        feats = checked(got.get("features"))
        if not feats and not bad:
            bad.append("none of its features came up")
        for i in (i for f in feats for i in f["intents"] if not i.get("examples")):
            bad.append(f"the intent {i['name']} needs examples: only a message sharing a word with one reaches it")
        reply = ""
        cmd, _, arg = say.strip().partition(" ")
        f = next((f for f in feats for c in f["commands"] if cmd == "/" + c["name"]), None)
        if f is not None and not bad:
            reply = str(box.call("command", of=f["id"], name=cmd[1:], arg=arg, text=say) or "")
        for f in feats if not bad else []:
            for j in f["jobs"]:
                box.call("job", of=f["id"], name=j["name"])
        return bad, reply
    except BoxError as e:
        return [str(e)], ""
    finally:
        box.stop()
        shutil.rmtree(top, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(serve())
