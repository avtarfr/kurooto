"""Any service that speaks the OpenAI chat API: a Gemini key, Ollama on this computer, or anything else with a base
URL and a key.

One request to a service on the internet waits at most REQUEST_S for its answer (less when the request's own time is
shorter): a connection that died on the way (the network changed, a login page took over the Wi-Fi) fails then
instead of holding the request for its whole time. A model on this computer gets the request's whole time.
"""

from __future__ import annotations

import base64
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from kurooto.core import egress
from kurooto.providers.base import AUTH_FAIL, RATE_LIMIT, Brain, Result, Task, Verdict

PICTURE_MAX = 15 * 1024 * 1024  # one picture sent with a request, at most (services cap a whole request near 20 MB)
PICTURE_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp",
                 ".gif": "image/gif", ".heic": "image/heic"}  # fmt: skip
_SEES: dict[tuple[str, str], bool | None] = {}  # (address, model) -> does Ollama say it reads pictures?


def with_pictures(text: str, images) -> str | list[dict]:
    """A user message's content with pictures, the OpenAI way (the text, then each picture as a data: URL). Just the
    text when there are none; a picture that's gone, too big or not a picture type is left out."""
    parts: list[dict] = []
    for f in images or []:
        try:
            mime = PICTURE_TYPES.get(f.suffix.lower())
            if mime is None or f.stat().st_size > PICTURE_MAX:
                continue
            data = base64.b64encode(f.read_bytes()).decode()
        except OSError:
            continue
        parts.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64,{data}"}})
    return [{"type": "text", "text": text}, *parts] if parts else text


MAX_ROUNDS = 16  # rounds of tool calls in one request, at most; then it must answer
REQUEST_S = {"low": 180, "medium": 300, "high": 600}  # one request on the internet waits this long at most
LOOPBACK = ("127.0.0.1", "localhost", "::1")
ENOUGH = "Stop using tools now. Answer with what you have, and say plainly what you did and what you couldn't do."
# a 4xx that says the model or service can't take tools (Ollama: "... does not support tools")
NO_TOOLS = re.compile(r"^HTTP 4\d\d:.*\b(tools?|functions?|function.?call(ing)?)\b", re.I | re.S)

PRESETS = {
    "gemini": {
        "label": "Gemini API key (free)",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "models": {"low": "gemini-flash-lite-latest", "medium": "gemini-flash-latest", "high": "gemini-flash-latest"},
        "reasoning": True,
        # each model has its own free daily limit: when one is used up, the next of the family is tried (smaller or
        # older ones answer worse, so the answer says which one it was)
        "alternatives": [
            "gemini-flash-latest",
            "gemini-flash-lite-latest",
            "gemini-2.5-flash",
            "gemini-2.5-flash-lite",
        ],
    },
    "freellmapi": {  # no longer offered (it pools other providers' free tiers); one set up earlier keeps working
        "label": "Another OpenAI-compatible service",
        "base_url": "http://127.0.0.1:3001/v1",
        "models": {},  # picked from its model list at setup
        "reasoning": False,
    },
    "ollama": {
        "label": "Ollama on this computer",
        "base_url": "http://127.0.0.1:11434/v1",
        "models": {},  # from the hardware profile
        "reasoning": False,
    },
    "custom": {"label": "Another OpenAI-compatible service", "base_url": "", "models": {}, "reasoning": False},
}


