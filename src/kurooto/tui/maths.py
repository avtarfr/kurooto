r"""LaTeX in a terminal (0.16.5): formulas laid out in characters, so maths can be read on Kurooto's screen.

    inline(tex)          one line, for maths inside a sentence: x_i^2 is xᵢ², a fraction is a/b
    display(tex, width)  the lines of a formula on its own: fractions, roots, sums with their limits, matrices and
                         cases drawn over several lines, broken at a relation or a sign when it's wider than width
    plugin(md)           teaches markdown-it the ways AIs write maths: $..$, $$..$$, \(..\), \[..\], \begin{align}..
                         and a "math" fence

Both give None for what they can't read; the screen then shows the LaTeX as it was written, so nothing is ever lost.
Pure text: no LaTeX program is run, and nothing in a message can reach a file or a command.
"""

from __future__ import annotations

import re
import textwrap
from dataclasses import dataclass, field

from rich.cells import cell_len

LONGEST, DEEPEST = 6000, 60


def _pairs(s: str) -> dict[str, str]:
    it = s.split()
    return dict(zip(it[::2], it[1::2], strict=True))


GREEK = _pairs(
    "alpha α beta β gamma γ delta δ epsilon ϵ varepsilon ε zeta ζ eta η theta θ vartheta ϑ iota ι kappa κ lambda λ "
    "mu μ "
    "nu ν xi ξ omicron ο pi π varpi ϖ rho ρ varrho ϱ sigma σ varsigma ς tau τ upsilon υ phi ϕ varphi φ chi χ psi ψ "
    "omega ω Gamma Γ Delta Δ Theta Θ Lambda Λ Xi Ξ Pi Π Sigma Σ Upsilon Υ Phi Φ Psi Ψ Omega Ω"
)
PLAIN = _pairs(
    "infty ∞ partial ∂ nabla ∇ hbar ℏ ell ℓ Re ℜ Im ℑ aleph ℵ emptyset ∅ varnothing ∅ forall ∀ exists ∃ nexists ∄ "
    "neg ¬ "
    "lnot ¬ top ⊤ bot ⊥ angle ∠ triangle △ square □ Box □ blacksquare ■ qed □ prime ′ dagger † ddagger ‡ star ⋆ "
    "ldots … "
    "dots … cdots ⋯ dotsc … dotsb ⋯ vdots ⋮ ddots ⋱ degree ° checkmark ✓ imath ı jmath ȷ surd √ complement ∁ S § P ¶ "
    "clubsuit ♣ diamondsuit ♢ heartsuit ♡ spadesuit ♠ flat ♭ sharp ♯ natural ♮ wp ℘ mho ℧ eth ð"
)
RELS = _pairs(
    "le ≤ leq ≤ leqslant ≤ ge ≥ geq ≥ geqslant ≥ ne ≠ neq ≠ ll ≪ gg ≫ approx ≈ approxeq ≊ sim ∼ simeq ≃ cong ≅ equiv ≡ "
    "propto ∝ asymp ≍ doteq ≐ coloneqq ≔ eqqcolon ≕ triangleq ≜ in ∈ notin ∉ ni ∋ subset ⊂ subseteq ⊆ subsetneq ⊊ "
    "supset ⊃ supseteq ⊇ supsetneq ⊋ sqsubseteq ⊑ prec ≺ preceq ⪯ succ ≻ succeq ⪰ perp ⊥ parallel ∥ mid ∣ nmid ∤ "
    "vdash ⊢ dashv ⊣ models ⊨ vDash ⊨ to → rightarrow → gets ← leftarrow ← leftrightarrow ↔ Rightarrow ⇒ Leftarrow ⇐ "
    "Leftrightarrow ⇔ implies ⟹ impliedby ⟸ iff ⟺ mapsto ↦ longmapsto ⟼ longrightarrow ⟶ longleftarrow ⟵ "
    "Longrightarrow ⟹ Longleftrightarrow ⟺ hookrightarrow ↪ hookleftarrow ↩ twoheadrightarrow ↠ rightharpoonup ⇀ "
    "rightleftharpoons ⇌ rightsquigarrow ⇝ leadsto ⇝ uparrow ↑ downarrow ↓ updownarrow ↕ Uparrow ⇑ Downarrow ⇓ "
    "nearrow ↗ searrow ↘ nwarrow ↖ swarrow ↙ lesssim ≲ gtrsim ≳ colon : bowtie ⋈ therefore ∴ because ∵"
)
BINS = _pairs(
    "pm ± mp ∓ times × div ÷ cdot · ast ∗ circ ∘ bullet • cap ∩ cup ∪ sqcap ⊓ sqcup ⊔ setminus ∖ smallsetminus ∖ "
    "wedge ∧ "
    "land ∧ vee ∨ lor ∨ oplus ⊕ ominus ⊖ otimes ⊗ oslash ⊘ odot ⊙ uplus ⊎ rtimes ⋊ ltimes ⋉ wr ≀ amalg ⨿ diamond ⋄"
)
LIMITS = _pairs(  # their scripts go above and below when there's room
    "sum ∑ prod ∏ coprod ∐ bigcup ⋃ bigcap ⋂ bigsqcup ⨆ bigvee ⋁ bigwedge ⋀ bigoplus ⨁ bigotimes ⨂ bigodot ⨀ lim lim "
    "limsup lim␣sup liminf lim␣inf max max min min sup sup inf inf argmax arg␣max argmin arg␣min det det gcd gcd Pr Pr"
)
INTS = _pairs("int ∫ iint ∬ iiint ∭ oint ∮ oiint ∯")
FUNCS = set(
    "log ln lg exp sin cos tan cot sec csc sinh cosh tanh coth arcsin arccos arctan arg deg dim hom ker tr rank span "
    "sgn sign diag vol supp softmax id".split()
)
OPEN = _pairs("langle ⟨ lfloor ⌊ lceil ⌈ lvert | lVert ‖ lbrace { lbrack [ lparen ( ulcorner ⌜ llbracket ⟦")
CLOSE = _pairs("rangle ⟩ rfloor ⌋ rceil ⌉ rvert | rVert ‖ rbrace } rbrack ] rparen ) urcorner ⌝ rrbracket ⟧")
SPACE = {**dict.fromkeys((",", ":", ";", " ", ">", "thinspace", "enspace", "space"), 1), "!": 0, "quad": 2, "qquad": 4}
IGNORED = set(
    "displaystyle textstyle scriptstyle scriptscriptstyle limits nolimits nonumber notag big Big bigg Bigg bigl "
    "bigr Bigl "
    "Bigr biggl biggr Biggl Biggr bigm Bigm biggm Biggm centering hline allowbreak noindent bf rm it cal "
    "mathstrut strut "
    "relax protect".split()
)
WORDS = set("text textrm textbf textit textsf texttt textnormal mathrm mathsf mathtt mathit mathbf mathop mbox hbox "
            "operatorname boldsymbol bm pmb mathnormal emph label".split())  # fmt: skip
