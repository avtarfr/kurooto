// Void's background layer (0.10.4): with look.palette = void (and look.motion not "off") a fixed #void-bg sits behind the
// page: three drifting colour fields (static/void.css) and, with look.dust, about fifty specks that twinkle on a
// canvas at 20 frames a second. Added only for this palette and removed (not hidden) for any other; it follows the
// settings through <html data-palette / data-motion / data-dust>, which static/palette.js keeps current. Still while
// the tab is hidden, and still (no specks) with prefers-reduced-motion.
"use strict";
(() => {
  const root = document.documentElement;
  const meta = document.querySelector('meta[name="kurooto-token"]');
  const still = window.matchMedia ? window.matchMedia("(prefers-reduced-motion: reduce)") : { matches: false };
  const SPECKS = 52, FRAME_MS = 50;
  let layer = null, cv = null, ctx = null, specks = [], raf = 0, last = 0, w = 0, h = 0, dpr = 1;

  function size() {
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    w = Math.max(1, window.innerWidth); h = Math.max(1, window.innerHeight);
    cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr);
    specks = Array.from({ length: SPECKS }, () => ({
      x: Math.random() * w, y: Math.random() * h, period: 6000 + Math.random() * 8000, phase: Math.random() * 6.283,
    }));
  }
  function draw(now) {
    raf = 0;
    if (!ctx || document.hidden) return;
    if (now - last >= FRAME_MS) {
      last = now;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, w, h);
      ctx.fillStyle = "#ececec";
      for (const s of specks) {
        ctx.globalAlpha = 0.04 + 0.3 * (0.5 + 0.5 * Math.sin((6.283 * now) / s.period + s.phase));
        ctx.fillRect(s.x, s.y, 1, 1);
      }
    }
    raf = requestAnimationFrame(draw);
  }
  function specksOn() { return root.dataset.motion === "drift" && root.dataset.dust !== "off" && !still.matches; }
  const light = window.matchMedia ? window.matchMedia("(prefers-color-scheme: light)") : { matches: false };
  function sync() {
    // the dashboard is always dark; the other pages are kuro's light in a light browser, where black fields don't belong
    const dark = !!(document.body && document.body.classList.contains("home")) || !light.matches;
    if (dark && document.body && document.body.classList.contains("home")) root.dataset.home = "1"; else delete root.dataset.home;
    const want = root.dataset.palette === "void" && root.dataset.motion !== "off" && dark;
    if (!want) {
      if (layer) { cancelAnimationFrame(raf); raf = 0; layer.remove(); layer = cv = ctx = null; }
      delete root.dataset.void;
      return;
    }
    if (!layer) {
      layer = document.createElement("div"); layer.id = "void-bg"; layer.setAttribute("aria-hidden", "true");
      layer.innerHTML = '<i class="f1"></i><i class="f2"></i><i class="f3"></i>';
      document.body.prepend(layer);
      root.dataset.void = "on";
    }
    if (specksOn()) {
      if (!cv) { cv = document.createElement("canvas"); layer.appendChild(cv); ctx = cv.getContext("2d"); size(); }
      if (!raf && !document.hidden) raf = requestAnimationFrame(draw);
    } else if (cv) {
      cancelAnimationFrame(raf); raf = 0; cv.remove(); cv = ctx = null;
    }
  }
  async function start() {
    if (meta && !root.dataset.motion) { // the first time: the settings, before palette.js's own round
      try {
        const r = await fetch("/api/look", { headers: { "X-Kurooto": meta.content } });
        if (r.ok) { const look = await r.json(); root.dataset.motion = look.motion || "drift"; root.dataset.dust = look.dust === false ? "off" : "on"; }
      } catch { /* the next change of attributes tries again */ }
    }
    if (!root.dataset.motion) root.dataset.motion = "drift";
    new MutationObserver(sync).observe(root, { attributes: true, attributeFilter: ["data-palette", "data-motion", "data-dust"] });
    window.addEventListener("resize", () => { if (cv) size(); });
    document.addEventListener("visibilitychange", () => { if (!document.hidden && cv && !raf) raf = requestAnimationFrame(draw); });
    if (still.addEventListener) still.addEventListener("change", sync);
    if (light.addEventListener) light.addEventListener("change", sync);
    sync();
  }
  if (document.body) start(); else document.addEventListener("DOMContentLoaded", start);
})();
