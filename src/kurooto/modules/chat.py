"""Chat: anything you type that isn't a command or an instant request goes to the AI you picked, and the answer
comes back as a reply. Start a message with "high:" (or "low:") to choose how hard it thinks.

The conversation's context: Telegram and the phone app's chat with Kurooto itself ("main") share one history
(chat/history.json) of which the last 6 turns from the last 2 hours go with each request. Each other chat in the phone
app (a session, 0.8.10: calls/sessions.py) has its own history (chat/sessions/<id>.json) that carries over for as long
as the chat lives, like an AI web app: its latest turns, up to SESSION_CHARS, go with each request. A reply in the app
brings the quoted message along (Incoming.quote), and a file sent in a session is named in that session's context.

How it came (0.9.0, chat.context_line): every turn ends with one "[How it came]" line in coarse words, as spoken ones
did since 0.8.17: typed on Telegram, in the phone app or on this computer; on a phone call now; and, from Face
presence, that they stepped away from the desk and since when. Never a place: Brain's phone places go in only with
chat.context_places (off). Spoken turns keep their line, plus (face.greet.tell_ai) the greeting Kurooto
had just said when they answer it. With Brain's "Why this?" on (mind.why.to_ai), a turn that asks why also gets the
plain reasons for its last few messages that came by themselves (mind/records.py), never a sense, a mood or a tone."""

from __future__ import annotations

import datetime as dt
import json
import re
import time
import uuid
from pathlib import Path

from kurooto import providers
from kurooto.core.config import register_defaults
from kurooto.core.state import jload, jsave
from kurooto.modules.base import Command, Incoming, Module

register_defaults(
    "chat",
    {
        "context_line": True,  # (0.9.0) each turn tells your AI how it came, in plain words (typed where, a call, away)
        # (0.9.0) and your phone's last saved place (Brain's phone senses), off until you say so
        "context_places": False,
        # (0.10.0) pick the AI per chat (the dashboard's chat header, op session.brain) and per message with @claude ...
        "pick_brain": True,
        "commands_see": True,  # (0.12.1) /plan, /loop, /agents, /compete, /ring start with what was said in the chat
        "deep": True,  # (0.10.0) /deep <question>: a cited research report from an AI program that searches the web
        "deep_note": True,  # (0.10.0) ...also kept as a note in your inbox
        "deep_cards": True,
        # (0.10.1) a chat carried elsewhere: /chat use <name> on Telegram, "call me about this" on the dashboard; its
        # turns come back into the chat
        "handoff": True,  # (0.10.1) "Make flashcards" under a /deep report's note (needs Quiz)
        # (0.10.3) turns that no longer fit a long chat's request are kept as a summary of it (core/compact.py)
        "compact": True,
        # (0.10.3) a web_search tool for every AI: Google Search through your Gemini key (core/websearch.py); off: a new
        # kind of request, and it uses the key's free limit
        "web_search": False,
        "fresh": True,  # (0.12.1) chats with none of your notes, memory or profile (the Fresh chat button, /fresh)
        "web_search_model": "gemini-flash-latest",  # (0.10.3) the Gemini model that searches
    },
)
# (0.10.0, chat.pick_brain) "@claude what's ..." at the start of a message: that AI answers this one message. Names
# people type -> the brain ids Kurooto offers (providers.choices: an extra Claude account by its own id too)
MENTIONS = {"claude": "claude", "cc": "claude", "gemini": "gemini", "agy": "agy", "antigravity": "agy",
            "ollama": "ollama", "local": "ollama", "custom": "custom"}  # fmt: skip
MODEL_MENTIONS = ("opus", "sonnet", "haiku")  # (0.10.4) "@opus ...": Claude Code, with that model, for this message
MENTION = re.compile(r"^@([a-z][\w-]{0,30})\b[:,]?\s*", re.I)

SHARED_S = 2 * 3600  # files shared from the phone this recently are mentioned to the AI when you talk of a file
SESSION_KEEP = 80  # turns kept per phone app chat (session); (0.10.3) older ones live on in its summary
SESSION_CHARS = 16000  # of them, the latest that fit in this many characters go with each request
JOBS_KEEP = 200  # which session each recent request was asked in (its answer becomes that session's turn)
MAIN = "main"
SHARED_NOTE = "\n\n[Shared from their phone lately"
KEPT = "[Kept for when you next talk]"  # (0.11.0, alive.events) left out of the chat history like HOW
ALIVE_MARKS = (KEPT, "[What you two were last on", "[What you've been thinking about")
HOW = "[How it came] "  # (0.9.0) the context line chat.ask puts last; chat history leaves it out
WHY_ASKED = re.compile(r"\bwhy\b", re.I)  # (mind.why.to_ai) a turn that asks why gets the records' reasons
WHY_ROWS = 3  # ...the last this many messages it started by itself
WHY_S = 24 * 3600  # ...from the last day
REFERS = re.compile(r"\b(files?|pdfs?|photos?|pictures?|images?|docs?|documents?|screenshots?|attachments?|sent|shared|"
                    r"uploaded)\b", re.I)  # fmt: skip


DEEP_THEN = "chat.deep"  # (0.10.0) the follow-up that keeps a /deep report as a note
DEEP_PROMPT = (
    "Deep research. The question: {q}\n\n"
    "Work in steps. First list the sub-questions it needs. Search the web for each, using several sources and "
    "preferring primary ones (papers, official documentation, data), and read them rather than trusting snippets. "
    "Cross-check claims that matter between sources. Then write the report: a summary of three lines at most, then "
    "short sections, every factual claim cited as [n], and at the end a numbered Sources list with each full URL. "
    "Say plainly what's uncertain, disputed or not found. Never invent a source."
)
TG_IDLE_S = 2 * 3600  # (0.10.1, /chat use) Telegram carries on an app chat until this long without a message
HANDOFF_CALL_S = 15 * 60  # a call about a chat starts from it if it rings within this long
CALL_TURNS, CALL_CHARS = 6, 3000  # ...from its last turns, at most this much
CARDS_THEN = "chat.deep_cards"  # (0.10.1) the follow-up that turns the flashcards' answer into quiz cards
CARDS_SOURCE = 12000  # characters of the report the flashcards are made from
CARDS_PROMPT = (
    "Make 6 to 12 flashcards from this research report, for spaced repetition: one fact, definition, result or "
    "distinction each, the question answerable in a few lines. Output only lines of JSON, one per card, exactly "
    '{{"q": "the question", "a": "the answer"}}, and nothing else.\n\nThe report:\n{report}'
)
DEEP_NO_WEB = (
    "\n\nYou may have no web search here. If you can't search, say so at the top, answer from what you know, and "
    "mark which claims need checking; give no URLs you didn't read."
)


