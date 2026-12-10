"""The MCP hub (0.10.3, mcp.on): add an MCP server once, and every AI you use gets its tools through Kurooto.

    mcp.servers     name -> {"command": ["npx", "-y", "some-server"], "env": {...}}   a program on this computer (stdio)
                    name -> {"url": "https://example.org/mcp", "headers": {...}}       a server on the web (HTTP)
                    plus "on" (default true) and "read_only" (default false)
    secrets         an env or header value "secret:<name>" is read from Kurooto's secrets store (`kurooto hub key`),
                    so a token is never in settings.json, a log or a prompt

Who gets the tools: every AI request (core/tools.py agent_tools): API brains in Kurooto's own tool loop, and agent
programs (agy, Claude Code) through Kurooto's own MCP server, which serves the same list. A tool is named
"<server>__<tool>". Guests never get them (core/guest.py). Calls get only tools that just read, with
calls.read_agent_tools.

Never without a tap: a call to a tool of a server that isn't read-only, unless the server marks that tool read-only
(annotations.readOnlyHint), is the guarded action mcp.call (core/tap.py): outside a live call it waits for your
Approve. Adding or removing a server is typed by you (/mcp, `kurooto hub`).

Speed: a request never waits for a server to start. The tool list is kept from the last time the server was asked
(<state>/mcp/<name>.json: `/mcp test`, adding it, and once at start), and a server's program starts the first time
one of its tools is used, then stays running (MCP_IDLE_S without a call ends it).

What leaves: a tool's arguments go to that server: a program here (which may go online by itself: counted as handed to
it, core/egress.py) or the address you gave (own=True). Nothing else of yours goes to it."""

from __future__ import annotations

import json
import os
import re
import subprocess
import threading
import time
import urllib.request
from pathlib import Path
from typing import TYPE_CHECKING

from kurooto.core import egress
from kurooto.core.config import register_defaults
from kurooto.core.state import jload, jsave
from kurooto.modules.calls.tools import Tool

if TYPE_CHECKING:
    from kurooto.app import App

register_defaults(
    "mcp",
    {
        "on": True,  # (0.10.3) the MCP hub: tools from the MCP servers you add (mcp.servers) go to every AI
        "servers": {},  # name -> {"command": [...], "env": {}} or {"url": "...", "headers": {}}; "on", "read_only"
        "timeout_s": 60,  # a tool call waits this long for its server
    },
)

PROTOCOL = "2025-06-18"
NAME = re.compile(r"[a-z][a-z0-9_-]{0,23}")  # a server's name
TOOL_MAX = 64  # characters of a tool's full name (what the AI services take)
RESULT_MAX = 20000
IDLE_S = 30 * 60  # a server program with no call for this long is ended
START_S = 90.0  # a server program gets this long to answer `initialize` (npx may download it first)
LIST_S = 30.0
TOOLS_MAX = 80  # tools taken from one server at most


def on(app: App) -> bool:
    return app.settings.get("mcp.on") is not False


def servers(app: App) -> dict[str, dict]:
    raw = app.settings.get("mcp.servers") or {}
    return (
        {str(k): v for k, v in raw.items() if isinstance(v, dict) and NAME.fullmatch(str(k))}
        if isinstance(raw, dict)
        else {}
    )


def _dir(app: App) -> Path:
    return app.paths.state / "mcp"


def _resolve(app: App, values: dict) -> dict[str, str]:
    """An env or headers dict with "secret:<name>" values read from the secrets store ("" when missing)."""
    out = {}
    for k, v in (values or {}).items():
        v = str(v)
        out[str(k)] = (app.secrets.get(v[7:]) or "") if v.startswith("secret:") else v
    return out


class McpError(Exception):
    pass


