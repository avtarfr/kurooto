"""Web search for every AI (0.10.3; core/websearch.py): off by default and without a Gemini key; on, one request to
Gemini's generateContent with the google_search tool, the key in a header (never the address), and the answer with
its sources; failures say so. Gemini is faked."""

from __future__ import annotations

import io
import json

from kurooto.core import egress, websearch
from kurooto.core.tools import agent_tools, run_tool


class Answer(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def fake(monkeypatch, payload=None, error=None):
    sent = []

    def urlopen(req, feature, timeout=30, own=False, opener=None):
        sent.append(req)
        if error:
            raise error
        return Answer(json.dumps(payload).encode())

    monkeypatch.setattr(egress, "urlopen", urlopen)
    return sent


GROUNDED = {
    "candidates": [{
        "content": {"parts": [{"text": "The 2026 Fields Medal went to four mathematicians."}]},
        "groundingMetadata": {
            "webSearchQueries": ["fields medal 2026"],
            "groundingChunks": [{"web": {"uri": "https://example.org/a", "title": "Example A"}},
                                {"web": {"uri": "https://example.org/a", "title": "Example A"}},
                                {"web": {"uri": "https://example.org/b", "title": "Example B"}}],
        },
    }]
}  # fmt: skip


def test_off_by_default_and_without_a_key(env, monkeypatch):
    app = env.app
    assert "web_search" not in {t.name for t in agent_tools(app)}
    app.settings.set("chat.web_search", True)
    assert "web_search" not in {t.name for t in agent_tools(app)}  # no Gemini key: not offered
    app.secrets.set("gemini.api_key", "k-123")
    assert "web_search" in {t.name for t in agent_tools(app)}


def test_a_search_answers_with_its_sources(env, monkeypatch):
    app = env.app
    app.settings.set("chat.web_search", True)
    app.secrets.set("gemini.api_key", "k-123")
    sent = fake(monkeypatch, GROUNDED)
    out = run_tool(app, "web_search", {"query": "who won the fields medal"})
    assert out.startswith("The 2026 Fields Medal") and "Example A: https://example.org/a" in out
    assert out.count("example.org/a") == 1 and "Example B" in out and "fields medal 2026" in out
    req = sent[0]
    body = json.loads(req.data)
    assert body["tools"] == [{"google_search": {}}] and "who won" in body["contents"][0]["parts"][0]["text"]
    assert "k-123" not in req.full_url and req.get_header("X-goog-api-key") == "k-123"
    assert req.full_url.endswith("/gemini-flash-latest:generateContent")


def test_failures_say_so(env, monkeypatch):
    import urllib.error

    app = env.app
    app.settings.set("chat.web_search", True)
    app.secrets.set("gemini.api_key", "k")
    fake(monkeypatch, error=urllib.error.HTTPError("u", 429, "limit", {}, None))
    assert "429" in websearch.search(app, "x") and "limit" in websearch.search(app, "x")
    fake(monkeypatch, {"candidates": [{"content": {"parts": []}}]})
    assert websearch.search(app, "x") == "The search came back empty."
    assert "Search for what" in websearch.search(app, "  ")