def _ready(brain) -> bool:
    """An AI that's set up and answers now (a check that fails counts as no)."""
    try:
        return brain is not None and bool(brain.available()[0])
    except Exception:
        return False


class Chat(Module):
    id = "chat"
    title = "Chat with your AI"
    description = "Ask anything in plain words; the AI you picked answers, with your notes at hand."
    privacy = "What you ask, and notes it needs to read, go to the AI service you picked."

    def __init__(self, app):
        super().__init__(app)
        self.dir = app.paths.state / "chat"
        jobs = getattr(app, "jobs", None)
        if jobs is not None and hasattr(jobs, "then_actions"):  # (0.10.0, chat.deep) the report kept as a note
            jobs.then_actions[DEEP_THEN] = self._deep_saved
            jobs.then_actions[CARDS_THEN] = self._deep_cards
            from kurooto.core import projectspace

            # (0.10.2, projects.memory.suggest) lines worth keeping from a project chat gone quiet
            jobs.then_actions[projectspace.SUGGEST_THEN] = lambda j, r, p: projectspace.suggested(app, j, r, p)
            from kurooto.core import compact

            jobs.then_actions[compact.THEN] = lambda j, r, p: compact.compacted(app, j, r, p)  # (0.10.3) chat.compact
        self.mine: set[str] = set()  # the requests chat sent: only their answers become the conversation
        self.turns: dict[str, str] = {}  # (0.8.17) request -> its conversation ("main" or a session's id)

    def start(self):
        # (0.10.2, projects.memory.suggest) project chats gone quiet: lines worth keeping (core/projectspace.py)
        self.every("project_keep", "every 5m", lambda p: self._project_keep(), thread=True)

    def _project_keep(self) -> int:
        from kurooto.core import projectspace

        return projectspace.suggest_now(self.app) if projectspace.suggest_on(self.app) else 0

    def owns(self, jid: str) -> bool:
        return jid in self.mine

    def conversation(self, jid: str) -> str:
        """(0.8.17) The conversation a request of chat's is a turn of ("main", or a phone app chat's id); "" for one
        on its own (the terminal's, another feature's). An AI may keep a program running for it
        (brain.claude.session)."""
        return self.turns.get(jid, "")

    # ------------------------------------------------------------------------------ sessions (0.8.10)
    def session_file(self, sid: str):
        return self.dir / ("fresh" if self.is_fresh(sid) else "sessions") / f"{sid}.json"

    def is_fresh(self, sid: str) -> bool:
        """(0.12.1, chat.fresh) Its turns are kept apart from the other chats', where nothing learns from them."""
        calls = self.app.modules.get("calls")
        return bool(sid) and calls is not None and hasattr(calls, "sessions") and calls.sessions.fresh(sid)

    def _jobs_file(self):
        return self.dir / "session-jobs.json"

    def _job_session(self, jid: str, sid: str | None = None) -> str:
        """Which session a request was asked in (set with sid; read without). Kept on disk: an answer can come
        after a restart."""
        f = self._jobs_file()
        rows = jload(f, {}) or {}
        if sid is None:
            return str(rows.get(jid) or "")
        rows[jid] = sid
        jsave(f, dict(list(rows.items())[-JOBS_KEEP:]))
        return sid

    def _vias_file(self):
        return self.dir / "job-via.json"

    def job_via(self, jid: str, via: str | None = None) -> tuple[str, str]:
        """(0.9.0) Where a request was asked (Incoming.via: telegram, app, terminal, voice, ...) and its phone app chat:
        set with via, read without. Ids and words of a few letters only, for the AI jobs tab (core/jobs.py:source)."""
        f = self._vias_file()
        rows = jload(f, {}) or {}
        if via is not None:
            rows[jid] = via
            jsave(f, dict(list(rows.items())[-JOBS_KEEP:]))
        return str(rows.get(jid) or ""), self._job_session(jid)

    def _scope_file(self):
        return self.dir / "job-scope.json"

    def job_scope(self, jid: str) -> str:
        """(0.10.0) The project a request was made in because the main chat was scoped to it (/project use), or "": its
        answer ends with "(project: <name>)". Kept on disk like the session: an answer can come after a restart."""
        return str((jload(self._scope_file(), {}) or {}).get(jid) or "")

    def _project_of(self, msg: Incoming, sid: str) -> tuple[str, bool]:
        """(0.10.0, projects.chat.on) The project this message is made in: a phone app or dashboard chat's own project
        (calls/sessions.py), or for Telegram and the app's main chat the one /project use scoped it to (until
        /project use none, or 2 hours without a message). (slug, scoped by /project use); ("", False) for none. Never a
        spoken turn, the terminal or the Desk chat."""
        from kurooto.core import projectspace as ps

        if not ps.on(self.app) or msg.via in ("voice", "terminal", "setup"):
            return "", False
        if sid:
            calls = self.app.modules.get("calls")
            row = calls.sessions.get(sid) if calls is not None and hasattr(calls, "sessions") else None
            slug = str((row or {}).get("project") or "")
            return (slug, False) if slug and slug in ps.projects(self.app) else ("", False)
        slug = ps.scope(self.app)
        if slug:
            ps.touch_scope(self.app)
        return slug, bool(slug)

    def forget_session(self, sid: str) -> None:
        """A phone app chat was deleted: its context goes too."""
        if sid and sid != MAIN:
            for d in ("sessions", "fresh"):  # its row is gone by now
                (self.dir / d / f"{sid}.json").unlink(missing_ok=True)
            from kurooto.core import compact

            compact.forget(self, sid)

    def own(self, jid: str) -> None:
        """A request made for you elsewhere (a file shared from the phone) becomes part of the conversation."""
        self.mine = {*list(self.mine)[-50:], jid}

    @property
    def history_file(self):
        return self.dir / "history.json"

    def ready(self):
        main = self.app.settings.get("brain.main")
        if not main:
            return False, "pick an AI model first"
        brain = providers.build(self.app, main)
        ok, why = brain.available() if brain else (False, "unknown brain")
        return (True, "") if ok else (False, f"{providers.label(main, main)}: {why}")

    def pick(self, msg: Incoming, sid: str) -> tuple[str | None, str]:
        """(0.10.0, chat.pick_brain) Which AI answers this message and how hard it thinks: an @name at its start (taken
        off the message) wins, then the chat's own choice (calls/sessions.py), else (None, "auto"): your main AI and
        effort decided as before."""
        if self.setting("pick_brain") is False:
            return None, "auto"
        m = MENTION.match(msg.text or "")
        if m:
            name = m.group(1).lower()
            offered = providers.choices(self.app)
            model = name if name in MODEL_MENTIONS else ""
            bid = MENTIONS.get(name) or ("claude" if model else "") or (name if name in offered else "")
            if bid and bid in offered:
                msg.text = msg.text[m.end() :]
                msg.model = model
                return bid, "auto"
        if sid:
            calls = self.app.modules.get("calls")
            row = calls.sessions.get(sid) if calls is not None and hasattr(calls, "sessions") else None
            if row:
                return (str(row.get("brain") or "") or None), (str(row.get("effort") or "") or "auto")
        return None, "auto"

    def model_of(self, sid: str, brain: str | None) -> str:
        """(0.10.1) The chat's model of its AI (calls/sessions.py set_brain), when that AI is the one answering."""
        if not sid or not brain or self.setting("pick_brain") is False:
            return ""
        calls = self.app.modules.get("calls")
        row = calls.sessions.get(sid) if calls is not None and hasattr(calls, "sessions") else None
        return str((row or {}).get("model") or "") if row and str(row.get("brain") or "") == brain else ""

    # ---------------------------------------------------------------------- hand-off (0.10.1, chat.handoff)
    def _tg_file(self):
        return self.dir / "telegram-chat.json"

    def tg_chat(self) -> str:
        """The app chat Telegram continues (/chat use), or "" (Kurooto's own, shared with the app's main chat). It ends
        TG_IDLE_S after the last message there, or with /chat use none."""
        if self.setting("handoff") is False:
            return ""
        st = jload(self._tg_file(), {}) or {}
        sid = str(st.get("sid") or "")
        calls = self.app.modules.get("calls")
        alive = sid and calls is not None and hasattr(calls, "sessions") and calls.sessions.get(sid)
        if not alive or time.time() - float(st.get("at") or 0) > TG_IDLE_S:
            return ""
        return sid

    def _chat_cmd(self, msg: Incoming, arg: str) -> str:
        """/chat: your app chats; /chat use <number or name>: carry one on here on Telegram (its context, AI and
        project; the turns go into it); /chat use none: back to Kurooto's own chat."""
        if self.setting("handoff") is False:
            return "Carrying chats between places is off (Settings: chat.handoff)."
        calls = self.app.modules.get("calls")
        if calls is None or not hasattr(calls, "sessions") or not self.app.is_on("calls"):
            return "Your app chats come with Phone calls: turn it on in Features, then pair the app."
        rows = [r for r in calls.sessions.listing() if r["id"] != MAIN and not r.get("archived")]
        words = arg.split(None, 1)
        if not words or words[0].lower() != "use":
            if not rows:
                return "No chats of your own yet: start one in the phone app or on the dashboard."
            cur = self.tg_chat()
            lines = [f"{i}. {r.get('title') or 'New chat'}{'  (here now)' if r['id'] == cur else ''}"
                     for i, r in enumerate(rows[:20], 1)]  # fmt: skip
            return "Your chats:\n" + "\n".join(lines) + "\n/chat use <number> carries one on here; /chat use none."
        want = words[1].strip() if len(words) > 1 else ""
        if want.lower() in ("none", "off", "main", ""):
            self._tg_file().unlink(missing_ok=True)
            return "Back to Kurooto's own chat here."
        hit = (
            rows[int(want) - 1]
            if want.isdigit() and 0 < int(want) <= len(rows)
            else next((r for r in rows if want.lower() in str(r.get("title") or "").lower()), None)
        )
        if hit is None:
            return f"No chat {want!r}: /chat lists them."
        jsave(self._tg_file(), {"sid": hit["id"], "at": time.time()})
        self.app.events.emit("chat_handoff", to="telegram")
        return (
            f"Carrying on “{hit.get('title') or 'New chat'}” here: it remembers that chat, and what we say goes into "
            "it (the app and the dashboard show it). /chat use none to come back; it ends after 2 hours without a "
            "message."
        )

    def tg_mark(self, jid: str) -> str:
        """(0.10.1) Under an answer on Telegram made in an app chat (/chat use): "(in chat: <title>)"; else ""."""
        via, sid = self.job_via(jid)
        if via != "telegram" or not sid or sid == MAIN:
            return ""
        calls = self.app.modules.get("calls")
        row = calls.sessions.get(sid) if calls is not None and hasattr(calls, "sessions") else None
        return f"(in chat: {row.get('title') or 'New chat'})" if row else ""

    def call_brief(self) -> dict:
        """(calls: Calls.pending) A call about a chat (call_about) starts from that chat's last turns."""
        st = jload(self.dir / "call-handoff.json", {}) or {}
        sid = str(st.get("sid") or "")
        if self.setting("handoff") is False or not sid or time.time() > float(st.get("until") or 0):
            return {}
        history = (jload(self.session_file(sid), []) or [])[-CALL_TURNS:]
        if not history:
            return {}
        said = "".join(f"They: {h['user']}\nYou: {h['assistant']}\n" for h in history)[-CALL_CHARS:]
        return {"this_call_continues_their_chat": f"“{st.get('title') or 'a chat'}”. Its last turns:\n{said}"}

    def call_about(self, sid: str) -> tuple[bool, str]:
        """(0.10.1) "call me about this": a call now (held by the no-call rules like any you ask for) that starts from
        this chat's last turns (call_brief, for HANDOFF_CALL_S), and whose transcript comes back into it."""
        if self.setting("handoff") is False:
            return False, "Carrying chats between places is off (Settings: chat.handoff)."
        calls = self.app.modules.get("calls")
        row = calls.sessions.get(sid) if calls is not None and hasattr(calls, "sessions") else None
        if not row or not self.app.is_on("calls"):
            return False, "That chat isn't here, or Phone calls is off."
        title = str(row.get("title") or "your chat")
        jsave(self.dir / "call-handoff.json", {"sid": sid, "title": title, "until": time.time() + HANDOFF_CALL_S})
        self.app.events.emit("chat_handoff", to="call")
        return True, calls.place(f"About your chat “{title[:60]}”", key=f"chat:{sid}", why="calls.own")

    def call_transcript(self, key: str, lines: list[dict]) -> None:
        """A call about a chat ended (modules/calls): what was said goes into that chat, and into its AI context, so
        typing on afterwards follows on."""
        sid = key.split(":", 1)[1] if ":" in key else ""
        if not sid or self.setting("handoff") is False or not lines:
            return
        ai = self.app.name  # a transcript's lines are the assistant's (by its name), yours, and "(note)"s
        text = "\n".join(
            f"{ai if x.get('who') == ai else 'You'}: {x.get('text', '')}"
            for x in lines
            if str(x.get("text") or "").strip() and x.get("who") != "(note)"
        )
        if not text:
            return
        calls = self.app.modules.get("calls")
        if calls is not None and hasattr(calls, "chat"):
            calls.chat.mirror_turn(sid, "", f"On the call:\n{text}", "call")
        self.session_turn(sid, "[We talked about this on a call. What was said:]", text[-4000:])
        (self.dir / "call-handoff.json").unlink(missing_ok=True)

    def ask(self, msg: Incoming) -> str:
        sid0 = str(getattr(msg, "session", "") or "")
        if msg.via == "telegram" and sid0 in ("", MAIN):  # (0.10.1, /chat use) Telegram carrying on an app chat
            scoped = self.tg_chat()
            if scoped:
                jsave(self._tg_file(), {"sid": scoped, "at": time.time()})
                msg.session = sid0 = scoped
        brain, effort = self.pick(msg, "" if sid0 == MAIN else sid0)
        model = msg.model or self.model_of("" if sid0 == MAIN else sid0, brain)
        text = msg.text.strip()
        sid = str(getattr(msg, "session", "") or "")
        sid = "" if sid == MAIN else sid  # a phone app chat of its own, or "" (Telegram, main: as before)
        if text.lower() in ("/new", "/clear", "new", "clear") and not msg.files:
            return self.clear_history(sid)
        quote = getattr(msg, "quote", None)
        if quote and quote.get("text"):  # a reply in the phone app: the message it answers comes along
            whose = "your" if quote.get("from") == "kurooto" else "their own"
            text = f'[They are replying to {whose} earlier message: "{quote["text"]}"]\n\n{text}'
        if msg.files:  # a photo or file sent with it (or alone): the AI is told where it is, to open it
            sent = ", ".join(str(f) for f in msg.files)
            text = (
                f"{text}\n\n" if text else "They sent this with no words: say what it is, or answer what it asks.\n\n"
            ) + f"Files they sent with it (on this computer; open them to read them): {sent}"
        elif REFERS.search(text):  # "summarise the PDF I just sent" from the phone app (calls/chat.py:shared)
            text += self._shared_note(sid)

        terminal = msg.via in ("terminal", "setup")
        quiet = terminal or msg.via == "voice"  # spoken (modules/voice): the answer comes back aloud, not on Telegram
        now_ts = time.time()
        earlier = ""
        if sid:  # a session's context carries over for as long as it lives, as much of it as fits
            from kurooto.core import compact

            whole = [h for h in jload(self.session_file(sid), []) or [] if isinstance(h, dict)]
            start = compact.window(whole, SESSION_CHARS)
            recent = whole[start:]
            earlier = compact.line(self, sid, whole, start)  # (0.10.3, chat.compact) the turns before, summed up
        else:  # Only inject history if there is recent conversation within 2 hours
            history = jload(self.history_file, []) or []
            recent = [h for h in history if now_ts - h.get("at", 0) < 7200][-6:]

        desk = sid and sid == getattr(msg, "session", "") and msg.via == "terminal"  # (0.9.1) the board's box
        if recent and (not terminal or desk):  # ...with calls.chat_desk_history: the Desk chat's turns go with it
            conv = ([earlier, ""] if earlier else []) + ["Previous conversation:"]
            for h in recent:
                conv.append(f"User: {h['user']}")
                conv.append(f"Assistant: {h['assistant']}")
            conv.append(f"\nCurrent request:\n{text}")
            prompt = "\n".join(conv)
        else:
            prompt = text
        if msg.via != "voice" and self.app.settings.get("chat.context_line", True):  # (0.9.0) typed: where, a call,
            line = self._how_line(msg)  # away from the desk; before the register line, which stays last
            if line:
                prompt = f"{prompt}\n\n{line}"
        for extra in self._alive_lines(msg):  # (0.11.0) what you two were last on, its thoughts, what it kept for you
            prompt = f"{prompt}\n\n{extra}"
        why = self._why_line(msg.text)  # (0.9.0, mind.why.to_ai) "why did you...": its own reasons
        if why:
            prompt = f"{prompt}\n\n{why}"
        from kurooto.core import persona  # (register) a short message, a short answer; a voice note, spoken style

        style = persona.register_line(self.app, msg.text.strip(), voice=msg.voice, files=bool(msg.files))
        if style:
            prompt = f"{prompt}\n\n{style}"  # last, so a "high:" prefix still comes first
        if msg.via == "voice":  # (0.8.17) said at the desk: who Kurooto knows said it (asked, it said it can't see)
            prompt = f"{prompt}\n\n{self._heard_line(msg)}"
        else:  # (0.9.0, voice.mirror_to_chat) typed right after it said something aloud by itself: what it said
            v = self.app.modules.get("voice")
            said = v.unasked_line() if v is not None and self.app.is_on("voice") else ""
            if said:
                prompt = f"{said}\n\n{prompt}"

        helper = getattr(self.app, "helper", None)  # the internet down: the offline helper (core/helper.py)
        if helper is not None and not recent:
            quick = helper.offline_reply(msg.text, files=bool(msg.files))
            if quick:
                return quick
        if not msg.files:  # "tidy my LA notes' headings": done in a scratch folder, comes as a proposal
            from kurooto.core import proposals

            said = proposals.notes_request(self.app, msg, msg.text.strip())
            if said:
                return said
        title = msg.text.strip()[:80] or (msg.files[0].name if msg.files else "")
        waits = helper is not None and helper.holds() and not helper.here(self._main())  # said here, not again
        project, scoped = self._project_of(msg, sid)
        jid = self.app.jobs.submit(
            prompt,
            title=title,
            reply_to=None if quiet else msg.message_id,
            quiet=quiet,
            offline=waits,
            images=self._pictures(msg.files) or None,
            **({"project": project} if project else {}),
            **({"brain": brain} if brain else {}),
            **({"effort": effort} if effort != "auto" else {}),
            **({"model": model} if model else {}),
        )
        msg.job = jid
        if scoped:
            rows = jload(self._scope_file(), {}) or {}
            rows[jid] = project
            jsave(self._scope_file(), dict(list(rows.items())[-JOBS_KEEP:]))
        self.mine = {*list(self.mine)[-50:], jid}
        if sid:
            self._job_session(jid, sid)
        try:
            self.job_via(jid, str(msg.via or ""))  # the AI jobs tab says where it came from (look.jobs_source)
        except Exception:
            pass
        if not terminal:
            self.turns = {**dict(list(self.turns.items())[-50:]), jid: sid or MAIN}
        return helper.waiting_line() if waits else "On it."

    def ask_fresh(self, msg: Incoming, sid: str = "") -> str:
        """(0.12.1) A message in a fresh chat (sid), or /fresh <question> (""): the AI gets this chat's own turns and
        nothing else of yours (jobs audience "fresh", providers/context.py:fresh_context). It never becomes a
        reminder, a note or anything else Kurooto does."""
        if msg.files:
            return "A fresh chat takes words only. Send the file in one of your usual chats."
        brain, effort = self.pick(msg, sid)
        model = msg.model or self.model_of(sid, brain)
        text = msg.text.strip()
        quote = getattr(msg, "quote", None)
        if quote and quote.get("text"):
            whose = "your" if quote.get("from") == "kurooto" else "their own"
            text = f'[They are replying to {whose} earlier message: "{quote["text"]}"]\n\n{text}'
        if sid:
            from kurooto.core import compact

            whole = [h for h in jload(self.session_file(sid), []) or [] if isinstance(h, dict)]
            recent = whole[compact.window(whole, SESSION_CHARS) :]
            if recent:
                past = [f"User: {h['user']}\nAssistant: {h['assistant']}" for h in recent]
                text = "\n".join(["Previous conversation:", *past, f"\nCurrent request:\n{text}"])
        quiet = msg.via in ("terminal", "setup", "voice")
        jid = self.app.jobs.submit(
            text, title="Fresh chat", audience="fresh", quiet=quiet, reply_to=None if quiet else msg.message_id,
            **({"brain": brain} if brain else {}), **({"effort": effort} if effort != "auto" else {}),
            **({"model": model} if model else {}),
        )  # fmt: skip
        msg.job = jid
        here = str(getattr(msg, "session", "") or "")
        if sid:
            self.mine = {*list(self.mine)[-50:], jid}
            self.turns = {**dict(list(self.turns.items())[-50:]), jid: sid}
        if here and here != MAIN:  # the answer lands in the chat it was asked in
            self._job_session(jid, here)
        return "On it."

    def _cmd_fresh(self, msg: Incoming, arg: str) -> str:
        if self.setting("fresh") is False:
            return "Fresh chats are off (Settings: chat.fresh)."
        if arg.strip():
            msg.text = arg.strip()
            return self.ask_fresh(msg)
        calls = self.app.modules.get("calls")
        if calls is None or not hasattr(calls, "sessions") or not calls.sessions.on():
            return "Ask with it: /fresh <question>. It's answered with none of your notes or memory."
        ok, note = calls.sessions.new(uuid.uuid4().hex[:16], "Fresh chat", fresh=True)
        if not ok:
            return note
        return "Made a fresh chat; it's in your list of chats. The AI there knows nothing about you."

    def _pictures(self, files) -> list:
        """(0.9.0) The pictures among the files sent with a message (a photo on Telegram or from the phone, one attached
        on the dashboard's Chat page), for the request's Task.images: an API brain gets them with the request and
        Claude Code may open exactly those; agy opens them where the prompt says. None when your AI says it can't read
        pictures (an Ollama model without vision would refuse the whole request)."""
        from pathlib import Path

        from kurooto.providers.openai_compat import PICTURE_TYPES

        pics = [Path(f) for f in files or [] if Path(f).suffix.lower() in PICTURE_TYPES and Path(f).is_file()]
        if not pics:
            return []
        try:
            ok, _ = providers.sees(self.app)
        except Exception:
            ok = None
        return pics if ok is not False else []

    def _alive_lines(self, msg: Incoming) -> list[str]:
        """(0.11.0, Alive) The lines a turn gets from it, and what this turn is about noted for the next place."""
        from kurooto import alive

        if not alive.on(self.app) or msg.via == "setup":
            return []
        from kurooto.alive import argue, current, loop, shared, tell, think, walk, watch

        out = []
        try:
            names = [f.name for f in msg.files or []]
            shared.replied(self.app, msg.text)
            here = current.line(self.app, msg.text) if not msg.files else ""
            kept = loop.kept(self.app, take=True)[:3] if alive.part_on(self.app, "events") else []
            told = "\n".join(f"- {k['text']}" for k in kept)
            out = [
                x
                for x in (
                    here,
                    walk.been(self.app, msg.text, names),
                    watch.line(self.app, msg.text, msg.files),
                    tell.line(self.app, msg.text),
                    argue.line(self.app, msg.text),
                    shared.line(self.app, msg.text),
                    think.line(self.app, msg.text),
                    f"{KEPT} Answer them first; then, in one sentence each, say what still matters of this:\n{told}"
                    if told
                    else "",
                )
                if x
            ]
            for f in msg.files or []:
                current.note(self.app, "file", f.name, str(f), msg.via)
            if not msg.files and len(msg.text.split()) > 3:
                current.note(self.app, "request", msg.text, via=msg.via)
        except Exception as e:
            self.app.events.emit("alive_failed", error=f"chat: {type(e).__name__}"[:60])
        return out

    def _heard_line(self, msg: Incoming) -> str:
        """(0.8.17) How a spoken turn came: the desk's microphone, Voice ID's verdict, what Face presence sees now."""
        bits = ["They said this aloud to you at their desk (your own microphone, written out on this computer)."]
        if msg.speaker == "owner":
            bits.append("Voice ID recognised their voice.")
        if self.app.is_on("face"):
            from kurooto.core import nearby

            v = nearby.view(self.app)
            if v and v[1]:
                bits.append("Face presence recognises their face in front of your camera right now.")
            elif v and v[0]:
                bits.append(f"Face presence sees {v[0]} face{'s' if v[0] != 1 else ''} in front of your camera.")
            bits.append(
                "You never see the camera's pictures: Face presence recognises faces on this computer and tells you "
                "only this."
            )
        greeting = self._greeting_said()
        if greeting:  # (0.9.0, face.greet.tell_ai) they're answering the greeting it just said
            bits.append(f'Just before, you had greeted them aloud, unasked, with: "{greeting}"')
        return HOW + " ".join(bits)

    def _greeting_said(self) -> str:
        """(0.9.0, face.greet.tell_ai) The desk greeting Voice just said, while its conversation is open and this is
        the first turn in it; else "". Rule-made words (counts, a class's or a deadline's title), never the camera."""
        if not self.app.settings.get("face.greet.tell_ai", True):
            return ""
        v = self.app.modules.get("voice")
        p = getattr(v, "portal", None)
        if p is None or not p.open or p.opened_why != "greeting" or getattr(p, "turns", 0):
            return ""
        return str(p.last_reply or "")[:300]

    def _how_line(self, msg: Incoming) -> str:
        """(0.9.0, chat.context_line) How a typed turn came, in coarse words: where it was typed, a call going on,
        Face presence's "stepped away from the desk" with its time, and (chat.context_places) the phone's last saved
        place. "" when there's nothing to say (a check-up run, the setup page)."""
        where = {
            "telegram": "They typed this on Telegram.",
            "app": "They typed this in the phone app.",
            "terminal": "They typed this on this computer (the dashboard or a terminal).",
        }.get(msg.via, "")
        if not where:
            return ""
        bits = [where]
        try:
            from kurooto.web.tools_api import live_call

            if live_call(self.app):
                bits.append("They're on a phone call right now.")
        except Exception:
            pass
        face = self.app.modules.get("face")
        if face is not None and self.app.is_on("face"):
            try:
                left = face.left_at()
            except Exception:
                left = None
            if left is not None:
                bits.append(f"Face presence noticed they stepped away from their desk at {left:%H:%M}.")
        if self.app.settings.get("chat.context_places", False):
            bits += self._places()
        return HOW + " ".join(bits)

    def _places(self) -> list[str]:
        """(chat.context_places, off) Brain's phone senses (mind/senses/phone.py): the last saved place the phone
        reported in the last day, and whether it left it. Labels only, never a position; nothing when Brain or that
        sense is off."""
        import time as _t

        from kurooto.core import nearby

        out = []
        try:
            from kurooto.mind.senses import phone, store

            since = _t.time() - 86400
            out_at = nearby.phone_out(self.app)
            p = store.events(self.app, "phone:places", since) if phone.enabled(self.app, "places") else []
            if p and p[-1].get("target"):
                at = dt.datetime.fromtimestamp(float(p[-1]["t"]))
                did = "left" if p[-1]["kind"] == "leave" or out_at is not None else "was last at or near"
                out.append(f'Their phone {did} the place they saved as "{p[-1]["target"]}" ({at:%H:%M}).')
        except Exception:
            return []
        return out

    def _why_line(self, text: str) -> str:
        """(0.9.0, mind.why.to_ai, under Brain's mind.why.on) A turn that asks why gets the reasons for the last few
        messages Kurooto started by itself: when, the plain reason, the setting, whether Brain's gate made it quieter,
        what it expected and what came of it. Never a sense, the read, a mood or a tone (the door's and gate's own
        words aren't passed on)."""
        if not WHY_ASKED.search(text or "") or not self.app.settings.get("mind.why.to_ai", True):
            return ""
        try:
            from kurooto.mind import records

            if not records.why_on(self.app):
                return ""
            import time as _t

            rows = [r for r in records._load(self.app)["rows"] if _t.time() - float(r.get("at") or 0) <= WHY_S]
            calm = getattr(self.app, "calm", None)
            said = []
            for r in rows[-WHY_ROWS:]:
                reason = calm.reason(r.get("why")) if calm is not None else None
                what = reason.what if reason is not None else "no reason recorded"
                bit = f"{dt.datetime.fromtimestamp(float(r['at'])):%H:%M}: {what}"
                if reason is not None and reason.setting:
                    bit += f" (setting {reason.setting})"
                if str(r.get("gate") or "").startswith("Brain's gate made it quieter"):
                    bit += "; Brain's gate made it quieter"
                oc = (r.get("outcome") or {}).get("result")
                if r.get("expect"):
                    want = "a reply" if r["expect"]["what"] == "reply" else "that they'd act on it"
                    bit += f"; it expected {want}: {records.SAID.get(oc or '', 'still open')}"
                said.append(bit)
        except Exception:
            return ""
        if not said:
            return ""
        return (
            "[Why it did things lately] What it started by itself, newest last (its own records): "
            + "; ".join(said)
            + "."
        )

    def _main(self):
        from kurooto import providers

        return providers.build(self.app, self.app.settings.get("brain.main") or "")

    def _shared_note(self, sid: str = "") -> str:
        """Files shared from the phone: in a session, the ones sent in it (however long ago); elsewhere, the last 2
        hours' that weren't sent in a session."""
        rows = [r for r in jload(self.app.paths.state / "calls" / "shared.json", []) or [] if isinstance(r, dict)]
        if sid:
            recent = [r for r in rows if r.get("session") == sid][-5:]
        else:
            t = time.time()
            recent = [r for r in rows if r.get("session", MAIN) == MAIN and t - r.get("at", 0) < SHARED_S][-5:]
        if not recent:
            return ""
        files = "; ".join(f"{r.get('name')} at {r.get('path')}" + (f" (note: {r['note']})" if r.get("note") else "")
                          for r in recent)  # fmt: skip
        return (
            f"{SHARED_NOTE}, newest last; if they mean one, open it there (gone from there: it was filed into "
            f"their notes under a similar name): {files}]"
        )

    def record_turn(self, prompt: str, reply: str, jid: str = "") -> None:
        """Record a completed turn into chat history for context continuity (jid: the request's id, so a phone app
        chat's answer goes into that chat's own history)."""
        if not reply or reply.startswith("I couldn't "):
            return
        sid = self._job_session(jid) if jid else ""
        # Extract the user's actual prompt if wrapped in history
        from kurooto.core.persona import strip_register

        user_text = prompt = strip_register(prompt)
        if "Current request:\n" in prompt:
            user_text = prompt.split("Current request:\n", 1)[1].strip()
        user_text = user_text.split(SHARED_NOTE, 1)[0].split("\n\n" + HOW, 1)[0]
        user_text = user_text.split("\n\n[Why it did things lately]", 1)[0]
        for mark in ALIVE_MARKS:
            user_text = user_text.split("\n\n" + mark, 1)[0]
        if sid:
            if not self._session_lives(sid):  # deleted while the AI was answering
                return
            f = self.session_file(sid)
            history = jload(f, []) or []
            history.append({"user": user_text[:4000], "assistant": reply[:4000].strip(), "at": time.time()})
            jsave(f, history[-SESSION_KEEP:])
            self._compact(sid)
            if self.job_via(jid)[0] == "telegram" and self.setting("handoff") is not False:  # (0.10.1, /chat use)
                calls = self.app.modules.get("calls")
                if calls is not None and hasattr(calls, "chat"):
                    calls.chat.mirror_turn(sid, user_text, reply, "telegram")
            if len(history) == 1:  # the first answer in it: maybe an AI title (calls.chat_titles)
                calls = self.app.modules.get("calls")
                if calls is not None and hasattr(calls, "sessions"):
                    try:
                        calls.sessions.first_answer(sid, user_text, reply)
                    except Exception as e:
                        self.app.events.emit("chat_title_failed", error=f"{type(e).__name__}: {e}"[:200])
            return
        history = jload(self.history_file, []) or []
        history.append(
            {
                "user": user_text[:1200],
                "assistant": reply[:1200].strip(),
                "at": time.time(),
            }
        )
        jsave(self.history_file, history[-10:])

    def session_turn(self, sid: str, user: str, reply: str) -> None:
        """(0.9.1) A turn into a phone app chat's own context, from elsewhere (the Desk chat: calls/chat.py)."""
        if not sid or sid == MAIN or not reply or not self._session_lives(sid):
            return
        f = self.session_file(sid)
        history = jload(f, []) or []
        history.append({"user": str(user)[:4000], "assistant": str(reply)[:4000].strip(), "at": time.time()})
        jsave(f, history[-SESSION_KEEP:])
        self._compact(sid)

    def _compact(self, sid: str) -> None:
        """(0.10.3, chat.compact) Fold what fell out of the chat's window into its summary (core/compact.py)."""
        from kurooto.core import compact

        if self.is_fresh(sid):  # (0.12.1) no summary of it is made
            return
        try:
            compact.maybe(self.app, self, sid, SESSION_CHARS, SESSION_KEEP)
        except Exception as e:
            self.app.events.emit("chat_compact_failed", error=f"{type(e).__name__}"[:80])

    def _session_lives(self, sid: str) -> bool:
        calls = self.app.modules.get("calls")
        return calls is None or not hasattr(calls, "sessions") or calls.sessions.get(sid) is not None

    def clear_history(self, sid: str = "") -> str:
        if sid:
            jsave(self.session_file(sid), [])
            from kurooto.core import compact

            compact.forget(self, sid)
            return "Started this chat over: what was said in it before is forgotten."
        jsave(self.history_file, [])
        return "Started a new conversation. Previous context cleared."

    def commands(self):
        return [
            Command("new", "start a fresh conversation, clearing previous chat context", self._cmd_new),
            Command("clear", "clear conversation history", self._cmd_new),
            Command("brain", "which AI answers, and whether it's working", self._brain),
            Command(
                "usage", "AI requests per day over the last week, usage limits hit, and today's limits", self._usage
            ),
            Command(
                "deep", "deep research: a cited report on a question, kept as a note", self._deep, "/deep <question>"
            ),
            Command(
                "fresh",
                "ask with none of your notes or memory; alone, it opens a chat like that",
                self._cmd_fresh,
                "/fresh <question>",
            ),  # fmt: skip
            Command("chat", "your app chats; /chat use <number> carries one on here, /chat use none", self._chat_cmd),
            Command("image", "a picture from your Gemini key: /image <what to draw> (images.on)", self._image),
        ]

    def _image(self, msg: Incoming, arg: str) -> str:
        """(0.10.3, images.on) /image <what to draw>: a picture from the Gemini key, sent to you (core/images.py)."""
        from kurooto.core import images

        if not images.on(self.app):
            return "Pictures are off (Settings: images.on, with a Gemini key)."
        msg.reply("Drawing it…")
        return images.make_and_send(self.app, arg).replace("to them", "to you")

    def _deep(self, msg: Incoming, arg: str) -> str | None:
        """(0.10.0, chat.deep) /deep <question>: one long request to an AI program that searches the web (agy or Claude
        Code, the chat's own or yours when it's one of those), at high effort, told to plan, search, cross-check and
        cite; its report is the answer, and is also kept as a note in your inbox (_deep_saved)."""
        if self.app.settings.get("chat.deep") is False:
            return "Deep research is off (Settings: chat.deep)."
        question = arg.strip()
        if not question:
            return "What should I research? /deep <question>"
        brain, _ = self.pick(msg, str(getattr(msg, "session", "") or ""))
        brain = brain or self.app.settings.get("brain.main") or ""
        if brain not in providers.AGENT_PROGRAMS:
            ready = [k for k in providers.AGENT_PROGRAMS if _ready(providers.build(self.app, k))]
            brain = ready[0] if ready else brain
        searches = brain in providers.AGENT_PROGRAMS
        msg.text = DEEP_PROMPT.format(q=question) + ("" if searches else DEEP_NO_WEB)
        self.app.events.emit("deep_research", searches=searches)
        with self.app.jobs.turn_options(brain=brain, effort="high", then=DEEP_THEN, then_payload={"q": question[:300]}):
            return self.ask(msg)

    def _deep_saved(self, job, result, payload: dict) -> None:
        """A /deep report, finished: kept in your inbox as a note (modules/library.py capture), and said where."""
        from kurooto.core import layout
        from kurooto.modules.library import capture

        text = str(getattr(result, "text", "") or "").strip()
        if not text or self.app.settings.get("chat.deep_note") is False:
            return
        q = str((payload or {}).get("q") or job.title or "research")
        f = capture(self.app, f"Question: {q}\n\n{text}", title=f"Research: {q[:80]}", source="deep research")
        ref = job.id if getattr(job, "id", None) else uuid.uuid4().hex[:8]
        rows = jload(self._deep_file(), {}) or {}
        rows[ref] = {"note": str(f), "q": q, "at": time.time()}
        jsave(self._deep_file(), dict(list(rows.items())[-50:]))
        cards = self.app.is_on("quiz") and self.app.settings.get("chat.deep_cards") is not False
        self.app.notify(
            f"Kept the research as a note: {layout.shown(self.app, f)}",
            why="asked",
            **({"buttons": [[("Make flashcards", f"dr:{ref}:cards")]]} if cards else {}),
        )

    def _deep_file(self):
        return self.dir / "deep.json"

    def callbacks(self):
        return {"dr": self._deep_button}

    def _deep_button(self, ref: str, act: str) -> str:
        """(0.10.1, chat.deep_cards) "Make flashcards" under a /deep report's note: one short text-only request writes
        question and answer pairs from it, which become cards Kurooto wrote (modules/quiz.py add_card) in the subject
        research-<question>, due today: /quiz asks them, grading against the answer written with each."""
        row = (jload(self._deep_file(), {}) or {}).get(ref)
        if act != "cards" or not row:
            return "That report isn't here any more."
        if not self.app.is_on("quiz") or self.app.settings.get("chat.deep_cards") is False:
            return "Flashcards need Quiz on (Features), and chat.deep_cards."
        try:
            text = Path(row["note"]).read_text(encoding="utf-8", errors="replace")[:CARDS_SOURCE]
        except OSError:
            return "The note isn't there any more."
        self.app.jobs.submit(
            CARDS_PROMPT.format(report=text),
            title=f"Flashcards: {row['q'][:60]}",
            effort="low",
            quiet=True,
            text_only=True,
            then=CARDS_THEN,
            then_payload={"ref": ref},
        )
        return "Making flashcards from it…"

    def _deep_cards(self, job, result, payload: dict) -> None:
        """The flashcards' request is done: each {"q", "a"} line becomes a card (modules/quiz.py add_card)."""
        quiz = self.app.modules.get("quiz")
        row = (jload(self._deep_file(), {}) or {}).get(str((payload or {}).get("ref") or ""))
        if quiz is None or row is None:
            return
        subject = "research-" + re.sub(r"[^a-z0-9]+", "-", row["q"].lower()).strip("-")[:40]
        made = 0
        for line in str(getattr(result, "text", "") or "").splitlines():
            line = line.strip().strip(",")
            if not line.startswith("{"):
                continue
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if isinstance(d, dict) and d.get("q") and d.get("a"):
                got = quiz.add_card(subject, str(d["q"])[:400], answer=str(d["a"])[:600], due=dt.date.today())
                made += got is not None
        self.app.events.emit("deep_cards", n=made)
        self.app.notify(
            f"Made {made} flashcards from the research. /quiz {subject} asks them."
            if made
            else "Couldn't make flashcards from that report.",
            why="asked",
        )

    def _cmd_new(self, msg: Incoming, arg: str) -> str:
        sid = str(getattr(msg, "session", "") or "")  # in a phone app chat: that chat starts over
        return self.clear_history("" if sid == MAIN else sid)

    def _brain(self, msg: Incoming, arg: str) -> str:
        s = self.app.settings
        out = []
        roles = [("main", s.get("brain.main"))] + [("fallback", k) for k in providers.fallback.chosen(self.app)]
        for role, which in roles:
            if not which:
                continue
            b = providers.build(self.app, which)
            ok, why = b.available() if b else (False, "unknown")
            out.append(f"{role}: {providers.label(which, which)} ({'ready' if ok else why})")
        if not out:
            return "No AI model is set up yet."
        extra = providers.claude_accounts.accounts(self.app)
        if extra:
            out.append("Claude accounts: Claude Code, " + ", ".join(a.label for a in extra))
        if not providers.fallback.chosen(self.app) and providers.fallback.triggers(self.app):
            auto = [b.id for b in providers.fallback.candidates(self.app, {s.get("brain.main") or ""})]
            if auto:
                out.append("at a limit: " + " → ".join(providers.fallback.name(b) for b in auto))
        return "\n".join(out + limit_lines(self.app))

    def _usage(self, msg: Incoming, arg: str) -> str:
        days = int(arg) if arg.strip().isdigit() and 1 <= int(arg) <= 60 else 7
        from kurooto.core.readbudget import usage_text as reading
        from kurooto.providers.agy import log_usage, log_usage_text  # (ws5) agy's own count, interactive use too

        # today's free limits: used, learned, when they reset (core/quota.py); the concept graph's reading budget
        waiting = limit_lines(self.app)
        return (
            usage_text(self.app.jobs.usage(days), days)
            + log_usage_text(log_usage(days))
            + self.app.quota.text()
            + ("\n" + "\n".join(waiting) if waiting else "")
            + reading(self.app)
        )