# ------------------------------------------------------------------------------------------------- one server
class Server:
    """One MCP server: a program spoken to over stdin/stdout (JSON-RPC, one message a line) or an HTTP address
    (streamable HTTP: a POST per message, the answer as JSON or as server-sent events)."""

    def __init__(self, app: App, name: str, conf: dict):
        self.app, self.name, self.conf = app, name, conf
        self.proc: subprocess.Popen | None = None
        self.lock = threading.Lock()
        self.cv = threading.Condition()
        self.answers: dict[int, dict] = {}
        self.n = 0
        self.session = ""  # an HTTP server's Mcp-Session-Id
        self.ready = False
        self.used = time.time()

    # ---- transport
    def _start(self) -> None:
        cmd = self.conf.get("command")
        if not isinstance(cmd, list) or not cmd or not all(isinstance(x, str) for x in cmd):
            raise McpError("its command isn't a list of words")
        env = {**os.environ, **_resolve(self.app, self.conf.get("env") or {})}
        log = _dir(self.app) / f"{self.name}.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        err = open(log, "ab")  # noqa: SIM115 (kept open for the program's life)
        try:
            self.proc = subprocess.Popen(  # noqa: S603 (a program you added yourself)
                cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err, env=env, cwd=str(_dir(self.app)),
                bufsize=0, start_new_session=True,
            )  # fmt: skip
        except OSError as e:
            raise McpError(f"couldn't start {cmd[0]}: {e.strerror or e}") from None
        finally:
            err.close()
        egress.handed(Path(cmd[0]).name, f"MCP {self.name}")
        threading.Thread(target=self._read, name=f"mcp-{self.name}", daemon=True).start()

    def _read(self) -> None:
        proc = self.proc
        assert proc is not None and proc.stdout is not None
        for raw in proc.stdout:
            try:
                msg = json.loads(raw.decode("utf-8", "replace"))
            except ValueError:
                continue
            if isinstance(msg, dict) and "id" in msg and ("result" in msg or "error" in msg):
                with self.cv:
                    self.answers[int(msg["id"]) if str(msg["id"]).isdigit() else -1] = msg
                    self.cv.notify_all()
        with self.cv:
            self.cv.notify_all()

    def _send_stdio(self, msg: dict, wait: float) -> dict | None:
        if self.proc is None or self.proc.poll() is not None:
            self.ready = False
            self._start()
        assert self.proc is not None and self.proc.stdin is not None
        try:
            self.proc.stdin.write((json.dumps(msg) + "\n").encode())
            self.proc.stdin.flush()
        except OSError as e:
            raise McpError(f"its program stopped ({e})") from None
        if "id" not in msg:
            return None
        end = time.monotonic() + wait
        with self.cv:
            while msg["id"] not in self.answers:
                left = end - time.monotonic()
                if left <= 0 or self.proc.poll() is not None:
                    raise McpError("no answer in time" if left <= 0 else "its program ended")
                self.cv.wait(min(left, 1.0))
            return self.answers.pop(msg["id"])

    def _send_http(self, msg: dict, wait: float) -> dict | None:
        url = str(self.conf.get("url") or "")
        if not url.startswith(("https://", "http://127.0.0.1", "http://localhost")):
            raise McpError("its address must be https (or this computer)")
        head = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
                **_resolve(self.app, self.conf.get("headers") or {})}  # fmt: skip
        if self.session:
            head["Mcp-Session-Id"] = self.session
        req = urllib.request.Request(url, json.dumps(msg).encode(), head, method="POST")  # noqa: S310
        try:
            with egress.urlopen(req, f"MCP {self.name}", timeout=wait, own=True) as r:
                self.session = r.headers.get("Mcp-Session-Id") or self.session
                body = r.read().decode("utf-8", "replace")
                kind = r.headers.get("Content-Type") or ""
        except Exception as e:
            raise McpError(f"couldn't reach it: {type(e).__name__}: {str(e)[:120]}") from None
        if "id" not in msg:
            return None
        found = []
        if "text/event-stream" in kind:
            for ln in body.splitlines():
                if ln.startswith("data:"):
                    try:
                        found.append(json.loads(ln[5:].strip()))
                    except ValueError:
                        pass
        elif body.strip():
            try:
                got = json.loads(body)
                found = got if isinstance(got, list) else [got]
            except ValueError:
                raise McpError("its answer wasn't JSON") from None
        for m in found:
            if isinstance(m, dict) and m.get("id") == msg["id"]:
                return m
        raise McpError("its answer had no result")

    def request(self, method: str, params: dict | None = None, wait: float = 60.0) -> dict:
        with self.lock:
            self.n += 1
            msg = {"jsonrpc": "2.0", "id": self.n, "method": method, "params": params or {}}
            send = self._send_http if self.conf.get("url") else self._send_stdio
            if not self.ready and method != "initialize":
                self._init(send)
            got = send(msg, wait) or {}
            self.used = time.time()
        if "error" in got:
            e = got["error"] if isinstance(got["error"], dict) else {}
            raise McpError(str(e.get("message") or "an error")[:300])
        return got.get("result") or {}

    def _init(self, send) -> None:
        self.n += 1
        got = send({"jsonrpc": "2.0", "id": self.n, "method": "initialize", "params": {
            "protocolVersion": PROTOCOL, "capabilities": {},
            "clientInfo": {"name": "kurooto", "version": _version()}}}, START_S) or {}  # fmt: skip
        if "error" in got:
            raise McpError(f"it refused to start: {str((got['error'] or {}).get('message'))[:200]}")
        send({"jsonrpc": "2.0", "method": "notifications/initialized"}, 5.0)
        self.ready = True

    def list_tools(self) -> list[dict]:
        out, cursor = [], None
        for _ in range(10):
            r = self.request("tools/list", {"cursor": cursor} if cursor else {}, LIST_S)
            out += [t for t in r.get("tools") or [] if isinstance(t, dict) and t.get("name")]
            cursor = r.get("nextCursor")
            if not cursor or len(out) >= TOOLS_MAX:
                break
        return out[:TOOLS_MAX]

    def call(self, tool: str, args: dict, wait: float) -> str:
        r = self.request("tools/call", {"name": tool, "arguments": args}, wait)
        parts = []
        for c in r.get("content") or []:
            if isinstance(c, dict) and c.get("type") == "text":
                parts.append(str(c.get("text") or ""))
            elif isinstance(c, dict):
                parts.append(f"[{c.get('type', 'content')} left out]")
        if r.get("structuredContent") is not None and not parts:
            parts.append(json.dumps(r["structuredContent"], ensure_ascii=False))
        text = "\n".join(parts).strip() or "(no text)"
        return ("Error from the tool: " if r.get("isError") else "") + text[:RESULT_MAX]

    def stop(self) -> None:
        p, self.proc, self.ready = self.proc, None, False
        if p is not None and p.poll() is None:
            p.terminate()  # its own PID only (and its group: it was started in a session of its own)
            try:
                p.wait(5)
            except subprocess.TimeoutExpired:
                p.kill()