class OpenAICompat(Brain):
    kind = "api"

    def __init__(self, preset: str, api_key: str | None, base_url: str | None = None, models: dict | None = None):
        p = PRESETS.get(preset, PRESETS["custom"])
        self.id = preset
        self.label = p["label"]
        self.base_url = (base_url or p["base_url"]).rstrip("/")
        self.api_key = api_key or ("ollama" if preset == "ollama" else "")
        self.models = {**p["models"], **(models or {})}
        self.reasoning = p["reasoning"]
        self.alternatives = list(p.get("alternatives") or [])

    def available(self):
        if not self.base_url:
            return False, "no address set"
        if not self.api_key:
            return False, "no key set"
        if not self.models.get("medium"):
            return False, "no model chosen"
        return True, ""

    def sees(self):
        """Gemini reads pictures; Ollama does when its model does (it says so: /api/show's "vision"); another
        service can't be known before trying."""
        if self.id == "gemini":
            return True, ""
        model = self.models.get("medium") or ""
        if self.id != "ollama" or not model:
            return None, "it may not read pictures"
        key = (self.base_url, model)
        if key not in _SEES:
            root = re.sub(r"/v1$", "", self.base_url)
            req = urllib.request.Request(  # noqa: S310 (Ollama on this computer)
                f"{root}/api/show",
                data=json.dumps({"model": model}).encode(),
                headers={"Content-Type": "application/json"},
            )
            try:
                with egress.urlopen(req, "AI requests", timeout=10, own=True) as r:
                    _SEES[key] = "vision" in (json.loads(r.read()).get("capabilities") or [])
            except (OSError, ValueError):
                return None, "Ollama didn't say whether its model reads pictures"
        return (True, "") if _SEES[key] else (False, f"the Ollama model {model} doesn't read pictures")

    def local(self) -> bool:
        """Is the service on this computer (Ollama, a local server)?"""
        return (urllib.parse.urlsplit(self.base_url).hostname or "") in LOOPBACK

    def _post(self, path: str, body: dict, timeout: float) -> dict:
        req = urllib.request.Request(  # noqa: S310 (an http(s) address the user configured)
            f"{self.base_url}{path}",
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.api_key}"},
        )
        with egress.urlopen(req, "AI requests", timeout=timeout, own=True) as r:  # the service you set up
            return json.loads(r.read())

    def _post_stream(self, path: str, body: dict, timeout: float, tell) -> dict:
        """(voice.speak.stream) A streamed answer (server-sent events): tell(text so far) as each piece comes, and the
        whole of it at the end shaped like an answer that wasn't streamed. (0.10.0) Tool calls streamed in pieces
        (`delta.tool_calls` by `index`: id, name, arguments in parts) are put back together into `tool_calls`."""
        req = urllib.request.Request(  # noqa: S310 (an http(s) address the user configured)
            f"{self.base_url}{path}",
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.api_key}"},
        )
        text, model, usage, calls = "", "", {}, {}
        with egress.urlopen(req, "AI requests", timeout=timeout, own=True) as r:
            for raw in r:
                line = raw.decode("utf-8", "replace").strip()
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                try:
                    d = json.loads(data)
                except ValueError:
                    continue
                if not isinstance(d, dict):
                    continue
                model = str(d.get("model") or model)
                usage = d.get("usage") if isinstance(d.get("usage"), dict) else usage
                for c in d.get("choices") or []:
                    delta = ((c or {}).get("delta") or {}) if isinstance(c, dict) else {}
                    for tc in delta.get("tool_calls") or [] if isinstance(delta, dict) else []:
                        if not isinstance(tc, dict):
                            continue
                        got = calls.setdefault(tc.get("index", len(calls)), {"type": "function", "function": {}})
                        if tc.get("id"):
                            got["id"] = tc["id"]
                        fn, have = tc.get("function") or {}, got["function"]
                        if fn.get("name"):
                            have["name"] = have.get("name", "") + str(fn["name"])
                        if isinstance(fn.get("arguments"), dict):  # a server that sends the whole object at once
                            have["arguments"] = json.dumps(fn["arguments"])
                        elif fn.get("arguments"):
                            have["arguments"] = have.get("arguments", "") + str(fn["arguments"])
                    piece = delta.get("content") if isinstance(delta, dict) else None
                    if piece:
                        text += str(piece)
                        try:
                            tell(text)
                        except Exception:
                            pass
        message: dict = {"content": text}
        if calls:
            message["tool_calls"] = [calls[k] for k in sorted(calls, key=lambda k: (not isinstance(k, int), k))]
        return {"choices": [{"message": message}], "model": model, "usage": usage}

    def list_models(self, timeout: float = 20) -> list[str]:
        req = urllib.request.Request(f"{self.base_url}/models", headers={"Authorization": f"Bearer {self.api_key}"})  # noqa: S310
        with egress.urlopen(req, "AI requests", timeout=timeout, own=True) as r:
            data = json.loads(r.read())
        return sorted(m.get("id", "").removeprefix("models/") for m in data.get("data", []) if m.get("id"))

    def chat(
        self, messages: list[dict], effort: str = "medium", timeout: float = 120, on_text=None, model: str = ""
    ) -> Result:
        """on_text(key, text so far) (voice.speak.stream): the answer streamed as it's written; key is the model.
        model: (0.10.1) this model instead of the effort's."""
        res, msg, usage = self._turn(messages, effort, timeout, on_text=on_text, model=model)
        if res is not None:
            res.model = res.model or self.models.get(effort) or self.models.get("medium") or ""
            return res
        text = (msg.get("content") or "").strip()
        out = Result(Verdict.OK if text else Verdict.EMPTY, text, msg["_secs"], usage=usage)
        out.model = msg.get("_model") or self.models.get(effort) or self.models.get("medium") or ""
        return out

    def _turn(
        self,
        messages: list[dict],
        effort: str,
        timeout: float,
        tools: list | None = None,
        choice: str = "",
        on_text=None,
        model: str = "",
    ):
        """One request, counted against its model's free limit. Returns (Result on failure, else None; the reply
        message; usage). model: (0.10.1) this model instead of the effort's; no family fallback for one you picked."""
        if model:
            res, msg, usage = self._request(messages, effort, timeout, tools, choice, model, on_text=on_text)
            self.metered(model, res)
            return res, msg, usage
        model = self.models.get(effort) or self.models.get("medium")
        res, msg, usage = self._request(messages, effort, timeout, tools, choice, on_text=on_text)
        self.metered(model, res)
        if res is not None and res.verdict == Verdict.RATE_LIMITED and self.alternatives:
            for alt in [m for m in self.alternatives if m != model]:  # this model's day is used up: try its family
                res2, msg2, usage2 = self._request(messages, effort, timeout, tools, choice, alt, on_text=on_text)
                self.metered(alt, res2)
                if res2 is None:
                    note = f"(Answered with {alt}: {model}'s free limit for today was used up.)"
                    return res2, msg2, {**usage2, "note": note}
                if res2.verdict not in (Verdict.RATE_LIMITED, Verdict.ERROR):  # a real problem (key, timeout): stop
                    break
        return res, msg, usage

    def _request(
        self,
        messages: list[dict],
        effort: str,
        timeout: float,
        tools: list | None,
        choice: str,
        model: str = "",
        on_text=None,
    ):
        model = model or self.models.get(effort) or self.models.get("medium")
        body: dict = {"model": model, "messages": messages}
        # (voice.speak.stream) the answer as it's written; (0.10.0) with tools too, each round under its own key
        stream = on_text is not None
        if stream:
            body["stream"] = True
        if tools:
            body["tools"] = tools
            if choice:
                body["tool_choice"] = choice
        if self.reasoning and effort in ("low", "medium", "high"):
            body["reasoning_effort"] = effort
        t0 = time.monotonic()
        if not self.local():  # a dead connection fails in minutes, not after the whole request's time
            timeout = min(timeout, REQUEST_S.get(effort, REQUEST_S["medium"]))
        try:
            if stream:
                try:
                    data = self._post_stream("/chat/completions", body, timeout, lambda t: on_text(model, t))
                except urllib.error.HTTPError as e:
                    if e.code != 400 or not tools:
                        raise
                    body.pop("stream", None)  # (0.10.0) a service that won't stream with tools: once without
                    data = self._post("/chat/completions", body, timeout)
            else:
                data = self._post("/chat/completions", body, timeout)
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")
            detail = body[:500]
            secs = time.monotonic() - t0
            if e.code == 429 or RATE_LIMIT.search(detail):
                from kurooto.core.quota import hints

                retry = e.headers.get("Retry-After")
                res = Result(Verdict.RATE_LIMITED, "", secs, detail, int(retry) if retry and retry.isdigit() else None)
                res.usage = {"limit": hints(body, res.retry_after_s)}  # which limit, its number, when it's back
                return res, {}, {}
            if e.code in (401, 403) or AUTH_FAIL.search(detail):
                return Result(Verdict.AUTH, "", secs, detail), {}, {}
            return Result(Verdict.ERROR, "", secs, f"HTTP {e.code}: {detail}"), {}, {}
        except TimeoutError:
            return Result(Verdict.TIMEOUT, "", time.monotonic() - t0, f"no answer in {timeout:.0f}s"), {}, {}
        except (urllib.error.URLError, OSError, ValueError) as e:
            return Result(Verdict.ERROR, "", time.monotonic() - t0, f"{type(e).__name__}: {e}"), {}, {}
        except Exception as e:  # e.g. http.client.IncompleteRead (a connection cut mid-answer), which isn't an OSError
            return Result(Verdict.ERROR, "", time.monotonic() - t0, f"{type(e).__name__}: {e}"[:500]), {}, {}
        secs = time.monotonic() - t0
        try:
            msg = dict(data["choices"][0].get("message") or {})
        except (KeyError, IndexError, TypeError, AttributeError):
            return Result(Verdict.ERROR, "", secs, f"unexpected reply: {str(data)[:300]}"), {}, {}
        msg["_secs"] = secs
        msg["_model"] = str(data.get("model") or model or "")  # the model that answered (the run receipt names it)
        return None, msg, data.get("usage") or {}

    def complete(self, prompt: str, system: str = "", effort: str = "low", timeout: int = 60) -> Result:
        msgs = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
        return self.chat(msgs, effort, timeout)

    def run(self, task: Task) -> Result:
        msgs = ([{"role": "system", "content": task.context}] if task.context else []) + [
            {"role": "user", "content": with_pictures(task.prompt, task.images)}
        ]
        if not task.tools or not task.run_tool:
            return self.chat(msgs, task.effort, task.timeout_s, on_text=task.on_text, model=task.model)
        decl = [declaration(t) for t in task.tools]
        t0 = time.monotonic()
        usage: dict = {}
        used: list[str] = []

        def left() -> float:
            return task.timeout_s - (time.monotonic() - t0)

        def stopped() -> bool:
            return task.stop is not None and task.stop.is_set()

        most = task.rounds or MAX_ROUNDS
        for rnd in range(most + 1):
            if stopped():  # cancelled, or ended by the queue's watchdog: no more requests or tools
                return Result(Verdict.CANCELLED, "", time.monotonic() - t0, "stopped")
            if left() < 5:
                return Result(Verdict.TIMEOUT, "", time.monotonic() - t0, "ran out of time while using tools")
            final = rnd == most
            if compact(msgs, task.compact_chars):
                usage["compacted"] = usage.get("compacted", 0) + 1
            if final:  # enough: an answer from what it has, with tools still declared but not allowed
                msgs.append({"role": "user", "content": ENOUGH})
            # (0.10.0) each round's text as it's written, under its own key: one before a tool call isn't the answer
            say = (lambda k, t, rnd=rnd: task.on_text(f"{k}:{rnd}", t)) if task.on_text is not None else None
            res, msg, u = self._turn(
                msgs, task.effort, left(), decl, "none" if final else "", on_text=say, model=task.model
            )
            if (
                res is not None
                and res.verdict == Verdict.RATE_LIMITED
                and (res.retry_after_s or 30) <= 60 < left()
                and (res.usage.get("limit") or {}).get("per") != "day"  # the day's limit doesn't come back in a minute
            ):
                time.sleep(res.retry_after_s or 30)  # free tiers allow a few requests a minute; one wait, then retry
                res, msg, u = self._turn(msgs, task.effort, left(), decl, "none" if final else "", model=task.model)
            if res is not None and rnd == 0 and res.verdict == Verdict.ERROR and NO_TOOLS.search(res.detail):
                r = self.chat(msgs, task.effort, left(), model=task.model)  # this model can't use tools: answer without
                r.seconds, r.usage = time.monotonic() - t0, {**r.usage, "tools": "unsupported"}
                return r
            if res is not None:
                res.seconds = time.monotonic() - t0
                res.usage = {**usage, "tool_calls": len(used)}
                res.model = res.model or self.models.get(task.effort) or self.models.get("medium") or ""
                return res
            model = msg.get("_model") or ""
            for k, v in u.items():
                if isinstance(v, int):
                    usage[k] = usage.get(k, 0) + v
            if u.get("note"):  # answered by another model of the family (its own limit): the answer says so
                usage["note"] = u["note"]
            calls = [dict(c) for c in (msg.get("tool_calls") or []) if isinstance(c, dict)]
            if not calls or final:
                text = (msg.get("content") or "").strip()
                usage.update(tool_calls=len(used), tools_used=sorted(set(used)))
                if not text and calls:
                    return Result(Verdict.ERROR, "", time.monotonic() - t0, f"still calling tools after {rnd} rounds")
                return Result(
                    Verdict.OK if text else Verdict.EMPTY, text, time.monotonic() - t0, usage=usage, model=model
                )
            for i, c in enumerate(calls):
                c["id"] = c.get("id") or f"call_{rnd}_{i}"  # some local servers leave it out
            msgs.append({"role": "assistant", "content": msg.get("content") or None, "tool_calls": calls})
            for c in calls:
                if stopped():
                    return Result(Verdict.CANCELLED, "", time.monotonic() - t0, "stopped")
                fn = c.get("function") or {}
                name, raw = str(fn.get("name") or ""), fn.get("arguments")
                try:
                    args = raw if isinstance(raw, dict) else json.loads(raw or "{}")
                except ValueError:
                    args = None
                if not isinstance(args, dict):
                    out = f"Error: the arguments for {name} weren't a JSON object. Call it again with valid JSON."
                else:
                    used.append(name)
                    out = task.run_tool(name, args)
                content = out if isinstance(out, str) else json.dumps(out, ensure_ascii=False, default=str)
                msgs.append({"role": "tool", "tool_call_id": c["id"], "content": content[:20000]})
        return Result(Verdict.ERROR, "", time.monotonic() - t0, f"stopped after {most} rounds of tool calls")


