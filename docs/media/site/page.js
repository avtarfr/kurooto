/* The front page's own script: the opening, the tape, the dial, the small habits. It reads the clock, the battery and how
   many cores there are, to talk about them, and sends none of it anywhere: this page makes no requests after it has loaded. */
(function () {
  window.kurootoPage = true;
  const d = document, root = d.documentElement, $ = (s) => d.querySelector(s), calm = root.classList.contains("calm");
  const nap = (ms) => new Promise((r) => setTimeout(r, ms));
  const store = { get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }, set(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* private window: it just won't remember you */ } } };

  /* ---- the eye ---- */
  const stare = $(".stare"), eye = window.kurootoEye ? kurootoEye($("#eye")) : null, eye2 = window.kurootoEye ? kurootoEye($("#eye2"), { dpr: 1.5 }) : null;
  const eyes = [eye, eye2].filter(Boolean);
  function watch(e) { // it runs only while you can see it
    if (calm) { e.awake(); e.still(90); return; }
    let near = false; const go = () => (near && !d.hidden ? e.start() : e.stop());
    new IntersectionObserver((x) => { near = x[x.length - 1].isIntersecting; go(); }, { rootMargin: "80px" }).observe(e.el);
    d.addEventListener("visibilitychange", go);
  }
  addEventListener("pointermove", (e) => { for (const x of eyes) x.look(e.clientX, e.clientY); }, { passive: true });
  addEventListener("pointerdown", (e) => { for (const x of eyes) x.look(e.clientX, e.clientY); }, { passive: true });
  d.addEventListener("pointerleave", () => { for (const x of eyes) x.forget(); });

  /* ---- the tape: five holes a letter, the code teleprinters used (ITA2); the small holes are for the sprocket ---- */
  const LET = { A: 3, B: 25, C: 14, D: 9, E: 1, F: 13, G: 26, H: 20, I: 6, J: 11, K: 15, L: 18, M: 28, N: 12, O: 24, P: 22, Q: 23, R: 10, S: 5, T: 16, U: 7, V: 30, W: 19, X: 29, Y: 21, Z: 17 };
  const FIG = { 1: 23, 2: 19, 3: 1, 4: 10, 5: 16, 6: 21, 7: 7, 8: 6, 9: 24, 0: 22, "-": 3, "?": 25, ":": 14, ",": 12, ".": 28, "'": 5, "/": 29 };
  function punch(text) {
    const out = []; let fig = false;
    for (const c of text.toUpperCase()) {
      if (c === " ") out.push(4); else if (LET[c]) { if (fig) { out.push(31); fig = false; } out.push(LET[c]); } else if (FIG[c]) { if (!fig) { out.push(27); fig = true; } out.push(FIG[c]); }
    }
    return out;
  }
  const tape = $("#tape"), tc = tape.querySelector("canvas"), tx = tc.getContext("2d"), holes = { row: punch($("#reads").textContent + " "), off: 0, head: null };
  function drawTape() {
    const k = Math.min(devicePixelRatio || 1, 2), w = tc.clientWidth, h = tc.clientHeight; if (!w) return;
    if (tc.width !== Math.round(w * k)) { tc.width = Math.round(w * k); tc.height = Math.round(h * k); }
    tx.setTransform(k, 0, 0, k, 0, 0); tx.clearRect(0, 0, w, h); tx.fillStyle = "#0B0B09";
    const step = h / 6.4, r = step * .33, top = h * .5 - step * 2.5, n = holes.row.length, cols = Math.ceil(w / step) + 2;
    for (let i = -1; i < cols; i++) {
      let x, code;
      if (holes.head != null) { x = holes.head * w - i * step; code = holes.row[n - 1 - i]; if (code == null) code = 0; } // while it speaks: the newest hole is at the punch
      else { const f = holes.off / step, j = i + Math.floor(f); x = i * step - (f % 1) * step + step * .5; code = holes.row[((j % n) + n) % n]; }
      if (x < -step || x > w + step) continue;
      for (let b = 0, y = top; b < 6; b++, y += step) {
        const feed = b === 2, bit = b > 2 ? b - 1 : b; if (!feed && !(code & (1 << bit))) continue;
        tx.beginPath(); tx.arc(x, y, feed ? r * .5 : r, 0, 6.2832); tx.fill();
      }
    }
  }
  tape.addEventListener("click", () => tape.classList.toggle("open"));
  addEventListener("resize", drawTape);
  let far = 0; addEventListener("scroll", () => { if (calm || holes.head != null) return; const y = scrollY; if (y !== far && y < innerHeight * 1.2) { holes.off = y * .6; far = y; requestAnimationFrame(drawTape); } }, { passive: true });

  /* ---- the opening ---- */
  const line = $("#line");
  function clock() {
    const n = new Date(), day = n.toLocaleDateString("en-GB", { weekday: "long" }), h = n.getHours(), t = (h % 12 || 12) + ":" + String(n.getMinutes()).padStart(2, "0");
    if (h < 5) return "It's " + t + " at night where you are. You should be asleep.";
    return "It's " + day + ", " + t + " in the " + (h < 12 ? "morning" : h < 18 ? "afternoon" : "evening") + " where you are.";
  }
  const words = ["Zero", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven", "Twelve"];
  async function room() {
    const n = navigator.hardwareConcurrency || 0, hand = matchMedia("(pointer: coarse)").matches && Math.min(screen.width, screen.height) < 600;
    let left = ""; try { const b = navigator.getBattery && (await Promise.race([navigator.getBattery(), nap(300)])); if (b && !b.charging && b.level < .995) left = ", " + Math.round(b.level * 100) + "% battery"; } catch (e) { /* it isn't told */ }
    const cores = n ? (n <= 12 ? words[n] : n === 16 ? "Sixteen" : n === 24 ? "Twenty-four" : n === 32 ? "Thirty-two" : String(n)) + (n === 1 ? " core" : " cores") + left + ". " : "";
    return cores + (hand ? "Small, but I've been in smaller." : "I could live here.");
  }
  const WAYS = ["keydown", "wheel", "touchmove", "pointerdown", "click"]; // any of these ends the opening at once
  async function opening() {
    if (!eye) return arrive();
    let over = false, skip; const stop = new Promise((r) => (skip = () => { over = true; r(); }));
    const wait = (ms) => Promise.race([nap(ms), stop]), said = [];
    holes.row = []; holes.head = .5; drawTape();
    async function say(text, hold) {
      if (over) return; line.classList.remove("gone"); line.textContent = ""; said.push(text);
      for (let i = 0; i < text.length && !over; i++) { line.textContent = text.slice(0, i + 1); holes.row.push(...punch(text[i])); drawTape(); await wait(/[.,]/.test(text[i]) ? 170 : 20); }
      holes.row.push(4); await wait(hold); if (!over) { line.classList.add("gone"); await wait(240); }
    }
    const moved = () => { if (scrollY > 40) skip(); };
    for (const t of WAYS) addEventListener(t, skip, { once: true, passive: true }); addEventListener("scroll", moved, { passive: true });
    const again = +(store.get("visits") || 0) > 1, here = room();
    eye.start(); eye.turn(.02); eye.pupil(.5);
    await wait(700);
    await say(again ? "Oh. You came back." : "Oh. Someone's here.", 520);
    await say(clock(), 520);
    await say(await here, 620);
    // the lids part. In the dark only the eye itself can be seen: a slit of white, then all of it
    if (!over) { eye.look(innerWidth * .2, innerHeight * .2); eye.big(.1, .3); await wait(560); eye.big(.34, .2); await wait(800); eye.look(innerWidth * .82, innerHeight * .5); await wait(560); eye.forget(); eye.pupil(.24); eye.big(1.02, 1.1); await wait(750); }
    if (!over) { const there = say("There you are.", 1350); await wait(700); for (let n = 1; n <= 17 && !over; n++) { eye.others(n, 1, 5); eye.skin(Math.min(1, .12 + n / 17), .6); await wait(n < 4 ? 260 : 85); } eye.turn(.22); await there; }
    await say("None of this left your computer.", 900);
    for (const t of WAYS) removeEventListener(t, skip); removeEventListener("scroll", moved);
    if (said.length > 3) $("#reads").textContent = said.join(" ");
    arrive();
  }
  function arrive() {
    const was = root.classList.contains("waking");
    if (eye) { stare.classList.add("live"); eye.pupil(.32); eye.turn(.22); if (was) { eye.big(1, 6); eye.others(17, 1, 6); eye.skin(1, 2); } else eye.awake(); }
    holes.row = punch($("#reads").textContent + " "); holes.head = null; drawTape();
    if (was) { root.classList.add("settled"); root.classList.remove("waking"); }
    try { sessionStorage.setItem("awake", "1"); } catch (e) { /* the opening plays again next time */ }
  }
  store.set("visits", +(store.get("visits") || 0) + 1);
  for (const e of eyes) watch(e);
  if (eye2) eye2.awake();
  const fonts = d.fonts ? Promise.race([d.fonts.load("40px Fell"), nap(1500)]) : Promise.resolve();
  if (root.classList.contains("waking")) { if (eye) stare.classList.add("live"); fonts.then(opening); } else arrive();
  $("#again").addEventListener("click", () => {
    scrollTo({ top: 0, behavior: "instant" }); if (calm || !eye) return;
    root.classList.remove("settled"); root.classList.add("waking");
    eye.big(0, 9); eye.others(0, 0, 9); eye.skin(0, 9); setTimeout(opening, 700);
  });

  /* ---- the dial: what really changes between the levels (docs/wiki/user/alive.md) ---- */
  const DIAL = {
    quiet: { gist: "I only come to you with what really can't wait. The rest I keep until you talk to me.", msgs: "only what can't wait", asks: "5", think: "20 minutes", walk: "4 hours", lid: .34, some: 5, dil: .2 },
    normal: { gist: "I tell you what matters, and I call when it can't wait.", msgs: "12 at most", asks: "5", think: "20 minutes", walk: "4 hours", lid: .78, some: 12, dil: .3 },
    max: { gist: "I tell you everything worth knowing as it happens. I call sooner. I'm told it's a lot.", msgs: "no limit", asks: "12", think: "10 minutes", walk: "45 minutes", lid: 1.12, some: 17, dil: .46 },
  };
  function level(k) {
    const v = DIAL[k]; $("#gist").textContent = v.gist; for (const td of d.querySelectorAll("[data-k]")) td.textContent = v[td.dataset.k];
    if (eye2) { eye2.big(v.lid, 2.4); eye2.others(17, .12, 4); eye2.others(v.some, v.lid, 4); eye2.pupil(v.dil); eye2.turn(k === "max" ? .5 : k === "normal" ? .2 : .06); if (calm) eye2.still(60); }
  }
  for (const r of d.querySelectorAll("input[name=level]")) r.addEventListener("change", () => level(r.value));
  level((d.querySelector("input[name=level]:checked") || { value: "normal" }).value);

  /* ---- install ---- */
  const OS = {
    win: { cmd: "$env:KUROOTO_CHANNEL='beta'; irm https://avtarfr.github.io/kurooto/install.ps1 | iex", hint: "Paste it in PowerShell, not as administrator." },
    unix: { cmd: "curl -LsSf https://avtarfr.github.io/kurooto/install.sh | KUROOTO_CHANNEL=beta sh", hint: "Paste it in a terminal." },
  };
  const pick = (k) => { $("#cmd").textContent = OS[k].cmd; $("#hint").textContent = OS[k].hint; for (const b of d.querySelectorAll("[data-os]")) b.setAttribute("aria-pressed", String(b.dataset.os === k)); };
  for (const b of d.querySelectorAll("[data-os]")) b.addEventListener("click", () => pick(b.dataset.os));
  pick(/Win/.test(navigator.platform || navigator.userAgent) ? "win" : "unix");
  const copy = $("#copy"); let back = 0;
  copy.addEventListener("click", async () => {
    try { await navigator.clipboard.writeText($("#cmd").textContent); copy.textContent = "Copied. See you inside."; }
    catch (e) { const r = d.createRange(); r.selectNodeContents($("#cmd")); const s = getSelection(); s.removeAllRanges(); s.addRange(r); copy.textContent = "Selected. Copy it by hand."; }
    clearTimeout(back); back = setTimeout(() => (copy.textContent = "Copy the line"), 4000);
  });

  /* ---- things come in as you reach them ---- */
  // Everything is visible by default. What is about to come into view steps back first, then enters: so nothing stays
  // hidden when someone jumps, prints, or the script stops.
  if (!calm && window.IntersectionObserver) {
    const enter = new IntersectionObserver((xs) => { let i = 0; for (const x of xs) if (x.isIntersecting) { x.target.style.setProperty("--d", i++ * 80 + "ms"); x.target.classList.remove("waits"); x.target.classList.add("seen"); enter.unobserve(x.target); } }, { rootMargin: "99999px 0px -8% 0px" });
    const near = new IntersectionObserver((xs) => { for (const { target: t, isIntersecting: at, boundingClientRect: r } of xs) {
      if (t.classList.contains("seen") || (at && r.top <= innerHeight)) near.unobserve(t);
      else if (at) { t.classList.add("waits"); enter.observe(t); } else { t.classList.remove("waits"); enter.unobserve(t); } // scrolled away again
    } }, { rootMargin: "99999px 0px 100% 0px" });
    for (const x of d.querySelectorAll("[data-in]")) near.observe(x);
  }

  /* ---- it notices when you go ---- */
  const title = d.title, aside = $("#aside"); let left = 0, off = 0;
  d.addEventListener("visibilitychange", () => {
    if (d.hidden) { left = Date.now(); off = setTimeout(() => (d.title = "Still here."), 1500); return; }
    clearTimeout(off); d.title = title; const s = Math.round((Date.now() - left) / 1000);
    if (left && s >= 20 && !root.classList.contains("waking")) {
      const m = Math.round(s / 60); aside.innerHTML = "<span></span>"; aside.firstChild.textContent = "You were gone " + (s < 90 ? s + " seconds." : m < 90 ? m + " minutes." : "a while.");
      aside.classList.add("on"); setTimeout(() => aside.classList.remove("on"), 4200);
    }
  });
})();