def _version() -> str:
    try:
        from kurooto import __version__

        return str(__version__)
    except Exception:
        return "0"


# ---------------------------------------------------------------------------------------------- the hub
_hubs: dict[int, dict[str, Server]] = {}
_hub_lock = threading.Lock()


def server(app: App, name: str) -> Server | None:
    conf = servers(app).get(name)
    if conf is None:
        return None
    with _hub_lock:
        live = _hubs.setdefault(id(app), {})
        s = live.get(name)
        if s is None or s.conf != conf:
            if s is not None:
                s.stop()
            s = live[name] = Server(app, name, conf)
        return s


def stop_all(app: App) -> None:
    with _hub_lock:
        for s in _hubs.pop(id(app), {}).values():
            s.stop()


def idle(app: App) -> int:
    """End server programs with no call for IDLE_S (the scheduler, every 10 minutes). How many."""
    n = 0
    for s in list(_hubs.get(id(app), {}).values()):
        if s.proc is not None and time.time() - s.used > IDLE_S:
            s.stop()
            n += 1
    return n


def _cache(app: App, name: str) -> Path:
    return _dir(app) / f"{name}.json"


def refresh(app: App, name: str) -> tuple[bool, str]:
    """Ask a server for its tools now and keep the list. (ok, what to say)."""
    s = server(app, name)
    if s is None:
        return False, f"There's no MCP server {name}."
    try:
        tools = s.list_tools()
    except McpError as e:
        jsave(_cache(app, name), {**(jload(_cache(app, name), {}) or {}), "error": str(e), "at": time.time()})
        return False, f"{name}: {e}"
    jsave(_cache(app, name), {"tools": tools, "at": time.time(), "error": ""})
    app.events.emit("mcp_listed", server=name, tools=len(tools))
    return True, f"{name}: {len(tools)} tools" + (f" ({', '.join(t['name'] for t in tools[:8])}…)" if tools else "")