def history_files(app) -> list:
    """Every file of chat turns: Telegram's and main's, then each phone app chat's (core/retention.py, gists.py)."""
    d = app.paths.state / "chat"
    return [d / "history.json", *sorted((d / "sessions").glob("*.json"))]


def fresh_files(app) -> list:
    """(0.12.1) The turns of fresh chats: for forgetting only, never for learning."""
    return sorted((app.paths.state / "chat" / "fresh").glob("*.json"))


def limit_lines(app) -> list[str]:
    """The AIs skipped for a limit until its reset (providers/fallback.py), one line each."""
    import datetime as dt

    out = []
    for bid, rec in providers.fallback.status(app).items():
        when = dt.datetime.fromtimestamp(float(rec["until"]))
        how = "as it said" if rec.get("src") == "said" else "a guess: it didn't say"
        out.append(
            f"{providers.fallback.name(bid)} is at its limit until {when:%a %H:%M} ({how}); others answer meanwhile."
        )
    return out


def usage_text(rows: list[dict], days: int) -> str:
    """/usage: one line per day, each brain's requests and usage-limit hits."""
    import datetime as dt

    from kurooto.core.clock import now

    def label(brain: str) -> str:
        return providers.label(brain, brain or "?")

    by_day: dict[str, list[dict]] = {}
    for r in rows:
        by_day.setdefault(r["day"], []).append(r)
    lines = [f"AI requests, last {days} days:"]
    today = now().date()
    for i in range(days - 1, -1, -1):
        d = today - dt.timedelta(days=i)
        parts = [
            f"{label(r['brain'])} {r['requests']}" + (f" (limit hit {r['limited']})" if r["limited"] else "")
            for r in by_day.get(d.isoformat(), [])
        ]
        lines.append(f"{d:%a %d %b}  {', '.join(parts) or '-'}")
    total = sum(r["requests"] for r in rows)
    limited = sum(r["limited"] for r in rows)
    brains: dict[str, int] = {}
    for r in rows:
        brains[r["brain"]] = brains.get(r["brain"], 0) + r["requests"]
    split = ", ".join(f"{label(b)} {n}" for b, n in sorted(brains.items(), key=lambda x: -x[1]))
    lines.append(f"\nTotal: {total} request{'s' if total != 1 else ''}" + (f" ({split})" if split else "") + ".")
    if limited:
        lines.append(f"Usage limit hit {limited} time{'s' if limited != 1 else ''}; /brain shows the fallback.")
    tools = sum(r.get("tool_calls", 0) for r in rows)
    if tools:
        lines.append(f"The AI used tools {tools} time{'s' if tools != 1 else ''}.")
    lines.append("Not counted: quick checks (how hard a request is, grading a quiz answer) and phone calls.")
    return "\n".join(lines)