KEEP_WHOLE = 4  # (0.10.3) the latest tool results that are never shortened
SHORT = 1000  # what's left of an older one


def compact(msgs: list[dict], limit: int) -> int:
    """(0.10.3, jobs.compact_tools) A long tool loop stays within `limit` characters: the oldest tool results beyond
    the latest KEEP_WHOLE are cut to their first SHORT characters with a line saying so (the AI can call the tool
    again). The number shortened."""
    if limit <= 0:
        return 0

    def size() -> int:
        return sum(len(m["content"]) if isinstance(m.get("content"), str) else 0 for m in msgs)

    tools = [i for i, m in enumerate(msgs) if m.get("role") == "tool"][:-KEEP_WHOLE]
    n = 0
    for i in tools:
        if size() <= limit:
            break
        c = msgs[i].get("content")
        if isinstance(c, str) and len(c) > SHORT + 200 and not c.endswith(TRIMMED_END):
            msgs[i]["content"] = c[:SHORT] + f"\n[… {len(c) - SHORT} more characters" + TRIMMED_END
            n += 1
    return n


TRIMMED_END = " left out to keep this run within its context; call the tool again if you need them]"


def declaration(t) -> dict:
    """A tool as an OpenAI-style function. No "parameters" when it takes none: Gemini refuses an empty object."""
    from kurooto.core.tools import schema

    fn = {"name": t.name, "description": t.description}
    if t.params:
        fn["parameters"] = schema(t)
    return {"type": "function", "function": fn}
