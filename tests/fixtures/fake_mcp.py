"""A tiny MCP server over stdin/stdout for tests/unit/test_mcphub.py: tools `add` (read-only) and `write_note` (may
change things), and `crash` which ends the program. Logs each call's name to FAKE_MCP_LOG when set."""

import json
import os
import sys

TOOLS = [
    {
        "name": "add",
        "description": "Add two numbers.",
        "annotations": {"readOnlyHint": True},
        "inputSchema": {
            "type": "object",
            "properties": {"a": {"type": "number"}, "b": {"type": "number"}},
            "required": ["a", "b"],
        },
    },
    {
        "name": "write_note",
        "description": "Write a note.",
        "inputSchema": {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]},
    },
    {"name": "crash", "description": "End the program.", "inputSchema": {"type": "object", "properties": {}}},
]


def say(msg):
    sys.stdout.write(json.dumps(msg) + "\n")
    sys.stdout.flush()


for line in sys.stdin:
    m = json.loads(line)
    if "id" not in m:
        continue
    method, p = m.get("method"), m.get("params") or {}
    if method == "initialize":
        say(
            {
                "jsonrpc": "2.0",
                "id": m["id"],
                "result": {
                    "protocolVersion": p.get("protocolVersion"),
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "fake", "version": "1"},
                },
            }
        )
    elif method == "tools/list":
        say({"jsonrpc": "2.0", "id": m["id"], "result": {"tools": TOOLS}})
    elif method == "tools/call":
        if os.environ.get("FAKE_MCP_LOG"):
            with open(os.environ["FAKE_MCP_LOG"], "a") as f:
                f.write(p["name"] + " " + os.environ.get("FAKE_TOKEN", "") + "\n")
        if p["name"] == "crash":
            sys.exit(0)
        a = p.get("arguments") or {}
        text = str(a.get("a", 0) + a.get("b", 0)) if p["name"] == "add" else f"wrote {a.get('text')}"
        say({"jsonrpc": "2.0", "id": m["id"], "result": {"content": [{"type": "text", "text": text}]}})
    else:
        say({"jsonrpc": "2.0", "id": m["id"], "error": {"code": -32601, "message": "no such method"}})
