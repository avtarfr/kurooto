"""Web search for every AI (0.10.3, chat.web_search, off): a `web_search` tool that answers from Google Search through
your own Gemini key (Gemini's "grounding with Google Search"), with the pages it used. Agent programs (agy, Claude
Code) search the web themselves; this gives the same to the API AIs (a Gemini key, Ollama, another service), which
otherwise can only read pages you name.

    web_search(query)   one request to Gemini's generateContent with the google_search tool; the answer, then up to
                        SOURCES_MAX sources (title, address). Read-only: no tap.

What leaves: the query (written by the AI from your message) goes to Google with your Gemini key, like any Gemini
request; it counts against that key's free limits. Off by default because it's a new kind of request. Turned on, it
still needs the Gemini key (Settings → AI); without one the tool isn't offered."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import TYPE_CHECKING

from kurooto.core import egress
from kurooto.modules.calls.tools import Tool, arg

if TYPE_CHECKING:
    from kurooto.app import App

BASE = "https://generativelanguage.googleapis.com/v1beta/models"
SOURCES_MAX = 8
ANSWER_MAX = 6000


def on(app: App) -> bool:
    return bool(app.settings.get("chat.web_search")) and bool(app.secrets.get("gemini.api_key"))


def search(app: App, query: str, timeout: float = 60.0) -> str:
    query = " ".join(str(query or "").split())[:500]
    if not query:
        return "Search for what? Give a query."
    if not on(app):
        return "Web search is off (Settings: chat.web_search), or there's no Gemini key."
    model = str(app.settings.get("chat.web_search_model") or "gemini-flash-latest")
    body = {
        "contents": [{"role": "user", "parts": [{"text": query}]}],
        "tools": [{"google_search": {}}],
        "generationConfig": {"maxOutputTokens": 1500},
    }
    req = urllib.request.Request(  # noqa: S310 (a fixed https address)
        f"{BASE}/{model}:generateContent",
        json.dumps(body).encode(),
        {"Content-Type": "application/json", "x-goog-api-key": app.secrets.get("gemini.api_key") or ""},
        method="POST",
    )
    try:
        with egress.urlopen(req, "web search", timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return f"The search failed: Gemini said {e.code}" + (" (its limit for now)" if e.code == 429 else "") + "."
    except (OSError, ValueError) as e:
        return f"The search failed: {type(e).__name__}."
    app.events.emit("web_search", chars=len(query))
    cand = (data.get("candidates") or [{}])[0]
    text = "".join(p.get("text", "") for p in (cand.get("content") or {}).get("parts") or [] if isinstance(p, dict))
    meta = cand.get("groundingMetadata") or {}
    seen, sources = set(), []
    for c in meta.get("groundingChunks") or []:
        web = c.get("web") if isinstance(c, dict) else None
        if isinstance(web, dict) and web.get("uri") and web["uri"] not in seen:
            seen.add(web["uri"])
            sources.append(f"- {web.get('title') or 'a page'}: {web['uri']}")
    if not text.strip():
        return "The search came back empty."
    out = text.strip()[:ANSWER_MAX]
    if sources:
        out += "\n\nSources (cite them when you use this):\n" + "\n".join(sources[:SOURCES_MAX])
    if meta.get("webSearchQueries"):
        out += "\n(searched for: " + "; ".join(str(q) for q in meta["webSearchQueries"][:3]) + ")"
    return out


def tools(app: App) -> list[Tool]:
    if not on(app):
        return []
    return [
        Tool(
            "web_search",
            "Search the web (Google, through their Gemini key) for current facts, news, documentation, prices or "
            "anything not in their notes. Returns an answer with the pages it came from; cite them.",
            lambda a: search(app, str(a.get("query") or "")),
            {"query": arg("what to search for, as a search query")},
            ("query",),
            writes=False,
            hint="For anything current or outside their notes, web_search, and say where it came from.",
        )
    ]
