"""What Kurooto writes, on its terminal screen: Markdown with tables, code and (0.16.5) LaTeX drawn in characters
(maths.py). Used for messages and for the pages' details.
"""

from __future__ import annotations

import re
import textwrap

from markdown_it import MarkdownIt
from textual.content import Content
from textual.geometry import Size
from textual.widgets import Markdown
from textual.widgets.markdown import MarkdownBlock

from kurooto.tui import maths


def soft(text: str) -> str:
    """Kurooto's messages keep their line breaks (Markdown would join the lines)."""
    out, fence, lines = [], False, str(text or "").split("\n")
    for i, ln in enumerate(lines):
        if ln.lstrip().startswith(chr(96) * 3):
            fence = not fence
        elif (
            not fence and ln.strip() and i + 1 < len(lines) and lines[i + 1].strip() and not ln.lstrip().startswith("|")
        ):
            ln += "  "
        out.append(ln)
    return "\n".join(out)


def parser() -> MarkdownIt:
    """Markdown with tables and maths; only a whole address is a link (notes.md is a file, not a site in Moldova)."""
    md = MarkdownIt("gfm-like")
    if md.linkify is not None:
        md.linkify.set({"fuzzy_link": False, "fuzzy_email": False})
    maths.plugin(md)
    return md


FORMULA = re.compile(
    r"\$\$(.+?)\$\$|\\\[(.+?)\\\]|\\\((.+?)\\\)|(?<![\w$\\])\$(?=\S)([^$\n]+?)(?<=\S)\$(?![\w$])", re.S
)


def typed(text: str) -> str:
    """Your own message: exactly what you typed, with its formulas readable."""
    return FORMULA.sub(lambda m: maths.inline(next(g for g in m.groups() if g is not None)) or m[0], str(text or ""))


class Formula(MarkdownBlock):
    """A formula on its own, laid out for the width there is; what can't be read is shown as it was written."""

    def lines(self, width: int) -> list[str]:
        if getattr(self, "_at", None) != width:
            tex = self._token.content.strip()
            raw = [x for ln in tex.split("\n") for x in textwrap.wrap(ln, max(8, width)) or [""]]
            self._at, self._lines = width, maths.display(tex, width) or raw
        return self._lines

    def get_content_width(self, container: Size, viewport: Size) -> int:
        return container.width

    def get_content_height(self, container: Size, viewport: Size, width: int) -> int:
        return len(self.lines(width))

    def render(self) -> Content:
        return Content("\n".join(self.lines(self.content_size.width or 80)))


class Words(Markdown):
    def __init__(self, text: str = "", **kw):
        super().__init__(text, open_links=False, parser_factory=parser, **kw)

    def unhandled_token(self, token) -> MarkdownBlock | None:
        return Formula(self, token) if token.type == "math_block" else None