BB = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ1", "𝔸𝔹ℂ𝔻𝔼𝔽𝔾ℍ𝕀𝕁𝕂𝕃𝕄ℕ𝕆ℙℚℝ𝕊𝕋𝕌𝕍𝕎𝕏𝕐ℤ𝟙", strict=True))
CAL = dict(zip("BEFHILMRego", "ℬℰℱℋℐℒℳℛℯℊℴ", strict=True))
MARKS = {
    "hat": "̂", "widehat": "̂", "bar": "̄", "tilde": "̃", "widetilde": "̃", "vec": "⃗",
    "dot": "̇", "ddot": "̈", "check": "̌", "breve": "̆", "acute": "́", "grave": "̀", "mathring": "̊",
}  # fmt: skip
SUP = dict(zip(
    "0123456789+−-=()abcdefghijklmnoprstuvwxyzABDEGHIJKLMNOPRTUVWαβγδθϕφχ⊤′*∗†∘°",
    "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁻⁼⁽⁾ᵃᵇᶜᵈᵉᶠᵍʰⁱʲᵏˡᵐⁿᵒᵖʳˢᵗᵘᵛʷˣʸᶻᴬᴮᴰᴱᴳᴴᴵᴶᴷᴸᴹᴺᴼᴾᴿᵀᵁⱽᵂᵅᵝᵞᵟᶿᵠᵠᵡᵀ′**†°°",
    strict=True,
))  # fmt: skip
SUB = dict(zip("0123456789+−-=()aehijklmnoprstuvxβγρϕφχ,", "₀₁₂₃₄₅₆₇₈₉₊₋₋₌₍₎ₐₑₕᵢⱼₖₗₘₙₒₚᵣₛₜᵤᵥₓᵦᵧᵨᵩᵩᵪ,", strict=True))
TALL = {  # a bracket over several lines: only, top, middle, bottom (and the waist of a brace)
    "(": "⎛⎜⎝", ")": "⎞⎟⎠", "[": "⎡⎢⎣", "]": "⎤⎥⎦", "{": "⎧⎪⎩⎨", "}": "⎫⎪⎭⎬", "|": "│││", "‖": "║║║",
    "⌊": "⎢⎢⎣", "⌋": "⎥⎥⎦", "⌈": "⎡⎢⎢", "⌉": "⎤⎥⎥", "⟨": "╱│╲", "⟩": "╲│╱",
}  # fmt: skip
MATRIX = {"matrix": "", "smallmatrix": "", "pmatrix": "()", "bmatrix": "[]", "Bmatrix": "{}", "vmatrix": "||",
          "Vmatrix": "‖‖", "array": "", "cases": "{", "rcases": " }"}  # fmt: skip
