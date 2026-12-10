"""Evals (0.10.3, jobs.scripts): the same set of prompts on two or more AIs (or two prompt versions), checked and side
by side, so a switch of AI, model or instructions is decided on your own tasks instead of a hunch.

    kurooto eval SET.json --brains agy,claude[:model],gemini [--no-tools] [--judge BRAIN] [--project P]

A set is a JSON list of cases: {"name"?, "prompt", "expect"?: {"contains": [...], "not": [...], "regex": "..."}}.
Each case runs on each AI as one quiet request (web/tools_api.py run, as `kurooto ask --json`); its answer is checked
by the expect rules, and with --judge another AI grades it from 0 to 10 against "expect.rubric" (or "is it correct and
useful"). The report (<state>/evals/<time>.md, and printed) is a table: per case and AI, pass/fail, the judge's score
and the seconds, then each AI's totals. Nothing new leaves: each request goes to the AI it names."""

from __future__ import annotations

import json
import re
import time
from pathlib import Path

JUDGE = (
    "Grade an AI's answer. Reply with one line: SCORE: <0-10>, then one short reason.\n\nWhat a good answer does: "
    "{rubric}\n\nThe task:\n{prompt}\n\nThe answer:\n{answer}"
)


def load(path: Path) -> list[dict]:
    """The cases of a set, or ValueError saying what's wrong."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, list) or not data:
        raise ValueError("a set is a JSON list of cases")
    out = []
    for i, c in enumerate(data, 1):
        if not isinstance(c, dict) or not str(c.get("prompt") or "").strip():
            raise ValueError(f"case {i} has no prompt")
        exp = c.get("expect") if isinstance(c.get("expect"), dict) else {}
        out.append({"name": str(c.get("name") or f"case {i}")[:60], "prompt": str(c["prompt"]), "expect": exp})
    return out


def check(answer: str, expect: dict) -> tuple[bool | None, str]:
    """(passed, why) by the expect rules; (None, "") when the case has none."""
    a = str(answer or "")
    low = a.lower()
    rules = 0
    for w in expect.get("contains") or []:
        rules += 1
        if str(w).lower() not in low:
            return False, f"missing “{w}”"
    for w in expect.get("not") or []:
        rules += 1
        if str(w).lower() in low:
            return False, f"has “{w}”"
    if expect.get("regex"):
        rules += 1
        try:
            if not re.search(str(expect["regex"]), a, re.S):
                return False, "doesn't match the pattern"
        except re.error:
            return False, "the case's pattern is broken"
    return (True, "") if rules else (None, "")


def score(text: str) -> float | None:
    m = re.search(r"SCORE:\s*(\d+(?:\.\d+)?)", str(text or ""), re.I)
    return max(0.0, min(10.0, float(m[1]))) if m else None


def brains(spec: str) -> list[tuple[str, str]]:
    """ "agy,claude:opus" -> [("agy", ""), ("claude", "opus")]."""
    out = []
    for b in str(spec or "").split(","):
        b = b.strip()
        if b:
            name, _, model = b.partition(":")
            out.append((name, model))
    return out


def report(rows: list[dict], names: list[str]) -> str:
    """The Markdown report: a row per case, a column per AI, then the totals."""
    head = "| case | " + " | ".join(names) + " |\n|---|" + "---|" * len(names)
    lines = [head]
    for case in dict.fromkeys(r["case"] for r in rows):
        cells = []
        for n in names:
            r = next((x for x in rows if x["case"] == case and x["brain"] == n), None)
            if r is None:
                cells.append("")
                continue
            mark = {True: "pass", False: "FAIL", None: "·"}[r["passed"]] if r["ok"] else "error"
            extra = (f" {r['score']:.0f}/10" if r.get("score") is not None else "") + (
                f" {r['seconds']:.0f}s" if r.get("seconds") else ""
            )
            cells.append(mark + extra + (f" ({r['why']})" if r.get("why") else ""))
        lines.append(f"| {case} | " + " | ".join(cells) + " |")
    totals = []
    for n in names:
        mine = [r for r in rows if r["brain"] == n]
        checked = [r for r in mine if r["passed"] is not None]
        passed = sum(1 for r in checked if r["passed"])
        scores = [r["score"] for r in mine if r.get("score") is not None]
        secs = [r["seconds"] for r in mine if r.get("seconds")]
        totals.append(
            f"- **{n}**: {passed}/{len(checked)} passed"
            + (f", judge {sum(scores) / len(scores):.1f}/10" if scores else "")
            + (f", {sum(secs) / len(secs):.0f} s a case" if secs else "")
            + (f", {sum(1 for r in mine if not r['ok'])} failed to answer" if any(not r["ok"] for r in mine) else "")
        )
    return "\n".join(lines) + "\n\n" + "\n".join(totals) + "\n"


def save(state: Path, set_name: str, text: str) -> Path:
    d = state / "evals"
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"{time.strftime('%Y%m%d-%H%M%S')}-{re.sub(r'[^\w-]+', '-', set_name)[:40]}.md"
    f.write_text(f"# Eval: {set_name}\n\n{text}", encoding="utf-8")
    return f