def refresh_all(app: App) -> None:
    for name, conf in servers(app).items():
        if conf.get("on", True) is not False:
            refresh(app, name)


def tool_name(server_name: str, tool: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "_", f"{server_name}__{tool}")[:TOOL_MAX]


def _schema(t: dict) -> tuple[dict, tuple[str, ...]]:
    s = t.get("inputSchema") if isinstance(t.get("inputSchema"), dict) else {}
    props = s.get("properties") if isinstance(s.get("properties"), dict) else {}
    req = tuple(str(x) for x in s.get("required") or [] if str(x) in props)
    return {str(k): (v if isinstance(v, dict) else {"type": "string"}) for k, v in props.items()}, req


def read_only(conf: dict, t: dict) -> bool:
    ann = t.get("annotations") if isinstance(t.get("annotations"), dict) else {}
    return bool(conf.get("read_only")) or ann.get("readOnlyHint") is True


def tools(app: App) -> list[Tool]:
    """Every tool of every server that's on, from the kept lists (no server is started here)."""
    if not on(app):
        return []
    out: list[Tool] = []
    wait = float(app.settings.get("mcp.timeout_s") or 60)
    for name, conf in servers(app).items():
        if conf.get("on", True) is False:
            continue
        for t in (jload(_cache(app, name), {}) or {}).get("tools") or []:
            props, req = _schema(t)
            ro = read_only(conf, t)

            def run(a: dict, _n=name, _t=str(t["name"])) -> str:
                s = server(app, _n)
                if s is None:
                    return f"The MCP server {_n} was removed."
                try:
                    app.events.emit("mcp_call", server=_n)
                    return s.call(_t, a, wait)
                except McpError as e:
                    return f"The MCP server {_n} failed: {e}"

            desc = str(t.get("description") or t.get("title") or t["name"])[:900]
            out.append(Tool(
                tool_name(name, str(t["name"])), f"[{name}, an MCP server] {desc}", run, props, req,
                writes=not ro, guarded="" if ro else "mcp.call",
            ))  # fmt: skip
    return out


# ------------------------------------------------------------------------------------------ adding, removing
def add(app: App, name: str, target: list[str]) -> tuple[bool, str]:
    """/mcp add <name> <command ...> | <https address>: kept in mcp.servers, then asked for its tools."""
    name = name.strip().lower()
    if not NAME.fullmatch(name):
        return False, "A server's name is a lowercase word (letters, digits, - and _; up to 24)."
    if not target:
        return False, "Give its command (npx -y some-server) or its https address."
    conf: dict = {"url": target[0]} if target[0].startswith(("https://", "http://")) else {"command": target}
    if "url" in conf and not conf["url"].startswith(("https://", "http://127.0.0.1", "http://localhost")):
        return False, "A web address must start with https:// (or be on this computer)."
    all_ = dict(app.settings.get("mcp.servers") or {})
    all_[name] = {**(all_.get(name) or {}), **conf, "on": True}
    app.settings.set("mcp.servers", all_)
    ok, said = refresh(app, name)
    return True, f"Added the MCP server {name}. " + (
        said if ok else f"It didn't answer yet ({said}); /mcp test {name}."
    )


