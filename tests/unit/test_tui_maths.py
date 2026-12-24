"""LaTeX on the terminal screen (kurooto/tui/maths.py): formulas laid out in characters. Pure text in, pure text out."""

import time

import pytest
from rich.cells import cell_len

from kurooto.tui.maths import display, inline
from kurooto.tui.words import parser, typed

INLINE = {
    r"x_i^2": "xᵢ²",
    r"\alpha_{ij}": "αᵢⱼ",
    r"\sqrt{d_k}": "√dₖ",
    r"\sqrt{x^2 + y^2}": "√(x² + y²)",
    r"\frac{a}{b}": "a/b",
    r"\frac{a+b}{c}": "(a + b)/c",
    r"e^{i\pi} + 1 = 0": "e^(iπ) + 1 = 0",
    r"L^2(\mathbb{R})": "L²(ℝ)",
    r"\hat{\beta} = (X^\top X)^{-1} X^\top y": "β̂ = (XᵀX)⁻¹Xᵀy",
    r"\|K\|_1 < 1": "‖K‖₁ < 1",
    r"f: A \to B": "f : A → B",
    r"x \in A \implies x \notin B": "x ∈ A ⟹ x ∉ B",
    r"-x": "−x",
    r"a = -b": "a = −b",
    r"\log p(x)": "log p(x)",
    r"\text{if } x > 0": "if x > 0",
    r"x_{\text{model}}": "x_model",
    r"f'(x)": "f′(x)",
    r"\not\in": "∉",
    r"50\%": "50%",
}


@pytest.mark.parametrize("tex", INLINE)
def test_a_formula_in_a_sentence(tex):
    assert inline(tex) == INLINE[tex]


def test_a_fraction_and_a_sum_with_its_limits():
    assert display(r"\alpha_{ij} = \frac{e_{ij}}{\sum_{l=1}^{n} e_{il}}") == [
        "         eᵢⱼ",
        "αᵢⱼ = ─────────",
        "        n",
        "        ∑  eᵢₗ",
        "       l=1",
    ]


def test_matrices_cases_and_lined_up_equations():
    assert display(r"\begin{pmatrix} a & b \\ c & d \end{pmatrix}") == ["⎛ a  b ⎞", "⎝ c  d ⎠"]
    assert display(r"f(x) = \begin{cases} x^2 & x > 0 \\ 0 & \text{else} \end{cases}") == [
        "       ⎧ x²   x > 0",
        "f(x) = ⎩ 0    else",
    ]
    assert display(r"\begin{align*} a &= b + c \\ &= d \end{align*}") == ["a = b + c", "  = d"]
    assert display(r"a = b \\ c = d") == ["a = b", "", "c = d"]


def test_scripts_with_no_small_letters_go_on_lines_of_their_own():
    assert display(r"\int_0^{2\pi} f") == [" 2π", "∫   f", " 0"]


def test_what_it_cannot_read_is_left_alone():
    for tex in (r"\frac{a}{b", r"\begin{foo} x \end{foo}", r"\left( a", "", "}", r"a \end{align}", "\\"):
        assert display(tex) is None and inline(tex) is None, tex
    assert inline(r"\foo{x} + 1") == r"\foo{x} + 1"  # a command it doesn't know stays as written
    assert display("{" * 500 + "}" * 500) is None and display("x" * 7000) is None


SAMPLES = [
    r"\alpha_{ij} = \frac{\exp(q_i^\top k_j / \sqrt{d_k})}{\sum_{l=1}^{n} \exp(q_i^\top k_l / \sqrt{d_k})}",
    r"\frac{\partial u}{\partial t} + u \frac{\partial u}{\partial x} = \nu \frac{\partial^2 u}{\partial x^2}"
    r" + \int_0^{2\pi} K(x - y)\, u(y, t)\, dy",
    r"\mathcal{L}(\theta) = \mathbb{E}_{x \sim p}\left[ \log \frac{p(x)}{q_\theta(x)} \right] + \lambda \|\theta\|_2^2",
    r"\underbrace{a + b}_{\text{two}} \xrightarrow{f} \boxed{E = mc^2} \binom{n}{k}",
]


@pytest.mark.parametrize("width", [16, 30, 46, 80])
@pytest.mark.parametrize("tex", SAMPLES)
def test_it_fits_the_width_and_keeps_its_columns(tex, width):
    rows = display(tex, width)
    assert rows and max(map(cell_len, rows)) <= width


def test_a_long_message_does_not_hold_the_screen_up():
    t = time.time()
    for tex in (
        r"\frac{a}{b} + " * 300 + "c",
        r"\sqrt{" * 55 + "x" + "}" * 55,
        "x_" * 900 + "y",
        r"\left(" * 40,
        "&" * 900,
    ):
        display(tex)
    assert time.time() - t < 5


# ------------------------------------------------------------------------------------------------- in Markdown
def kinds(text):
    return [t.type for t in parser().parse(text) if t.type in ("math_block", "fence", "paragraph_open")]


def words(text):
    return "".join(c.content for t in parser().parse(text) if t.type == "inline" for c in t.children)


def test_every_way_of_writing_maths_is_found():
    assert kinds("$$a = b$$") == kinds("\\[\na = b\n\\]") == kinds("$$\na\n- b\n$$") == ["math_block"]
    assert kinds("\\begin{align}\na &= b \\\\\n&= c\n\\end{align}") == ["math_block"]
    assert kinds(chr(96) * 3 + "math\na = b\n" + chr(96) * 3) == ["math_block"]
    assert kinds("so\n$$a = b$$\nand") == ["paragraph_open", "math_block", "paragraph_open"]
    assert kinds("- one\n\n  $$a$$") == ["paragraph_open", "math_block"]
    assert words(r"so \(x_i\), $y_j$ and $$z^2$$ too") == "so xᵢ, yⱼ and z² too"


def test_money_code_and_half_a_formula_are_not_maths():
    for text in (
        "it costs $5 and $10 more",
        "from $5-$10",
        "a $ b $ c",
        "US$5 or US$6",
        "$$ not closed",
        "$$a$$ and $$",
    ):
        assert "$" in words(text)
    tick = chr(96)
    assert words(tick + "$x_i$" + tick) == "$x_i$"
    assert kinds("$$\na = b") == ["paragraph_open"]  # still being written
    assert words(r"$\frac{a}{b$") == r"$\frac{a}{b$"


def test_your_own_message_stays_as_typed_but_for_its_formulas():
    assert typed(r"why is $\sqrt{d_k}$ *there*, for $5?") == "why is √dₖ *there*, for $5?"
    assert typed(None) == "" and typed(r"\(\frac{a}{b\)") == r"\(\frac{a}{b\)"