LINED = set("align align* aligned alignat alignat* alignedat split eqnarray eqnarray* gather gather* gathered equation "
            "equation* multline multline* displaymath math".split())  # fmt: skip


class Unread(ValueError):
    """LaTeX this can't lay out."""


# ------------------------------------------------------------------------------------------------------- boxes
@dataclass
class Box:
    rows: list[str]
    base: int = 0  # the line the rest of the formula runs along
    w: int = field(init=False)

    def __post_init__(self):
        self.w = max((cell_len(r) for r in self.rows), default=0)
        self.rows = [r + " " * (self.w - cell_len(r)) for r in self.rows] or [""]

    @property
    def h(self) -> int:
        return len(self.rows)


@dataclass
class Item:
    kind: str  # ord, bin, rel, open, close, punct, op, space; tall: a fraction or a matrix over several lines
    box: Box
    limits: bool = False


def centred(b: Box, w: int, side: str = "c") -> list[str]:
    left = {"l": 0, "r": w - b.w}.get(side, (w - b.w) // 2)
    return [" " * left + r + " " * (w - b.w - left) for r in b.rows]


def stack(*boxes: Box, base: int, side: str = "c") -> Box:
    w = max(b.w for b in boxes)
    return Box([r for b in boxes for r in centred(b, w, side)], base)


def beside(*boxes: Box) -> Box:
    boxes = [b for b in boxes if b.w]
    if not boxes:
        return Box([""])
    up, down = max(b.base for b in boxes), max(b.h - b.base for b in boxes)
    rows = [""] * (up + down)
    for b in boxes:
        top = up - b.base
        for i in range(up + down):
            rows[i] += b.rows[i - top] if 0 <= i - top < b.h else " " * b.w
    return Box(rows, up)


def fence(ch: str, b: Box) -> Box:
    """A bracket as tall as what's in it."""
    if ch in ("", "."):
        return Box([""])
    if b.h == 1 or ch not in TALL:
        return Box([ch])
    top, mid, low, *waist = TALL[ch]
    rows = [top, *[mid] * (b.h - 2), low]
    if waist and b.h > 2:
        rows[b.h // 2] = waist[0]
    return Box(rows, b.base)


def spaced(items: list[Item], tight: bool = False) -> list[tuple[bool, Item]]:
    """Each piece with whether a space goes before it, as TeX does: around relations and signs, after commas and
    names such as log. A sign at the start, or after another sign, belongs to what follows it."""
    out, last = [], None
    for it in items:
        kind = it.kind
        if kind == "bin" and (last is None or last in ("bin", "rel", "open", "punct", "op", "space")):
            kind = "sign"
        gap = False
        if last is not None and last != "space" and kind != "space":
            if not tight:
                gap = kind in ("rel", "bin") or last in ("rel", "bin", "punct")
            gap = gap or (last == "op" and kind not in ("open", "close", "punct"))
            gap = (
                gap
                or (kind in ("op", "tall") and last in ("ord", "close", "tall"))
                or (last == "tall" and kind == "ord")
            )
        out.append((gap, it))
        last = "ord" if kind == "sign" else kind
    return out


def joined(items: list[Item], tight: bool = False) -> Box:
    boxes = []
    for gap, it in spaced(items, tight):
        boxes += [Box([" "])] * gap + [it.box]
    return beside(*boxes)


def small(s: str, table: dict[str, str]) -> str | None:
    """The text in small raised (or lowered) letters, when each of them exists."""
    s = s.replace(" ", "")
    return "".join(table[c] for c in s) if s and all(c in table for c in s) else None


def simple(s: str) -> bool:
    """Short enough to need no brackets in a/b or under a root."""
    return not re.search(r"[ +−/=<>,]", s.strip()[1:]) or bool(re.fullmatch(r"\([^()]*\)", s.strip()))


def wrapped(s: str) -> str:
    return s if simple(s) else f"({s})"


def script(s: str) -> str:
    """A script written after _ or ^ on one line: x_model and x^k, but e^(iπ) and lim_(n→∞)."""
    s = s.strip()
    return s if len(s) < 2 or s.isdecimal() or (s.isascii() and s.isalpha() and len(s) > 2) else f"({s})"


# ------------------------------------------------------------------------------------------------------ reading
class Reader:
    def __init__(self, tex: str, flat: bool):
        self.s, self.i, self.flat, self.deep = tex, 0, flat, 0

    # -- the text
    def peek(self) -> str:
        return self.s[self.i : self.i + 1]

    def skip(self) -> None:
        while self.i < len(self.s) and (self.s[self.i].isspace() or self.s[self.i] == "%"):
            if self.s[self.i] == "%":  # a comment
                end = self.s.find("\n", self.i)
                self.i = len(self.s) if end < 0 else end
            else:
                self.i += 1

    def command(self) -> str:
        """The name after a backslash; the reader stands on the backslash."""
        m = re.compile(r"\\([A-Za-z]+\*?|.)", re.S).match(self.s, self.i)
        if not m:
            raise Unread("a lone backslash")
        self.i = m.end()
        name = m[1]
        if name.endswith("*") and name not in LINED:
            name, self.i = name[:-1], self.i - 1
            if name == "operatorname":
                self.i += 1
        return name

    def looking_at(self) -> str:
        """The next command's name without reading it, or ""."""
        self.skip()
        if self.peek() != "\\":
            return ""
        at = self.i
        name = self.command()
        self.i = at
        return name

    def raw(self) -> str:
        """The next {group} as it's written."""
        self.skip()
        if self.peek() != "{":
            c = self.peek()
            self.i += 1
            return c
        depth, start = 0, self.i + 1
        while self.i < len(self.s):
            c = self.s[self.i]
            if c == "\\":
                self.i += 2
                continue
            depth += (c == "{") - (c == "}")
            self.i += 1
            if not depth:
                return self.s[start : self.i - 1]
        raise Unread("a brace never closed")

    def option(self) -> str | None:
        self.skip()
        if self.peek() != "[":
            return None
        end = self.s.find("]", self.i)
        if end < 0:
            raise Unread("a bracket never closed")
        got, self.i = self.s[self.i + 1 : end], end + 1
        return got

    # -- the pieces
    def sub(self, tex: str, flat: bool | None = None) -> list[Item]:
        r = Reader(tex, self.flat if flat is None else flat)
        r.deep = self.deep + 1
        if r.deep > DEEPEST:
            raise Unread("too deep")
        items = r.items()
        r.skip()
        if r.i < len(r.s):
            raise Unread("something left over")
        return items

    def group(self, flat: bool | None = None, tight: bool = False) -> Box:
        """The next argument: a {group}, a command or one character."""
        self.skip()
        if self.peek() == "{":
            return joined(self.sub(self.raw(), flat), tight)
        if self.peek() == "":
            raise Unread("something is missing")
        keep, self.flat = self.flat, self.flat if flat is None else flat
        try:
            it = self.atom()
        finally:
            self.flat = keep
        return it.box if it else Box([""])

    def items(self, stop: tuple[str, ...] = ()) -> list[Item]:
        """Pieces up to the end, or up to one of the commands (or & and \\) in stop."""
        out: list[Item] = []
        while True:
            self.skip()
            c = self.peek()
            if not c or (c == "&" and c in stop) or (c == "\\" and self.looking_at() in stop):
                return out
            if c == "}":
                raise Unread("a brace too many")
            it = self.atom()
            if it is None:
                continue
            out.append(self.scripts(it))

    def scripts(self, it: Item) -> Item:
        low = high = None
        while True:
            self.skip()
            while self.looking_at() in ("limits", "nolimits"):
                it.limits = self.command() == "limits"
                self.skip()
            c = self.peek()
            if c == "'":
                n = re.compile(r"'+").match(self.s, self.i)
                self.i = n.end()
                high = beside(high or Box([""]), Box(["′" * len(n[0])]))
            elif c == "^":
                self.i += 1
                got = self.group(True, True)
                high = beside(high, got) if high else got
            elif c == "_":
                self.i += 1
                low = self.group(True, True)
            else:
                break
        if low is None and high is None:
            return it
        b = it.box
        if it.limits and not self.flat:
            over, under = [high] if high else [], [low] if low else []
            return Item(it.kind, stack(*over, b, *under, base=b.base + sum(x.h for x in over)))
        lo, hi = low.rows[0] if low else "", high.rows[0] if high else ""
        lo_s, hi_s = small(lo, SUB) if low else "", small(hi, SUP) if high else ""
        if b.h == 1 and lo_s is not None and hi_s is not None:
            return Item(it.kind, Box([b.rows[0] + lo_s + hi_s]))
        if self.flat:
            tail = ""
            if low:
                tail += lo_s if lo_s is not None else "_" + script(lo)
            if high:
                tail += hi_s if hi_s is not None else "^" + script(hi)
            return Item(it.kind, Box([b.rows[0] + tail]))
        w = max(cell_len(lo), cell_len(hi))
        if b.h > 1:  # a tall bracket: beside its top and its bottom
            rows = [" " * w] * b.h
            if high:
                rows[0] = hi_s or hi
            if low:
                rows[-1] = lo_s or lo
            return Item(it.kind, beside(b, Box(rows, b.base)))
        rows = ([hi] if high else []) + [""] + ([lo] if low else [])
        return Item(it.kind, beside(b, Box(rows, 1 if high else 0)))

    def atom(self) -> Item | None:
        self.skip()
        c = self.peek()
        if c == "{":
            items = self.sub(self.raw())
            return Item(items[0].kind if len(items) == 1 else "ord", joined(items))
        if c == "\\":
            return self.named(self.command())
        self.i += 1
        if c in "([":
            return Item("open", Box([c]))
        if c in ")]!":
            return Item("close", Box([c]))
        if c in ",;":
            return Item("punct", Box([c]))
        if c in "=<>:":
            return Item("rel", Box([c]))
        if c in "+-*":
            return Item("bin", Box([{"-": "−", "*": "∗"}.get(c, c)]))
        if c in "^_":  # a script on nothing
            self.i -= 1
            return Item("ord", Box([""]))
        if c == "&":
            return None
        if c == "~":
            return Item("space", Box([" "]))
        m = re.compile(r"[0-9]+(?:\.[0-9]+)?").match(self.s, self.i - 1)
        if m:
            self.i = m.end()
            return Item("ord", Box([m[0]]))
        if c == "$":
            raise Unread("a dollar inside maths")
        return Item("ord", Box([c]))

    def named(self, n: str) -> Item | None:
        for table, kind in (
            (GREEK, "ord"),
            (PLAIN, "ord"),
            (RELS, "rel"),
            (BINS, "bin"),
            (OPEN, "open"),
            (CLOSE, "close"),
        ):
            if n in table:
                return Item(kind, Box([table[n]]))
        if n in LIMITS:
            return Item("op", Box([LIMITS[n].replace("␣", " ")]), limits=True)
        if n in INTS:
            return Item("op", Box([INTS[n]]))
        if n in FUNCS:
            return Item("op", Box([n]))
        if n in SPACE:
            return Item("space", Box([" " * SPACE[n]])) if SPACE[n] else None
        if n in "{}%$#&_":
            return Item({"{": "open", "}": "close"}.get(n, "ord"), Box([n]))
        if n == "|":
            return Item("ord", Box(["‖"]))
        if n in IGNORED:
            return None
        if n in WORDS:
            text = self.raw()
            if n == "label":
                return None
            if n in (
                "boldsymbol",
                "bm",
                "pmb",
                "mathbf",
                "mathrm",
                "mathop",
                "mathit",
                "mathnormal",
                "operatorname",
            ) and ("\\" in text or "^" in text or "_" in text):
                return Item("op" if n == "operatorname" else "ord", joined(self.sub(text)))
            text = re.sub(r"\\([%$#&_{} ])", r"\1", text).replace("~", " ").replace("$", "")
            if n == "operatorname":
                return Item("op", Box([text]), limits="max" in text or "min" in text)
            return Item("ord", Box([text]))
        if n in ("mathbb", "Bbb", "mathds"):
            return Item("ord", Box(["".join(BB.get(x, x) for x in self.raw())]))
        if n in ("mathcal", "mathscr", "mathfrak", "frak"):
            text = self.raw()
            if "\\" in text:
                return Item("ord", joined(self.sub(text)))
            return Item("ord", Box(["".join(CAL.get(x, x) if n != "mathfrak" else x for x in text)]))
        if n in ("frac", "dfrac", "tfrac", "cfrac"):
            return self.frac()
        if n in ("binom", "dbinom", "tbinom"):
            a, b = self.group(), self.group()
            if self.flat:
                return Item("ord", Box([f"C({a.rows[0]}, {b.rows[0]})"]))
            body = stack(a, b, base=a.h)
            return Item("ord", beside(fence("(", body), body, fence(")", body)))
        if n == "sqrt":
            return self.root()
        if n in MARKS or n in ("overline", "underline", "overrightarrow"):
            return self.marked(n)
        if n in ("overset", "stackrel", "underset"):
            a, b = self.group(True, True), self.group()
            if self.flat:
                return Item(
                    "rel", Box([b.rows[0] + (small(a.rows[0], SUB if n == "underset" else SUP) or f"({a.rows[0]})")])
                )
            whole = stack(b, a, base=b.base) if n == "underset" else stack(a, b, base=a.h + b.base)
            return Item("rel", whole, limits=True)
        if n in ("underbrace", "overbrace"):
            b = self.group()
            if self.flat:
                self.skip()
                if self.peek() in ("_", "^"):  # what the brace says
                    self.i += 1
                    b = Box([f"({b.rows[0]}: {self.group(True).rows[0]})"])
                return Item("ord", b)
            line = Box(
                [
                    ("╰" + "─" * (b.w - 2) + "╯" if n == "underbrace" else "╭" + "─" * (b.w - 2) + "╮")
                    if b.w > 1
                    else "─"
                ]
            )
            whole = stack(b, line, base=b.base) if n == "underbrace" else stack(line, b, base=b.base + 1)
            return Item("ord", whole, limits=True)
        if n in ("xrightarrow", "xleftarrow"):
            self.option()
            a = self.group(True, True).rows[0]
            head = ("─" * (cell_len(a) + 1) + "→") if n == "xrightarrow" else ("←" + "─" * (cell_len(a) + 1))
            if self.flat:
                return Item("rel", Box([f"→({a})" if n == "xrightarrow" else f"←({a})"]))
            return Item("rel", stack(Box([a]), Box([head]), base=1))
        if n in ("left", "middle"):
            return self.stretched() if n == "left" else Item("rel", Box([self.delimiter()]))
        if n == "begin":
            return self.environment(self.raw())
        if n == "not":
            it = self.atom()
            if it is None:
                raise Unread("nothing after not")
            no = {
                "=": "≠",
                "∈": "∉",
                "≡": "≢",
                "⊂": "⊄",
                "⊆": "⊈",
                "∃": "∄",
                "∣": "∤",
                "≤": "≰",
                "≥": "≱",
                "∼": "≁",
                "≈": "≉",
            }
            return Item(it.kind, Box([no.get(it.box.rows[0], it.box.rows[0] + "̸")]))
        if n == "boxed" or n == "fbox":
            b = self.group()
            if self.flat:
                return Item("ord", Box([f"[{b.rows[0]}]"]))
            rows = ["╭" + "─" * (b.w + 2) + "╮", *[f"│ {r} │" for r in b.rows], "╰" + "─" * (b.w + 2) + "╯"]
            return Item("ord", Box(rows, b.base + 1))
        if n in ("pmod", "pod"):
            return Item("ord", Box([f"  (mod {self.group(True).rows[0]})"]))
        if n in ("bmod", "mod"):
            return Item("bin", Box(["mod"]))
        if n == "tag":
            return Item("ord", Box([f"    ({self.raw()})"]))
        if n in ("color", "textcolor", "hspace", "vspace", "phantom", "vphantom", "hphantom", "mspace"):
            self.raw()
            return Item("ord", self.group()) if n == "textcolor" else None
        if n == "substack":
            rows = self.rows_of(self.raw())
            if self.flat:
                return Item("ord", Box([", ".join(joined(c, True).rows[0] for r in rows for c in r)]))
            return Item("ord", stack(*[joined(r[0], True) for r in rows], base=0))
        if n in ("\\", "newline"):
            return Item("space", Box(["  "]))
        if n in ("right", "end"):
            raise Unread(n + " without its start")
        self.skip()  # not known: as it was written, with its argument
        return Item("ord", Box(["\\" + n + ("{" + self.raw() + "}" if self.peek() == "{" else "")]))

    def frac(self) -> Item:
        a, b = self.group(), self.group()
        if self.flat:
            return Item("ord", Box([f"{wrapped(a.rows[0].strip())}/{wrapped(b.rows[0].strip())}"]))
        w = max(a.w, b.w) + 2
        return Item("tall", Box([*centred(a, w), "─" * w, *centred(b, w)], a.h))

    def root(self) -> Item:
        nth = self.option()
        mark = ""
        if nth and nth.strip() not in ("2", "3", "4"):
            mark = small(joined(self.sub(nth, True), True).rows[0], SUP) or f"{nth} "
        sign = mark + {"3": "∛", "4": "∜"}.get((nth or "").strip(), "√")
        b = self.group()
        if b.h == 1 and simple(b.rows[0]):
            return Item("ord", Box([sign + b.rows[0].strip()]))
        if self.flat:
            return Item("ord", Box([f"{sign}({b.rows[0]})"]))
        pad = " " * cell_len(sign[:-1])
        left = [pad + "│"] * (b.h - 1) + [sign]
        rows = [pad + " " + "_" * b.w, *[x + r for x, r in zip(left, b.rows, strict=True)]]
        return Item("ord", Box(rows, b.base + 1))

    def marked(self, n: str) -> Item:
        b = self.group()
        one = b.h == 1 and len(b.rows[0]) == 1
        if n in MARKS and one:
            return Item("ord", Box([b.rows[0] + MARKS[n]]))
        if n == "underline" or self.flat or b.h > 1:
            if b.h > 1:
                return Item("ord", stack(Box(["_" * b.w]), b, base=b.base + 1))
            mark = {"underline": "̲", "overline": "̅", "bar": "̅"}.get(n)
            if mark:
                return Item("ord", Box(["".join(c + mark for c in b.rows[0])]))
            return Item("ord", Box([f"{n.replace('wide', '')}({b.rows[0]})"]))
        top = {"widehat": "^", "hat": "^", "widetilde": "~", "tilde": "~", "vec": "→", "overrightarrow": "→"}.get(n)
        line = "─" * (b.w - 1) + "→" if top == "→" else top if top else "_" * b.w
        return Item("ord", stack(Box([line]), b, base=1))

    def delimiter(self) -> str:
        self.skip()
        if self.peek() == "\\":
            n = self.command()
            return {"|": "‖", "{": "{", "}": "}", "vert": "|", "Vert": "‖"}.get(n) or OPEN.get(n) or CLOSE.get(n) or ""
        c = self.peek()
        self.i += 1
        return "" if c == "." else {"<": "⟨", ">": "⟩"}.get(c, c)

    def stretched(self) -> Item:
        first = self.delimiter()
        items = self.items(("right",))
        if self.looking_at() != "right":
            raise Unread("left without right")
        self.command()
        last, body = self.delimiter(), joined(items)
        return Item("ord", beside(fence(first, body), body, fence(last, body)))

    # -- rows and columns
    def rows_of(self, tex: str) -> list[list[list[Item]]]:
        r = Reader(tex, self.flat)
        r.deep = self.deep + 1
        if r.deep > DEEPEST:
            raise Unread("too deep")
        rows = [[]]
        while True:
            rows[-1].append(r.items(("&", "\\")))
            r.skip()
            if r.peek() == "&":
                r.i += 1
            elif r.looking_at() == "\\":
                r.command()
                r.option()
                rows.append([])
            else:
                break
        return [row for row in rows if any(row)] or [[[]]]

    def environment(self, name: str) -> Item:
        m = re.compile(r"\\(begin|end)\s*\{" + re.escape(name) + r"\}")
        depth, start = 1, self.i
        for hit in m.finditer(self.s, self.i):
            depth += 1 if hit[1] == "begin" else -1
            if not depth:
                body, self.i = self.s[start : hit.start()], hit.end()
                break
        else:
            raise Unread("begin without end")
        if name in LINED:
            if "alignat" in name or name == "alignedat":
                body = re.sub(r"^\s*\{[^}]*\}", "", body)
            return Item("ord", self.grid(self.rows_of(body), "lined"))
        if name not in MATRIX:
            raise Unread(name)
        if name == "array":
            body = re.sub(r"^\s*(\[[^\]]*\])?\s*\{[^}]*\}", "", body)
        around = MATRIX[name]
        if self.flat:
            rows = "; ".join(" ".join(joined(c).rows[0] for c in r) for r in self.rows_of(body))
            return Item("ord", Box([(around[:1] or "[").strip() + rows + (around[1:] or ("" if around else "]"))]))
        grid = self.grid(self.rows_of(body), "cases" if "cases" in name else "matrix")
        if around in ("{", " }"):
            brace = fence(around.strip(), grid)
            gap = Box([" "] * grid.h, grid.base)
            return Item("ord", beside(brace, gap, grid) if around == "{" else beside(grid, gap, brace))
        gap = Box([" "] * grid.h, grid.base)
        if not around:
            return Item("tall", grid)
        return Item("tall", beside(fence(around[0], grid), gap, grid, gap, fence(around[1], grid)))

    def grid(self, rows: list[list[list[Item]]], how: str) -> Box:
        cells = [
            [joined([Item("ord", Box([""])), *c] if how == "lined" and i else c) for i, c in enumerate(r)] for r in rows
        ]
        wide = max(len(r) for r in cells)
        cells = [r + [Box([""])] * (wide - len(r)) for r in cells]
        if self.flat:
            return Box(["; ".join(" ".join(c.rows[0] for c in r if c.w) for r in cells)])
        ws = [max(r[i].w for r in cells) for i in range(wide)]
        side = {"lined": lambda i: "l" if i % 2 or wide == 1 else "r", "cases": lambda i: "l", "matrix": lambda i: "c"}[
            how
        ]
        gap = {"lined": lambda i: "" if i % 2 else "   ", "cases": lambda i: "   ", "matrix": lambda i: "  "}[how]
        lines: list[Box] = []
        for r in cells:
            parts = []
            for i, c in enumerate(r):
                if i:
                    parts.append(Box([gap(i)]))
                parts.append(Box(centred(c, ws[i], side(i)), c.base) if ws[i] else c)
            lines.append(beside(*parts))
        airy = any(b.h > 1 for b in lines)
        out: list[str] = []
        for i, b in enumerate(lines):
            out += ([""] if airy and i else []) + b.rows
        return Box(out, lines[0].base if len(lines) == 1 else len(out) // 2)


# ---------------------------------------------------------------------------------------------------- the two ways
def _read(tex: str, flat: bool) -> list[list[Item]] | None:
    """The formula's lines (a \\ outside any table starts another), or None when it can't be read."""
    tex = str(tex or "").strip()
    if not tex or len(tex) > LONGEST:
        return None
    try:
        return [[it for c in row for it in c] for row in Reader(tex, flat).rows_of(tex)]
    except (Unread, IndexError, RecursionError):
        return None


def inline(tex: str) -> str | None:
    rows = _read(tex, True)
    return " ; ".join(joined(r).rows[0].strip() for r in rows) if rows else None


def display(tex: str, width: int = 80) -> list[str] | None:
    rows = _read(tex, False)
    if not rows:
        return None
    out: list[str] = []
    for items in rows:
        out += ([""] if out else []) + _fitted(items, max(12, width))
    if max(cell_len(r) for r in out) > width:  # one piece alone is wider: as a line of text it can at least be wrapped
        out = textwrap.wrap(inline(tex) or "", max(12, width), subsequent_indent="    ") or out
    return [r.rstrip() for r in out]


def _pieces(items: list[Item], anywhere: bool) -> list[Box]:
    """The formula cut where a line may start: at a relation or a sign, outside brackets unless anywhere."""
    pieces: list[list[Box]] = [[]]
    deep = 0
    for gap, it in spaced(items):
        if it.kind in ("rel", "bin") and gap and pieces[-1] and (anywhere or not deep):
            pieces.append([])
        deep = max(0, deep + (it.kind == "open") - (it.kind == "close"))
        pieces[-1] += [Box([" "])] * gap + [it.box]
    return [beside(*p) for p in pieces]


def _fitted(items: list[Item], width: int) -> list[str]:
    whole = joined(items)
    if whole.w <= width:
        return whole.rows
    lines, now, used = [], [], 0
    boxes = _pieces(items, False)
    if any(b.w > width - 4 for b in boxes):
        boxes = _pieces(items, True)
    for box in boxes:
        if now and used + box.w > width - 4 * bool(lines):
            lines.append(beside(*now))
            now, used = [], 0
        now.append(box)
        used += box.w
    lines.append(beside(*now))
    airy, out = any(b.h > 1 for b in lines), []
    for i, b in enumerate(lines):
        out += ([""] if airy and i else []) + [("    " if i else "") + r for r in b.rows]
    return out


# ------------------------------------------------------------------------------------------------- in Markdown
SINGLE = re.compile(r"\$(?=\S)([^$\n]+?)(?<=\S)\$(?![\w$])")
STARTS = re.compile(
    r"\$\$|\\\[|\\begin\{(" + "|".join(re.escape(x) for x in sorted([*LINED, *MATRIX], key=len, reverse=True)) + r")\}"
)


def _inline_rule(state, silent: bool) -> bool:
    s, at = state.src, state.pos
    if s.startswith("$$", at) or s.startswith("\\[", at) or s.startswith("\\(", at):
        close = {"$$": "$$", "\\[": "\\]", "\\(": "\\)"}[s[at : at + 2]]
        end = s.find(close, at + 2)
        if end < 0 or not s[at + 2 : end].strip():
            return False
        tex, after = s[at + 2 : end], end + 2
    elif s[at] == "$" and not (at and (s[at - 1].isalnum() or s[at - 1] in "_$\\")):
        m = SINGLE.match(s, at)
        if not m:
            return False
        tex, after = m[1], m.end()
    else:
        return False
    if not silent:
        says = inline(tex)
        if says is None:
            state.push("code_inline", "code", 0).content = s[at:after]
        else:
            state.push("em_open", "em", 1)
            state.push("text", "", 0).content = says
            state.push("em_close", "em", -1)
    state.pos = after
    return True


def _block_rule(state, start: int, last: int, silent: bool) -> bool:
    if state.is_code_block(start):
        return False
    first = state.src[state.bMarks[start] + state.tShift[start] : state.eMarks[start]]
    m = STARTS.match(first)
    if not m:
        return False
    close = {"$$": "$$", "\\[": "\\]"}.get(m[0]) or f"\\end{{{m[1]}}}"
    line, text = start, first
    while True:
        end = text.find(close, 2)
        if end >= 0:
            break
        line += 1
        if line >= last or (state.sCount[line] < state.blkIndent and not state.isEmpty(line)):
            return False
        text += "\n" + state.src[state.bMarks[line] + min(state.tShift[line], state.blkIndent) : state.eMarks[line]]
    rest = text[end + len(close) :].strip()
    if rest and rest not in (".", ",", ";"):  # words after it: part of a sentence
        return False
    if silent:
        return True
    token = state.push("math_block", "math", 0)
    token.content = text[: end + len(close)] if m[1] else text[2:end]
    token.map = [start, line + 1]
    state.line = line + 1
    return True


def _fences(state) -> None:
    for t in state.tokens:
        if t.type == "fence" and t.info.strip().lower() in ("math", "latex-math", "katex"):
            t.type, t.tag = "math_block", "math"


def plugin(md) -> None:
    md.inline.ruler.before("escape", "kurooto_math", _inline_rule)
    md.block.ruler.before(
        "fence", "kurooto_math", _block_rule, {"alt": ["paragraph", "reference", "blockquote", "list"]}
    )
    md.core.ruler.push("kurooto_math", _fences)