def remove(app: App, name: str) -> tuple[bool, str]:
    all_ = dict(app.settings.get("mcp.servers") or {})
    if name not in all_:
        return False, f"There's no MCP server {name}."
    s = _hubs.get(id(app), {}).pop(name, None)
    if s is not None:
        s.stop()
    del all_[name]
    app.settings.set("mcp.servers", all_)
    _cache(app, name).unlink(missing_ok=True)
    return (
        True,
        f"Removed the MCP server {name} (its tools are gone; its secrets stay in the store until you remove them).",
    )


def set_flag(app: App, name: str, key: str, value: bool) -> tuple[bool, str]:
    all_ = dict(app.settings.get("mcp.servers") or {})
    if name not in all_:
        return False, f"There's no MCP server {name}."
    all_[name] = {**all_[name], key: value}
    app.settings.set("mcp.servers", all_)
    what = {"on": ("on", "off"), "read_only": ("read-only: its tools run without asking", "asks before each tool")}[key]
    return True, f"{name}: {what[0] if value else what[1]}."


def start(app: App) -> None:
    """At start: each server's tool list asked once in the background, and idle server programs ended every 10
    minutes."""
    if on(app) and servers(app):
        threading.Thread(target=refresh_all, args=(app,), name="mcp-refresh", daemon=True).start()
    app.scheduler.action("mcp.idle", lambda p: idle(app))
    app.scheduler.every("core:mcp_idle", "every 10m", "mcp.idle", None)


def listing(app: App) -> str:
    rows = servers(app)
    if not on(app):
        return "The MCP hub is off (Settings: mcp.on)."
    if not rows:
        return ("No MCP servers yet. Add one: /mcp add <name> <command> (e.g. /mcp add files npx -y "
                "@modelcontextprotocol/server-filesystem ~/Documents) or /mcp add <name> https://…")  # fmt: skip
    out = ["MCP servers (their tools go to every AI; ones that change things ask first):"]
    for name, conf in rows.items():
        c = jload(_cache(app, name), {}) or {}
        n = len(c.get("tools") or [])
        how = conf.get("url") or " ".join(conf.get("command") or [])
        state = (
            "off"
            if conf.get("on", True) is False
            else (f"{n} tools" + (f", last error: {c['error']}" if c.get("error") else ""))
        )
        out.append(f"- {name}: {how[:60]} ({state}{', read-only' if conf.get('read_only') else ''})")
    return "\n".join(out)


def command(app: App, arg: str) -> str:
    """/mcp [list | add <name> <command|url> | remove <name> | test <name> | on|off <name> | read-only <name> on|off]"""
    words = arg.split()
    if not words or words[0] == "list":
        return listing(app)
    if not on(app):
        return "The MCP hub is off (Settings: mcp.on)."
    verb, rest = words[0].lower(), words[1:]
    if verb == "add" and rest:
        return add(app, rest[0], rest[1:])[1]
    if verb == "remove" and rest:
        return remove(app, rest[0])[1]
    if verb == "test" and rest:
        return refresh(app, rest[0])[1]
    if verb in ("on", "off") and rest:
        return set_flag(app, rest[0], "on", verb == "on")[1]
    if verb in ("read-only", "readonly") and len(rest) == 2:
        return set_flag(app, rest[0], "read_only", rest[1].lower() == "on")[1]
    return (
        "Use: /mcp, /mcp add <name> <command | https address>, /mcp test|remove|on|off <name>, "
        "/mcp read-only <name> on|off"
    )
