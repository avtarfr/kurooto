"""(0.10.4) The Void palette: pure black for OLED screens, readable (WCAG AA), kuro's light in a light page, served
like a named theme; its background (look.motion, look.dust) is static/void.css + void.js, added by the script for this
palette only. The layer itself is checked in a real browser (HANDOFF-SONNET.md); here: the colours, the settings and
the pages."""

from importlib import resources

from kurooto.core import palette
from tests.unit.test_look import call, web  # noqa: F401 (the shared fixture)


def test_void_is_black_readable_and_its_light_mode_is_kuros():
    assert "void" in palette.NAMES and palette.LABELS["void"].startswith("Void")
    dark = palette.variables("void", "dark")
    assert dark["--bg"] == "#000000" and dark["--accent"] == "#7c8cff"
    assert palette.failures(dark) == [] and palette.failures(palette.variables("void", "light")) == []
    assert palette.variables("void", "light") == palette.variables("kuro", "light")
    assert list(dark) == list(palette.variables("kuro", "dark"))  # every token, the same ones


def test_void_is_served_like_a_theme_dark_for_the_dashboard_and_light_for_light_pages(web):  # noqa: F811
    app, srv, _ = web
    assert call(srv, "/api/settings", {"key": "look.palette", "value": "void"})[1] == {"ok": True}
    look = call(srv, "/api/look")[1]
    assert look["palette"] == "void" and look["motion"] == "drift" and look["dust"] is True
    css = look["css"]
    assert ':root[data-palette="void"] { color-scheme: dark; --bg: #000000;' in css
    assert '@media (prefers-color-scheme: light) { :root[data-palette="void"] { color-scheme: light;' in css
    assert '[data-palette="void"] body.home { color-scheme: dark; --bg: #000000;' in css
    page = call(srv, "/setup", token=False)[1]
    assert 'data-palette="void"' in page and "/static/void.css" in page and "/static/void.js" in page


def test_the_background_has_its_own_switches(web):  # noqa: F811
    app, srv, _ = web
    assert call(srv, "/api/settings", {"key": "look.motion", "value": "sparkle"})[0] == 400
    for m in ("still", "off", "drift"):
        assert call(srv, "/api/settings", {"key": "look.motion", "value": m})[1] == {"ok": True}
        assert call(srv, "/api/look")[1]["motion"] == m
    assert call(srv, "/api/settings", {"key": "look.dust", "value": False})[1] == {"ok": True}
    assert call(srv, "/api/look")[1]["dust"] is False


def test_the_layer_only_moves_transform_and_opacity_and_respects_reduced_motion():
    css = resources.files("kurooto.web").joinpath("static", "void.css").read_text(encoding="utf-8")
    assert "prefers-reduced-motion: reduce" in css and 'html[data-motion="still"]' in css
    frames = css[css.index("@keyframes void-a") :]
    assert "filter:" not in css and "blur(" not in css and "transition" not in css
    for line in frames.splitlines():
        if line.startswith("@keyframes"):
            body = line.split("{", 2)[2]
            assert "transform: translate3d" in body and "top" not in body and "left" not in body
    js = resources.files("kurooto.web").joinpath("static", "void.js").read_text(encoding="utf-8")
    assert "layer.remove()" in js and "document.hidden" in js and "reduce" in js  # removed, paused, still
