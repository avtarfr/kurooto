"""Kurooto's own messages, set in Markdown (notify.markdown, 0.16.1).

Its features write plain text: a line ending in a colon over a list, "Label: words", times, /commands. The phone app,
the dashboard's Chat and the terminal all draw Markdown, so in the chat that text gets the marks a person would have
given it: headings and labels in bold, times first, commands and file names as code, a wall of sentences in short
paragraphs. No word is added, taken out or moved. A line that has marks of its own (an AI wrote it) stays as it is, and
so do code blocks and links.

Only the chat's copy: a notification, a call and the voice get the text as it was written."""

from __future__ import annotations

import re

MARKED = re.compile(r"\*\*|`|^\s*(?:#{1,6}\s|>|\|)|\]\(https?://")
FENCE = re.compile(r"^\s*```")
ITEM = re.compile(r"^(\s*)([-•*]|\d{1,3}[.)])\s+(\S.*)$")
OVER = re.compile(r"^([^\s(:][^(:]{1,56}?)(\s*\([^()]*\))?:$")  # "Your open doubts (3):", a heading over what follows
BARE = re.compile(r"^[A-Z0-9][^.!?;:,()/]{1,40}$")  # a short line alone over others: a heading without its colon
TIME = re.compile(r"^(\d{1,2}:\d{2}(?:\s?[–-]\s?\d{1,2}:\d{2})?)(?=[\s,:]|$)")
LABEL = re.compile(r"^([A-Z0-9][^:.!?;,()/\"“”]{1,38}):(\s+)(?=\S)")
LINK = re.compile(r"https?://\S+")
COMMAND = re.compile(r"(?<![\w/.:~<])/[a-z][a-z_]{1,20}(?![\w/>-]|\.\w)")
PATH = re.compile(
    r"(?<![\w/.:(\[~-])(?:~?/)?(?:[\w.-]+/)+[\w.-]+\.(?:md|pdf|tex|py|txt|json|csv|ipynb|png|jpe?g|zip|html|log|toml|sh)\b"
)
ASIDE = re.compile(r"^([^\n()]{8,160}?)\s*\(([^()\n]+(?:;[^()\n]+)+)\)([.:]?)\s*(.*)$", re.S)
STOP = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"“])")
SHORT = re.compile(r"(?:\b(?:Prof|Dr|Mr|Ms|Mrs|St|vs|etc|approx|No|Fig|Ch|pp|p|e\.g|i\.e|a\.m|p\.m)|\b[A-Z])\.$")
WALL = 240  # a paragraph longer than this, of three sentences or more, is broken up


def dress(text: str) -> str:
    """The same words in Markdown."""
    t = (text or "").replace("\r\n", "\n").strip()
    if not t:
        return text or ""
    if "\n" not in t and not MARKED.search(t):
        t = _aside(t)
    lines, out, fenced = t.split("\n"), [], False
    for i, line in enumerate(lines):
        if FENCE.match(line):
            fenced = not fenced
        if fenced or FENCE.match(line) or MARKED.search(line) or not line.strip():
            out.append(line.rstrip())
            continue
        before = lines[i - 1].strip() if i else ""
        after = lines[i + 1].strip() if i + 1 < len(lines) else ""
        out.extend(_line(line.rstrip(), before, after, many=len(lines) > 2))
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()


def _line(line: str, before: str, after: str, many: bool) -> list[str]:
    if m := ITEM.match(line):
        mark = "-" if m[2] in "•*" else m[2]
        return [f"{m[1]}{mark} {_lead(m[3])}"]
    s = line.strip()
    gap = [""] if before else []
    if after and (m := OVER.match(s)):
        return [*gap, f"**{m[1]}**{m[2] or ''}"]
    if after and many and not before and BARE.match(s) and len(s.split()) <= 6 and not ITEM.match(s):
        return [f"**{s}**"]
    got = _lead(s)
    if len(s) > WALL:
        return "\n\n".join(_paragraphs(got)).split("\n")
    return [got]


def _lead(s: str) -> str:
    """A time or a label at the start in bold; commands and file names as code."""
    if m := TIME.match(s):
        return f"**{m[1]}**{_code(s[m.end() :])}"
    m = LABEL.match(s)
    if m and len(m[1].split()) <= 5:
        return f"**{m[1]}:**{m[2]}{_code(s[m.end() :])}"
    return _code(s)


def _code(s: str) -> str:
    out, at = [], 0
    for m in [*LINK.finditer(s), None]:  # a link is left as it is
        part = s[at : m.start() if m else len(s)]
        part = PATH.sub(lambda x: f"`{x[0]}`", part)
        # the pieces between the file names just marked: a command never sits inside one
        bits = part.split("`")
        bits[::2] = [COMMAND.sub(lambda x: f"`{x[0]}`", b) for b in bits[::2]]
        out.append("`".join(bits))
        if m:
            out.append(m[0])
            at = m.end()
    return "".join(out)


def _aside(t: str) -> str:
    """ "3 problems need a look (this; that; the other). What to do." with its bracket as a list."""
    m = ASIDE.match(t)
    if not m or len(t) < 120:
        return t
    parts = [p.strip() for p in m[2].split(";") if p.strip()]
    if len(parts) < 2 or sum(map(len, parts)) < 60:
        return t
    rest = m[4].strip()
    return f"{m[1].rstrip(' :')}:\n" + "\n".join(f"- {p}" for p in parts) + (f"\n\n{rest}" if rest else "")


def _paragraphs(s: str) -> list[str]:
    """Two sentences or so to a paragraph; the first stands alone when it's a sentence that says it all."""
    parts: list[str] = []
    for p in STOP.split(s):
        if parts and SHORT.search(parts[-1]):
            parts[-1] += f" {p}"
        else:
            parts.append(p)
    if len(parts) < 3:
        return [s]
    out, cur = [parts[0]], ""
    for p in parts[1:]:
        if cur and len(cur) + len(p) > 200:
            out.append(cur)
            cur = p
        else:
            cur = f"{cur} {p}" if cur else p
    return [*out, cur] if cur else out
