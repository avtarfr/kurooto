// The Features, Plugins and Settings pages (0.10.9, look.new_pages; off: the pages in home.js as before). One skeleton
// for the three: a list of sections on the left, compact rows, and one details panel or tooltip that says everything.
// home.js calls KPages.<page>(host); its own helpers (api, esc, $, openPage, settingsGuide...) are used as they are.
//
// Every name on these pages opens its tooltip: on hover, on keyboard focus and with a tap on its "i" button. It holds
// the whole entry (what it does, choices, default, when to change it, cost, needs, the raw name), is never cut short
// (it scrolls when the window is too small) and stays open while the pointer is in it. tests/unit/test_new_pages.py
// checks that each setting and each feature has one.
"use strict";
window.KPages = (() => {
  const X = {
    info: '<circle cx="8" cy="8" r="6.25"/><path d="M8 7.4v3.4M8 5.1v.1"/>',
    home: '<path d="M2.5 7.4 8 2.8l5.5 4.6M4 6.6v6.4h8V6.6"/>',
    out: '<path d="M6.5 3.5h-3v9h9v-3M9.5 2.8h3.7v3.7M13 3 7.6 8.4"/>',
    x: '<path d="m4 4 8 8M12 4l-8 8"/>',
    find: '<circle cx="7" cy="7" r="4.25"/><path d="m10.2 10.2 3.3 3.3"/>',
    back: '<path d="M3 8a5 5 0 1 0 1.6-3.7M3 2.8v2.6h2.6"/>',
    warn: '<path d="M8 2.6 14 13H2zM8 6.6v3M8 11.3v.1"/>',
  };
  const ico = (n) => '<svg class="kp-i" viewBox="0 0 16 16" aria-hidden="true">' + X[n] + "</svg>";

  // ------------------------------------------------------------------------------------------------ what's where
  // Features by what they're for (a feature that's in no list goes under "More", so a new one is never lost).
  const PURPOSE = [
    ["talk", "Talk to it", ["chat", "calls", "voice", "voice_notes", "face", "files", "terminals", "terminal", "telegram"]],
    ["day", "Your day", ["reminders", "alarm", "lidsafe", "checkins", "calendar", "commitments", "deadlines", "startby", "weekly", "quests"]],
    ["study", "Study and classes", ["subjects", "study", "quiz", "exam_season", "capture", "doubts", "hints", "classpacks"]],
    ["notes", "Notes and books", ["library", "gbrain", "finder", "sorter", "notes_sync", "books", "handwritten", "integrate"]],
    ["work", "Research and projects", ["projects", "research", "research_addon", "drafts"]],
    ["google", "Google", ["google", "google_calendar", "classroom_notes", "mail_digest", "digest_email", "reply_drafts", "agent_plan", "drive_upload"]],
    ["mind", "How it thinks and learns", ["mind", "alive", "remember", "retro", "dreaming", "skills", "selfbuild", "compete", "ring", "threads", "learning", "cases", "local_models"]],
    ["run", "Keeping it running", ["awake", "backups", "profile", "space"]],
  ];
  // Where a feature's data goes, in a few words; its own privacy line, whole, is in the panel and the tooltip. "" is
  // "stays on this computer"; one missing here says so if its privacy line does, else "See details".
  const GOES = {
    chat: "Your AI", checkins: "Your AI", capture: "Your AI", files: "Your AI", projects: "Your AI", skills: "Your AI", hints: "Your AI", remember: "Your AI",
    retro: "Your AI", learning: "Your AI", integrate: "Your AI", drafts: "Your AI", voice: "Your AI", books: "Your AI", sorter: "Your AI, sometimes",
    research_addon: "Your AI, if asked", gbrain: "Here, or Google", handwritten: "Here, or Google", voice_notes: "Google", calls: "Google, your call line",
    alarm: "Your call line", lidsafe: "Your call line", exam_season: "", study: "", google: "Google", google_calendar: "Google", classroom_notes: "Google, your AI",
    mail_digest: "Google, your AI", digest_email: "Google", reply_drafts: "Google", agent_plan: "Google", drive_upload: "Google", calendar: "Your calendar",
    notes_sync: "Your GitHub", profile: "Your GitHub", backups: "A folder you pick", research: "Public sources", telegram: "Telegram", classpacks: "You, to forward",
    finder: "", face: "", library: "", cases: "", mind: "", alive: "Your AI, if it thinks", selfbuild: "Your AI, your GitHub", compete: "The AIs you pick", threads: "Your AI", ring: "The AIs you seat", dreaming: "", overlay: "",
  };
  const goes = (m) => (m.id in GOES ? GOES[m.id] : /^(stays|runs entirely|runs on this)/i.test(m.privacy || "") ? "" : "See details");
  const place = (m) => { const g = goes(m); return '<span class="kp-goes' + (g ? "" : " here") + '">' + ico(g ? "out" : "home") + "<span>" + esc(g || "Stays here") + "</span></span>"; };
  // The settings guide's groups, gathered under five headings (a group in none goes last)
  const CLUSTER = [
    ["You", ["you", "availability", "checkins"]],
    ["Reaching you", ["messages", "calls", "alarm", "voice", "face", "phone-app"]],
    ["Study", ["deadlines", "classes", "calendar", "quiz-exams", "books-study"]],
    ["What it knows", ["notes", "gbrain", "concept-graph", "google", "research", "teaching"]],
    ["Kurooto", ["ai", "brain", "alive", "arena", "privacy", "updates-backups", "computer", "dashboard", "addons"]],
  ];

  // --------------------------------------------------------------------------------------------------- small parts
  const words = (s) => String(s).replace(/[._]/g, " ").replace(/^./, (c) => c.toUpperCase());
  const text = (t) => esc(t || "").replace(/`([^`]+)`/g, "<code>$1</code>");
  const sw = (attrs, on, label, off) => '<button type="button" role="switch" class="kp-sw" aria-checked="' + !!on + '" aria-label="' + esc(label) + '" ' + attrs + (off ? " disabled" : "") + "><i></i></button>";
  const infoBtn = (id, name) => '<button type="button" class="kp-info" data-tipb="' + esc(id) + '" aria-label="About ' + esc(name) + '" aria-expanded="false">' + ico("info") + "</button>";
  const search = (page, what, q) => '<label class="kp-find">' + ico("find") + '<input type="search" class="find-in" data-kfind="' + page + '" value="' + esc(q) + '" placeholder="Search ' + what + '" aria-label="Search ' + what + '" autocomplete="off" spellcheck="false"><kbd>/</kbd></label>';
  const rail = (items, sel) => '<nav class="kp-rail" aria-label="Sections">' + items.map((it) => (it.h ? '<p class="kp-rh">' + esc(it.h) + "</p>"
    : '<button type="button" data-sec="' + esc(it.id) + '"' + (it.id === sel ? ' aria-current="true"' : "") + "><span>" + esc(it.t) + "</span>" + (it.n !== undefined && it.n !== "" ? '<span class="n' + (it.mark ? " mark" : "") + '"' + (it.nt ? ' title="' + esc(it.nt) + '"' : "") + ">" + esc(it.n) + "</span>" : "") + "</button>")).join("") + "</nav>";
  const live = (host, page) => host.isConnected && host.dataset.kp === page && current() === page;
  const split = (q) => q.toLowerCase().split(/\s+/).filter(Boolean);
  const hit = (hay, ws) => ws.every((w) => hay.includes(w));

  // ------------------------------------------------------------------------------------------------- the tooltip
  // One element in the top layer (popover), so no scrolling box can cut it. TIPS[id]() gives its inside.
  const TIPS = {};
  let tip = null, tipAt = null, tipT = 0, tipLast = 0, pinned = false;
  function tipEl() {
    if (tip && tip.isConnected) return tip;
    tip = document.createElement("div");
    tip.id = "kp-tip"; tip.className = "kp-tip"; tip.setAttribute("popover", "manual"); tip.setAttribute("role", "tooltip"); tip.tabIndex = -1;
    tip.addEventListener("pointerenter", () => clearTimeout(tipT));
    tip.addEventListener("pointerleave", () => { if (!pinned) hideTip(160); });
    document.body.append(tip);
    return tip;
  }
  function showTip(at, id, pin) {
    clearTimeout(tipT);
    const make = TIPS[id]; if (!make) return;
    const el = tipEl(), quick = pin || performance.now() - tipLast < 400;
    if (tipAt && tipAt !== at) tipAt.setAttribute("aria-expanded", "false");
    tipAt = at; pinned = !!pin;
    el.classList.toggle("quick", quick);
    el.innerHTML = make();
    el.scrollTop = 0;
    if (!el.matches(":popover-open")) el.showPopover();
    const r = at.getBoundingClientRect(), W = innerWidth, H = innerHeight, m = 12;
    el.style.maxHeight = ""; el.style.left = "0px"; el.style.top = "0px";
    const w = el.offsetWidth, h = el.scrollHeight + 2, below = H - r.bottom - m - 6, above = r.top - m - 6;
    const up = h > below && above > below, room = Math.max(up ? above : below, 160);
    el.style.maxHeight = room + "px";
    const hh = Math.min(h, room), left = Math.max(m, Math.min(r.left - 8, W - w - m)), top = up ? r.top - hh - 6 : Math.min(r.bottom + 6, H - hh - m);
    el.style.left = left + "px"; el.style.top = Math.max(m, top) + "px";
    el.style.transformOrigin = Math.round(r.left - left + 10) + "px " + (up ? "100%" : "0%");
    at.setAttribute("aria-describedby", "kp-tip");
    const b = at.matches("[data-tipb]") ? at : null; if (b) b.setAttribute("aria-expanded", "true");
  }
  function hideTip(after = 0) {
    clearTimeout(tipT);
    tipT = setTimeout(() => {
      if (tip && tip.matches(":popover-open")) { tip.hidePopover(); tipLast = performance.now(); }
      if (tipAt) { tipAt.setAttribute("aria-expanded", "false"); tipAt.removeAttribute("aria-describedby"); }
      tipAt = null; pinned = false;
    }, after);
  }
  function tipWire(host) {
    host.onpointerover = (e) => {
      if (e.pointerType === "touch") return;
      const at = e.target.closest("[data-tip], [data-tipb]"); if (!at || at === tipAt || pinned) return;
      clearTimeout(tipT);
      tipT = setTimeout(() => showTip(at, at.dataset.tip || at.dataset.tipb), performance.now() - tipLast < 400 || (tip && tip.matches(":popover-open")) ? 0 : 380);
    };
    host.onpointerout = (e) => { const at = e.target.closest("[data-tip], [data-tipb]"); if (at && !at.contains(e.relatedTarget) && !pinned) hideTip(tipAt ? 160 : 0); };
    if (host.dataset.kptip) return; // the host outlives a page: its listeners are added once
    host.dataset.kptip = "1";
    host.addEventListener("focusin", (e) => { const at = e.target.closest("[data-tipb]"); if (at && at.matches(":focus-visible")) showTip(at, at.dataset.tipb); });
    host.addEventListener("focusout", (e) => { if (e.target.closest("[data-tipb]") && !pinned && !(tip && tip.contains(e.relatedTarget))) hideTip(80); });
  }
  const tapTip = (e) => { // a click or tap on an "i": pinned open until the next click, Esc or another "i"
    const b = e.target.closest("[data-tipb]"); if (!b) return false;
    if (tipAt === b && pinned) hideTip(); else showTip(b, b.dataset.tipb, true);
    return true;
  };
  addEventListener("pointerdown", (e) => { if (tip && tip.matches(":popover-open") && !tip.contains(e.target) && !e.target.closest("[data-tipb]")) hideTip(); }, true);
  addEventListener("keydown", (e) => { if (e.key === "Escape" && tip && tip.matches(":popover-open")) { e.preventDefault(); e.stopImmediatePropagation(); hideTip(); } }, true);
  addEventListener("wheel", (e) => { if (tip && tip.matches(":popover-open") && !tip.contains(e.target)) hideTip(); }, { passive: true, capture: true });
  // The lists' order (look.sort): A to Z, or by topic as they were laid out. "On" and "Changed by you" stay first.
  let AZ = true;
  const setOrder = (sections) => { const l = (sections || []).find((s) => s.section === "look"); AZ = !l || l.values.sort !== "topic"; };
  const byName = (list, name) => (AZ ? [...list].sort((a, b) => String(name(a)).localeCompare(String(name(b)), undefined, { sensitivity: "base", numeric: true })) : list);
  const inOrder = (rows) => { // a group's own rows stay under it
    if (!AZ) return rows;
    const here = new Set(rows), kids = new Map(); for (const r of rows) { const u = here.has(r.under) ? r.under : null; if (!kids.has(u)) kids.set(u, []); kids.get(u).push(r); }
    const walk = (u) => byName(kids.get(u) || [], (r) => r.name).flatMap((r) => [r, ...walk(r)]);
    return walk(null);
  };
  const dl = (rows) => "<dl>" + rows.filter(([, t]) => t).map(([h, t]) => "<dt>" + esc(h) + "</dt><dd>" + t + "</dd>").join("") + "</dl>";

  // --------------------------------------------------------------------------------------------------- Features
  const F = { q: "", open: "", said: {}, log: "", busy: "", hidden: new Set(), showHidden: false, st: null, health: null, need: null };
  const reqTitle = (r) => (r === "telegram" ? "somewhere to talk (the phone app, or Telegram)" : ((F.st && F.st.modules.find((x) => x.id === r)) || { title: words(r) }).title);
  const featTip = (m) => "<h4>" + esc(m.title) + "</h4><p>" + esc(m.description) + "</p>" + dl([
    ["What leaves this computer", esc(m.privacy)],
    ["Needs", m.requires && m.requires.length ? esc(words(m.requires.map(reqTitle).join(", "))) : "Nothing else."],
    ["Right now", m.on ? (m.ready ? "On." : "On, but it " + esc(needs(m)) + ".") : m.ready ? "Off, ready to turn on." : "Off: " + esc(m.why) + "."],
    ["Turning it off", "It stops at once. What it saved stays, and its settings are kept for next time."],
  ]) + '<p class="raw">Its name in commands and settings: <code>' + esc(m.id) + "</code></p>";
  const needs = (m) => (/^needs?\b/.test(m.why || "") ? m.why : "needs a step: " + (m.why || "set it up"));
  const formHtml = (m) => !m.form || m.ready ? "" : '<form class="kp-form" data-form="' + m.id + '"><p>' + esc(m.form.intro) + "</p>"
    + (m.form.steps ? "<ol>" + m.form.steps.map((s) => "<li>" + esc(s) + "</li>").join("") + "</ol>" : "")
    + (m.form.guide ? '<p><a href="' + esc(m.form.guide[1]) + '" target="_blank" rel="noopener">' + esc(m.form.guide[0]) + "</a></p>" : "")
    + (m.form.copy || []).map(([l, v]) => '<div class="kp-copy"><span>' + esc(l) + "</span><code>" + esc(v) + '</code><button type="button" class="kp-b" data-copy="' + esc(v) + '">Copy</button></div>').join("")
    + ((m.form.links || []).length ? "<p>" + m.form.links.map(([l, h]) => '<a href="' + esc(h) + '" target="_blank" rel="noopener">' + esc(l) + "</a>").join("<br>") + "</p>" : "")
    + (m.form.fields || []).map((f) => "<label><span>" + esc(f.label) + "</span>" + (f.type === "textarea" ? '<textarea name="' + esc(f.name) + '" rows="3" placeholder="' + esc(f.placeholder || "") + '"></textarea>'
      : '<input name="' + esc(f.name) + '" type="' + (f.type === "password" ? "password" : "text") + '" placeholder="' + esc(f.placeholder || "") + '" autocomplete="off">') + (f.accept ? '<input type="file" accept="' + esc(f.accept) + '" data-fill="' + esc(f.name) + '">' : "") + "</label>").join("")
    + '<button class="kp-b go" type="submit">Save</button></form>';
  const callSteps = (m) => m.id !== "calls" || m.on ? "" : '<ol class="kp-steps"><li class="' + (F.st.keys.gemini ? "done" : "") + '">A free Gemini key. Calls talk through Gemini Live, whichever AI answers your messages.</li><li class="' + (m.ready ? "done" : "") + '">A free Cloudflare account. Set up makes your own call line on it.</li><li>Pair your phone, on the Phone page.</li></ol>'
    + (F.st.keys.gemini ? "" : '<form class="kp-form" data-gemini><label><span>Gemini API key (<a href="https://aistudio.google.com/apikey" target="_blank" rel="noopener">make one at Google AI Studio</a>)</span><input name="key" autocomplete="off"></label><button class="kp-b go" type="submit">Save key</button></form>');
  const parts = (m) => !m.on || !m.card ? "" : "<h4>Its parts</h4>" + (m.card.lines || []).map((l) => "<p>" + esc(l) + "</p>").join("") + (m.card.toggles || []).map((x) => '<div class="kp-part"><span>' + esc(x.label) + "</span>" + sw('data-card="' + esc(m.id) + '" data-act="' + esc(x.id) + '"', x.on, x.label, x.disabled) + "</div>").join("");
  const LINKS = { mail_digest: ["/confidential", "Confidential mail, summarised on this computer"], projects: ["/proposals", "Proposals waiting for your OK"], voice: ["/voice-id", "Your voice (Voice ID)"] };
  function control(m) { // a row's right end: a switch, or the one step in the way
    if (F.busy === m.id) return '<span class="kp-wait">Setting up</span>';
    if (m.on) return sw('data-off="' + m.id + '"', true, m.title);
    if (m.ready) return sw('data-on="' + m.id + '"', false, m.title);
    return '<button type="button" class="kp-b" data-open="' + m.id + '" data-do="setup">Set up</button>';
  }
  const featRow = (m) => '<div class="kp-row' + (m.on ? " on" : "") + (F.open === m.id ? " sel" : "") + '" data-open="' + m.id + '"><div class="kp-who"><button type="button" class="kp-t" data-open="' + m.id + '" data-tip="f:' + m.id + '">' + esc(m.title) + "</button>" + infoBtn("f:" + m.id, m.title) + '</div><p class="kp-d">' + esc(m.description)
    + (m.on && !m.ready ? '<span class="kp-bad">' + ico("warn") + esc(words(needs(m))) + "</span>" : "") + (F.said[m.id] ? '<span class="' + (F.said[m.id][0] ? "kp-ok" : "kp-bad") + '">' + esc(F.said[m.id][1]) + "</span>" : "") + "</p>" + place(m) + '<div class="kp-end">' + control(m) + "</div></div>";
  function featPanel(m) {
    const setN = m.on && F.sets ? (F.sets.find((s) => s.section === m.id) || { values: {} }) : { values: {} }, n = Object.keys(setN.values).length;
    return '<aside class="kp-panel" aria-label="' + esc(m.title) + '"><header><h3 tabindex="-1">' + esc(m.title) + '</h3><button type="button" class="kp-x" data-shut aria-label="Close">' + ico("x") + "</button></header>"
      + '<div class="kp-pb"><p class="lead">' + esc(m.description) + "</p>"
      + '<div class="kp-act">' + (m.on ? '<button type="button" class="kp-b" data-off="' + m.id + '">Turn off</button>' : m.ready ? '<button type="button" class="kp-b go" data-on="' + m.id + '">Turn on</button>' : m.setup ? '<button type="button" class="kp-b go" data-setup="' + m.id + '"' + (F.busy ? " disabled" : "") + ">Set up</button>" : m.id === "telegram" ? '<a class="kp-b go" href="/setup#telegram">Connect on the setup page</a>' : "")
      + (n ? '<button type="button" class="kp-b" data-settings="' + m.id + '">' + n + (n === 1 ? " setting" : " settings") + "</button>" : "")
      + (m.on ? "" : F.hidden.has(m.id) ? '<button type="button" class="kp-b quiet" data-unhide="' + m.id + '">Show in the list again</button>' : '<button type="button" class="kp-b quiet" data-hide="' + m.id + '">Hide from the list</button>') + "</div>"
      + (!m.ready ? '<p class="kp-bad">' + ico("warn") + esc(words(needs(m))) + "</p>" : "") + '<div class="kp-log" id="kp-log" aria-live="polite">' + F.log + "</div>"
      + callSteps(m) + formHtml(m) + parts(m)
      + "<h4>What leaves this computer</h4><p>" + esc(m.privacy) + "</p>"
      + (m.requires && m.requires.length ? "<h4>Needs</h4><p>" + esc(words(m.requires.map(reqTitle).join(", "))) + "</p>" : "")
      + (LINKS[m.id] && m.on ? '<p><a href="' + LINKS[m.id][0] + '" target="_blank" rel="noopener">' + esc(LINKS[m.id][1]) + "</a></p>" : "") + "</div></aside>";
  }
  const featHay = (m) => [m.title, m.id, m.description, m.privacy, m.on ? "" : m.why, ...(((F.sets || []).find((s) => s.section === m.id) || {}).values ? Object.keys(F.sets.find((s) => s.section === m.id).values).map((k) => m.id + "." + k + " " + words(k)) : [])].join("\n").toLowerCase();
  function featList() {
    const ms = F.st.modules.filter((m) => !m.addon && m.id !== "overlay" && !m.bundle), ws = split(F.q), hid = (m) => !m.on && F.hidden.has(m.id);
    const seen = ms.filter((m) => (ws.length ? hit(featHay(m), ws) : !hid(m)));
    const known = new Set(PURPOSE.flatMap(([, , ids]) => ids)), order = (ids) => ids.map((id) => seen.find((m) => m.id === id)).filter(Boolean);
    const groups = [["on", "On", PURPOSE.flatMap(([, , ids]) => order(ids)).concat(seen.filter((m) => !known.has(m.id))).filter((m) => m.on)],
      ...byName(PURPOSE, ([, t]) => t).map(([id, t, ids]) => [id, t, order(ids).filter((m) => !m.on)]), ["more", "More", seen.filter((m) => !known.has(m.id) && !m.on)]].map(([id, t, l]) => [id, t, byName(l, (m) => m.title)]).filter(([, , l]) => l.length);
    return { groups, total: ms.length, on: ms.filter((m) => m.on).length, hidden: ms.filter(hid) };
  }
  function drawFeatures(host, first) {
    const { groups, total, on, hidden } = featList(), open = F.st.modules.find((m) => m.id === F.open);
    for (const m of F.st.modules) TIPS["f:" + m.id] = () => featTip(m);
    const bad = ((F.health || {}).results || []).filter((r) => r.ok === false);
    const list = (F.q || !SETUP_LEFT.length ? "" : '<p class="kp-note">Setup has ' + SETUP_LEFT.length + (SETUP_LEFT.length === 1 ? " step" : " steps") + " left: " + SETUP_LEFT.map((x) => '<a href="' + esc(x.link) + '" title="' + esc(x.what) + '">' + esc(x.title) + "</a>").join(", ") + "</p>")
      + (F.q ? "" : bad.map((r) => '<p class="kp-note bad">' + ico("warn") + "<span><b>" + esc(r.title) + ".</b> " + esc(r.detail) + (r.fix_label ? "" : r.help ? " " + esc(r.help) : "") + "</span>" + (r.fix_label ? '<button type="button" class="kp-b" data-fix="' + esc(r.id) + '">' + esc(r.fix_label) + "</button>" : "") + "</p>").join(""))
      + groups.map(([id, t, l]) => '<section class="kp-g" id="kp-' + id + '"><h3>' + esc(t) + '</h3><div class="kp-rows">' + l.map(featRow).join("") + "</div></section>").join("")
      + (groups.length ? "" : '<p class="kp-none">No feature matches "' + esc(F.q) + '". A plugin might: try the <button type="button" class="kp-link" data-page="plugins">Plugins page</button>.</p>')
      + (hidden.length && !F.q ? '<p class="kp-foot">' + hidden.length + " hidden. " + (F.showHidden ? "" : '<button type="button" class="kp-link" data-showhid>Show them</button>') + "</p>" + (F.showHidden ? '<div class="kp-rows">' + hidden.map(featRow).join("") + "</div>" : "") : "");
    paint(host, "features", first, rail([...groups.map(([id, t, l]) => ({ id, t, n: l.length }))], ""), search("features", "features and what they do", F.q), F.q ? groups.reduce((n, g) => n + g[2].length, 0) + " of " + total : on + " on, " + (total - on) + " off", list, open ? featPanel(open) : "");
  }
  // The frame: draws once, then only what changed, so typing and scrolling stay where they are
  function paint(host, page, first, railHtml, findHtml, count, listHtml, panelHtml) {
    let kp = host.querySelector(":scope > .kp");
    if (first || !kp || host.dataset.kp !== page) {
      hideTip();
      host.dataset.kp = page;
      host.innerHTML = '<div class="kp kp-' + page + '"><div class="kp-side"></div><div class="kp-main"><div class="kp-top">' + findHtml + '<span class="kp-count" aria-live="polite"></span><select class="kp-sort" aria-label="Order of the list"><option value="az">A to Z</option><option value="topic">By topic</option></select></div><div class="kp-list"></div></div><div class="kp-aside"></div></div>';
      kp = host.querySelector(".kp");
      const inp = kp.querySelector(".find-in");
      inp.oninput = () => { const S = { features: F, plugins: P, settings: G }[page]; S.q = inp.value; DRAW[page](host); kp.querySelector(".kp-list").scrollTop = 0; };
      inp.onkeydown = (e) => { if (e.key === "Escape" && inp.value) { e.preventDefault(); e.stopPropagation(); inp.value = ""; inp.oninput(); } };
      kp.querySelector(".kp-sort").onchange = async (e) => { e.stopPropagation(); AZ = e.target.value === "az"; DRAW[page](host); await api("settings", { key: "look.sort", value: e.target.value }); if (page === "settings") { await loadSettings(); if (live(host, page)) drawSettings(host); } };
      tipWire(host);
      kp.querySelector(".kp-list").addEventListener("scroll", () => spy(kp), { passive: true });
    }
    const side = kp.querySelector(".kp-side"), top = side.scrollTop; side.innerHTML = railHtml; side.scrollTop = top;
    kp.querySelector(".kp-count").textContent = count; kp.querySelector(".kp-sort").value = AZ ? "az" : "topic";
    const lst = kp.querySelector(".kp-list"), at = lst.scrollTop; lst.innerHTML = listHtml; lst.scrollTop = at;
    const as = kp.querySelector(".kp-aside"), pat = as.scrollTop, had = as.firstElementChild; as.innerHTML = panelHtml; if (had && panelHtml) as.scrollTop = pat;
    if (tipAt && !tipAt.isConnected) { // the rows were drawn again: the tooltip goes with its "i", or closes when that's gone
      const now = tipAt.dataset.tipb && host.querySelector('[data-tipb="' + CSS.escape(tipAt.dataset.tipb) + '"]');
      if (now) { tipAt = now; now.setAttribute("aria-expanded", "true"); now.setAttribute("aria-describedby", "kp-tip"); } else hideTip();
    }
    as.classList.toggle("still", !!had); kp.classList.toggle("open", !!panelHtml);
    spy(kp);
  }
  function spy(kp) { // the section you're looking at, marked in the list on the left (Features only: one long list)
    if (!kp.classList.contains("kp-features")) return;
    const lst = kp.querySelector(".kp-list"), top = lst.getBoundingClientRect().top + 60, secs = [...lst.querySelectorAll(".kp-g")];
    const cur = [...secs].reverse().find((s) => s.getBoundingClientRect().top <= top) || secs[0];
    for (const b of kp.querySelectorAll(".kp-rail button")) { if (cur && "kp-" + b.dataset.sec === cur.id) b.setAttribute("aria-current", "true"); else b.removeAttribute("aria-current"); }
  }
  async function loadFeatures() {
    const [st, sets, health] = await Promise.all([api("state"), api("settings").catch(() => ({ sections: [] })), api("health").catch(() => ({}))]);
    F.st = st; F.sets = sets.sections || []; F.health = health; setOrder(F.sets);
    const look = F.sets.find((x) => x.section === "look");
    F.hidden = new Set((look && look.values.hidden_features) || []);
    HIDDEN_F = new Set(F.hidden); setupLeft(st.setup);
  }
  async function features(host) {
    host.onclick = host.onchange = host.onsubmit = null;
    if (FIND.features) { F.q = FIND.features; FIND.features = ""; const m = F.st && F.st.modules.find((x) => x.title.startsWith(F.q)); if (m) F.open = m.id; }
    await loadFeatures(); if (current() !== "features") return;
    drawFeatures(host, true); actions(host, "features");
  }
  const DRAW = { features: (h) => drawFeatures(h), plugins: (h) => drawPlugins(h), settings: (h) => drawSettings(h) };
  const LOAD = { features: loadFeatures, plugins: loadPlugins };

  // ---------------------------------------------------------------------------- what the two lists' buttons do
  function actions(host, page) {
    const S = page === "features" ? F : P;
    const again = async () => { await LOAD[page](); if (live(host, page)) DRAW[page](host); };
    const say = (t, html) => { S.log = html ? t : esc(t || "").replace(/\n/g, "<br>"); const l = $("#kp-log"); if (l) l.innerHTML = S.log; };
    host.onsubmit = async (e) => {
      e.preventDefault();
      const f = e.target, values = Object.fromEntries([...f.querySelectorAll("input:not([type=file]), textarea")].map((i) => [i.name, i.value]));
      if (f.dataset.build !== undefined) { const r = await api("builds/ask", { what: values.what, public: !!(f.elements.public && f.elements.public.checked) }); if (r.ok) f.reset(); say(r.message || r.error || ""); await built(host); return; }
      if (f.dataset.addlink !== undefined) { P.wait = true; say("Reading its card…"); const r = await api("addons/look", { url: (values.url || "").trim(), ref: (values.ref || "").trim() }); say(r.ok ? "" : r.message); if (r.ok) P.card = { ...r, kind: "add" }; drawPlugins(host); return; }
      if (f.dataset.gemini !== undefined) { const r = await api("keys/gemini", { key: values.key }); say(r.ok ? "Key saved. Now press Set up." : r.error); if (r.ok) await again(); return; }
      const r = await api("modules/configure", { id: f.dataset.form, values });
      say(r.message || "");
      if (r.open) { // a browser may stop a tab opened after waiting: the link always works
        try { window.open(r.open, "_blank", "noopener"); } catch { /* the link below */ }
        say('<p><a class="kp-b go" href="' + esc(r.open) + '" target="_blank" rel="noopener">Open Google sign-in</a></p><p>After you approve, Google brings you back to a page on this computer that says "Signed in with Google". This panel then moves on by itself.</p>', true);
        const id = f.dataset.form, run = (S.waitRun = (S.waitRun || 0) + 1);
        for (let i = 0; i < 300 && run === S.waitRun && live(host, page); i++) { await new Promise((ok) => setTimeout(ok, 3000)); const m = (await api("state")).modules.find((x) => x.id === id); if (m && m.ready) { say("Signed in."); await again(); return; } }
      } else if (r.ok) await again();
    };
    host.onchange = async (e) => { const t = e.target; if (t.dataset.fill && t.files[0]) t.closest("form").querySelector('[name="' + t.dataset.fill + '"]').value = await t.files[0].text(); };
    host.onclick = async (e) => {
      if (tapTip(e)) return;
      const t = e.target.closest("button, a, [data-open]"); if (!t) return;
      const d = t.dataset;
      if (d.sec) { if (page === "features") { const s = $("#kp-" + d.sec); if (s) s.scrollIntoView({ block: "start", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" }); } else { P.view = d.sec; P.open = ""; P.log = ""; drawPlugins(host); host.querySelector(".kp-list").scrollTop = 0; } return; }
      if (d.page) { openPage(d.page); return; }
      if (d.settings) { G.jump = d.settings; openPage("settings"); return; }
      if (d.shut !== undefined) { const was = S.open; S.open = ""; S.log = ""; DRAW[page](host); const b = host.querySelector('.kp-t[data-open="' + was + '"]'); if (b) b.focus({ preventScroll: true }); return; }
      if (d.showhid !== undefined) { F.showHidden = true; drawFeatures(host); return; }
      if (d.copy !== undefined) { (navigator.clipboard ? navigator.clipboard.writeText(d.copy) : Promise.reject()).then(() => { t.textContent = "Copied"; setTimeout(() => { t.textContent = "Copy"; }, 1600); }).catch(() => { t.textContent = "Press Ctrl+C"; }); return; }
      if (d.hide || d.unhide) { if (d.hide) F.hidden.add(d.hide); else F.hidden.delete(d.unhide); HIDDEN_F = new Set(F.hidden); F.open = ""; await saveHiddenF(); drawFeatures(host); return; }
      if (d.on || d.off) {
        const id = d.on || d.off;
        if (t.matches(".kp-sw")) t.setAttribute("aria-checked", String(!!d.on)); // answers at once; the reload says what happened
        t.disabled = true;
        if (d.on) {
          if (F.hidden.delete(id)) { HIDDEN_F = new Set(F.hidden); await saveHiddenF(); }
          const r = await api("modules/enable", { ids: [id] }), one = (r.results || {})[id] || {};
          const left = Object.values(r.setup || {}).flatMap((ss) => ss.filter((s) => !s.done).map((s) => "<li>" + esc(s.what) + (s.how ? ": " + esc(s.how) : "") + (s.undo ? "<br>To undo: " + esc(s.undo) : "") + "</li>"));
          S.log = left.length ? "<p>To finish setting it up:</p><ul>" + left.join("") + "</ul>" : "";
          S.said[id] = one.ok === false || left.length ? [one.ok !== false, one.message || ""] : undefined;
          if (left.length || one.ok === false) S.open = page === "features" ? id : S.open;
        } else { const r = await api("modules/disable", { id }); S.said[id] = undefined; S.log = r.message && !/ is off\.?$/.test(r.message) ? esc(r.message) : ""; if (S.log && page === "features") S.open = id; }
        await again(); return;
      }
      if (d.card) { const r = await api("modules/card", { id: d.card, act: d.act, value: t.getAttribute("aria-checked") !== "true" }); await again(); say(r.message || r.error || ""); return; }
      if (d.fix) { t.disabled = true; const r = await api("health/fix", { id: d.fix }); await again(); say(r.message || ""); return; }
      if (d.setup) {
        const id = d.setup, r = await api("modules/setup", { id });
        if (r.started === false) { say(r.message); return; }
        S.busy = id; DRAW[page](host);
        let lines = [];
        for (;;) { const p = await api("progress"); lines = p.lines.map((l) => l.line); say(linkify(lines.join("\n")).replace(/\n/g, "<br>"), true); if (!p.installing) break; await new Promise((ok) => setTimeout(ok, 1000)); }
        S.busy = ""; const end = [...lines].reverse().find((l) => /^[✓✗]/.test(l)) || "";
        S.said[id] = end ? [end.startsWith("✓"), end.slice(1).trim()] : undefined; await again(); return;
      }
      if (page === "plugins" && (await pluginClick(host, d, t, say, again))) return;
      if (d.open !== undefined && !e.target.closest("a")) { S.open = S.open === d.open && !d.do ? "" : d.open; S.log = ""; DRAW[page](host); }
    };
    host.onkeydown = (e) => { if (e.key === "Escape" && S.open && !e.defaultPrevented) { e.preventDefault(); e.stopPropagation(); S.open = ""; DRAW[page](host); } };
  }

  // ---------------------------------------------------------------------------------------------------- Plugins
  const P = { q: "", view: "", open: "", said: {}, log: "", busy: "", al: null, card: null };
  // Build one (0.12.0): what you asked for, and each step's buttons (selfbuild/make.py rows())
  async function loadBuilds() { P.bl = await api("builds").catch(() => ({ on: false, builds: [] })); }
  const buildRow = (b) => '<article class="kp-build"><h4>' + esc(b.title) + ' <span class="' + (b.status === "failed" ? "bad" : b.status === "ready" || b.status === "card" ? "wait" : "") + '">' + esc(b.state) + "</span></h4>"
    + (b.text ? '<div class="kp-card">' + esc(b.text) + "</div>" : "") + (b.url ? '<p><a href="' + esc(b.url) + '" target="_blank" rel="noopener">' + esc(short(b.url)) + "</a></p>" : b.repo && b.status === "added" ? "<p>Its code: <code>" + esc(b.repo) + "</code></p>" : "")
    + (b.buttons.length ? '<div class="kp-act">' + b.buttons.map(([l, act], i) => '<button type="button" class="kp-b' + (i ? "" : " go") + '" data-bact="' + esc(act) + '" data-bid="' + esc(b.id) + '">' + esc(l) + "</button>").join("") + "</div>" : "") + "</article>";
  const buildRows = () => (P.bl.builds || []).map(buildRow).join("");
  function buildView(own) {
    const B = P.bl || { on: false }, sb = P.st.modules.find((m) => m.id === "selfbuild"); if (sb) TIPS["f:selfbuild"] = () => featTip(sb);
    const intro = "<h3>Build one</h3><p class=\"kp-intro\">Say what Kurooto should be able to do. Your AI writes it as a plugin of yours. You see what it may reach before it's built, and what it did when it was tried before you add it.</p>";
    const off = sb ? '<div class="kp-part"><span class="kp-lab">Build plugins ' + infoBtn("f:selfbuild", "Build plugins") + "</span>" + sw((sb.on ? "data-off" : "data-on") + '="selfbuild"', sb.on, "Build plugins", !sb.on && !sb.ready) + "</div>" : "";
    const form = B.on ? '<form class="kp-form wide" data-build><label><span>What should it do?</span><textarea name="what" rows="3" maxlength="2000" required placeholder="Log how much water I drink, and tell me in the evening if it was under two litres"></textarea></label>'
      + (B.github ? '<label class="kp-trust"><input type="checkbox" name="public" value="1"><span>Make its repository public. Otherwise only you can see it.</span></label>' : "")
      + '<button class="kp-b go" type="submit">Plan it</button><p class="kp-foot">' + (B.github ? "Its code goes to a repository on your GitHub (" + esc(B.github) + ") when you add it." : B.wants_github ? "Its code stays on this computer. To keep it on GitHub too, install GitHub's gh and run <code>gh auth login</code> in a terminal." : "Its code stays on this computer (Keep them on GitHub is off).") + "</p></form>" : "";
    const wait = sb && !sb.on && !sb.ready ? '<p class="kp-bad">' + ico("warn") + esc(sb.why) + "</p>" : "";
    return intro + off + wait + form + '<div class="kp-log" id="kp-log" aria-live="polite">' + P.log + '</div><div class="kp-builds">' + (B.on ? buildRows() : "") + '</div><h3 class="kp-also">Or write one yourself</h3>' + own;
  }
  async function built(host, all) { // a step ended while you look: only the list changes, so what you're typing stays
    if (P.view !== "build" || !host.querySelector(".kp-builds")) { if (all && host.querySelector(".kp-plugins")) { await loadPlugins(); drawPlugins(host); } return; }
    await (all ? loadPlugins() : loadBuilds()); const box = host.querySelector("[data-build] textarea"); if (all && !(box && box.value)) { P.log = ""; drawPlugins(host); return; } // the counts too
    const el = host.querySelector(".kp-builds"), log = host.querySelector("#kp-log"); if (el) el.innerHTML = P.bl.on ? buildRows() : ""; if (log) log.innerHTML = P.log = "";
  }
  async function loadPlugins() { const [st, al, sets] = await Promise.all([api("state"), api("addons").catch(() => ({ linked: [], kept: [], official: [] })), api("settings").catch(() => ({ sections: [] })), loadBuilds()]); P.st = F.st = st; P.al = al; F.sets = sets.sections || []; setOrder(F.sets); const look = F.sets.find((x) => x.section === "look"); F.hidden = new Set((look && look.values.hidden_features) || []); }
  const local = (url) => /^(\/|~|[a-z]:[\\/]|file:)/i.test(String(url || "")); // added from a folder of this computer
  const mine = (name) => ((P.bl || {}).builds || []).some((b) => b.name === name && b.status === "added");
  const short = (url) => String(url || "").replace(/^https?:\/\//, "").replace(/\.git$/, "");
  function plugList() { // installed: by link (with the official ones you have), then your own folder's
    const off = P.al.official || [], mods = P.st.modules, linked = (P.al.linked || []).map((r) => {
      const o = off.find((x) => x.name === r.name && (x.have === "official" || x.have === "update"));
      return { id: r.name, title: r.title || r.name, line: (o && o.line) || r.description || (mods.find((m) => m.linked === r.name) || {}).description || "", from: o ? "Official" : r.boxed ? "Made itself" : mine(r.name) ? "Built here" : local(r.url) ? "This computer" : short(r.url), kind: "link", rec: r, off: o, mods: mods.filter((m) => m.linked === r.name), problem: r.problem };
    });
    const own = mods.filter((m) => m.addon && !m.linked).map((m) => ({ id: "own:" + m.id, title: m.title, line: m.description, from: "Your folder", kind: "own", mods: [m] }));
    return { installed: [...linked, ...own], official: off.filter((o) => !o.have || o.have === "other").map((o) => ({ id: "off:" + o.name, title: o.title, line: o.line, from: "Official", kind: "offer", off: o, mods: [] })) };
  }
  const plugTip = (p) => "<h4>" + esc(p.title) + "</h4><p>" + esc(p.line) + "</p>" + dl([
    ["Where it's from", p.kind === "own" ? "Your own plugins folder." : esc(p.from === "Official" ? "Kurooto's official list, " + short((p.off || {}).url) : p.from)],
    ["Version", p.rec ? "Pinned to one commit, <code>" + esc(String(p.rec.commit).slice(0, 12)) + "</code>. It never updates by itself." : p.off ? esc(p.off.tag) + ", <code>" + esc(p.off.commit.slice(0, 12)) + "</code>" : ""],
    ["Needs", p.off ? esc(p.off.needs) : p.mods.length ? esc([...new Set(p.mods.flatMap((m) => m.requires || []))].map(reqTitle).join(", ") || "Nothing else.") : ""],
    ["What leaves this computer", esc(p.mods.map((m) => m.privacy).filter(Boolean).join(" ")) || (p.kind === "offer" ? "Its card says, before anything is added." : "")],
    ["What it can do", p.rec && p.rec.boxed ? "Kurooto made it for itself. It runs in a sandbox of its own: no internet, no programs, none of your files." : "A plugin's code runs inside Kurooto. It can only reach the sites and programs its card names."],
  ]) + '<p class="raw">Its name: <code>' + esc(p.id.replace(/^\w+:/, "")) + "</code></p>";
  const plugRow = (p) => { const one = p.mods.length === 1 ? p.mods[0] : null; TIPS["p:" + p.id] = () => plugTip(p);
    return '<div class="kp-row' + (p.mods.some((m) => m.on) ? " on" : "") + (P.open === p.id ? " sel" : "") + '" data-open="' + esc(p.id) + '"><div class="kp-who"><button type="button" class="kp-t" data-open="' + esc(p.id) + '" data-tip="p:' + esc(p.id) + '">' + esc(p.title) + "</button>" + infoBtn("p:" + p.id, p.title) + '</div><p class="kp-d">' + esc(p.line)
      + (p.problem ? '<span class="kp-bad">' + ico("warn") + "It didn't load: " + esc(p.problem) + "</span>" : "") + '</p><span class="kp-goes plain">' + esc(p.kind === "offer" ? p.off.tag : p.from) + '</span><div class="kp-end">'
      + (p.kind === "offer" ? (p.off.have === "other" ? '<span class="kp-wait">Another copy added</span>' : '<button type="button" class="kp-b" data-aloff="' + esc(p.off.name) + '">Add</button>') : p.off && p.off.have === "update" ? '<button type="button" class="kp-b go" data-alcheck="' + esc(p.off.name) + '">Update</button>' : one ? (one.on || one.ready ? sw((one.on ? "data-off" : "data-on") + '="' + one.id + '"', one.on, p.title) : '<button type="button" class="kp-b" data-open="' + esc(p.id) + '" data-do="1">Set up</button>') : p.mods.length ? '<span class="kp-wait">' + p.mods.filter((m) => m.on).length + " of " + p.mods.length + " on</span>" : "") + "</div></div>"; };
  function plugPanel(p) {
    const r = p.rec || {}, o = p.off;
    return '<aside class="kp-panel" aria-label="' + esc(p.title) + '"><header><h3>' + esc(p.title) + '</h3><button type="button" class="kp-x" data-shut aria-label="Close">' + ico("x") + '</button></header><div class="kp-pb"><p class="lead">' + esc(p.line) + '</p><div class="kp-act">'
      + (p.kind === "offer" ? '<button type="button" class="kp-b go" data-aloff="' + esc(o.name) + '">Read its card, then add</button>' : p.kind === "link" ? '<button type="button" class="kp-b" data-alcheck="' + esc(p.id) + '">Check for an update</button><button type="button" class="kp-b quiet" data-alremove="' + esc(p.id) + '">Remove</button>' : "") + "</div>"
      + (p.problem ? '<p class="kp-bad">' + ico("warn") + "It didn't load: " + esc(p.problem) + "</p>" : "") + '<div class="kp-log" id="kp-log" aria-live="polite">' + P.log + "</div>"
      + p.mods.map((m) => '<div class="kp-part"><span><b>' + esc(m.title) + "</b>" + (p.mods.length > 1 ? "<br>" + esc(m.description) : "") + "</span>" + (m.on || m.ready ? sw((m.on ? "data-off" : "data-on") + '="' + m.id + '"', m.on, m.title) : m.setup ? '<button type="button" class="kp-b" data-setup="' + m.id + '">Set up</button>' : "") + "</div>" + (m.ready ? "" : '<p class="kp-bad">' + ico("warn") + esc(words(needs(m))) + "</p>") + formHtml(m) + parts(m) + "<h4>What leaves this computer</h4><p>" + esc(m.privacy) + "</p>").join("")
      + (o ? "<h4>Needs</h4><p>" + esc(o.needs) + "</p>" : "") + (r.url || o ? '<h4>Its code</h4><p>' + (local(r.url) ? "<code>" + esc(r.url) + "</code>" : '<a href="' + esc(r.url || o.url) + '" target="_blank" rel="noopener">' + esc(short(r.url || o.url)) + "</a>") + "<br>Pinned to <code>" + esc(String(r.commit || o.commit).slice(0, 12)) + "</code>" + (o ? " (" + esc(o.tag) + ")" : "") + ". It never updates by itself.</p>" : "") + "</div></aside>";
  }
  function cardPanel(c) { // what it may do, read before anything is added or updated
    return '<aside class="kp-panel" aria-label="Its card"><header><h3>' + (c.kind === "update" ? "What this update brings" : "Read this before adding it") + '</h3></header><div class="kp-pb">' + (c.changes_text ? '<div class="kp-card">' + esc(c.changes_text) + "</div>" : "") + '<div class="kp-card">' + esc(c.text) + "</div>"
      + (c.card && c.card.code && c.card.code.length ? '<label class="kp-trust"><input type="checkbox" data-alcode><span>I trust this code. It runs inside Kurooto, with its access to this computer.</span></label>' : "") + '<div class="kp-log" id="kp-log" aria-live="polite">' + P.log + '</div><div class="kp-act"><button type="button" class="kp-b go" data-aladd="' + esc(c.token) + '">' + (c.kind === "update" ? "Update" : "Add it") + '</button><button type="button" class="kp-b" data-aldrop="' + esc(c.token) + '">Don\'t add</button></div></div></aside>';
  }
  function drawPlugins(host, first) {
    const pl = plugList(), installed = byName(pl.installed, (p) => p.title), official = byName(pl.official, (p) => p.title), all = [...installed, ...official], ws = split(P.q), ov = P.st.modules.find((m) => m.id === "overlay");
    if (!P.view) P.view = installed.length ? "installed" : "official";
    const show = (l) => l.filter((p) => !ws.length || hit([p.title, p.line, p.from, p.id].join("\n").toLowerCase(), ws)), rows = (l) => '<div class="kp-rows">' + l.map(plugRow).join("") + "</div>";
    const kept = (P.al.kept || []).map((k) => '<p class="kp-foot">' + esc(k.name) + (k.why === "removed" && !installed.some((p) => p.id === k.name) ? " was removed." : ": the version before this one is kept.") + ' <button type="button" class="kp-link" data-alundo="' + esc(k.name) + '">Undo</button></p>').join("");
    const views = {
      installed: () => "<h3>Installed</h3>" + (installed.length ? rows(installed) : '<p class="kp-none">No plugins yet. The official ones are a good start, or add any from its git address.</p>') + kept,
      official: () => "<h3>Official</h3><p class=\"kp-intro\">Made and checked with Kurooto, each fixed at the version that was checked.</p>" + (official.length ? rows(official) : '<p class="kp-none">You have all of them.</p>'),
      build: () => buildView("<p class=\"kp-intro\">A plugin of your own is a folder with a <code>modules</code> folder of Python in it. Point Kurooto at the folder and what's inside shows up under Installed, off until you turn it on.</p>"
        + (ov ? (ov.ready ? '<div class="kp-part"><span>Load plugins from your folder</span>' + sw((ov.on ? "data-off" : "data-on") + '="overlay"', ov.on, "Load plugins from your folder") + "</div>" : formHtml(ov)) : "") + '<p><a href="https://avtarfr.github.io/kurooto/wiki/dev/selfbuild.html" target="_blank" rel="noopener">How to write a plugin</a></p>'),
      link: () => "<h3>Add by link</h3><p class=\"kp-intro\">Paste the address of a plugin's git repository. You read what it may do before anything is added, and it stays at that version until you say otherwise.</p>" + '<form class="kp-form wide" data-addlink><label><span>Git address</span><input name="url" placeholder="https://github.com/someone/kurooto-habits" autocomplete="off" spellcheck="false" required></label><label><span>Tag, branch or commit (leave empty for the newest)</span><input name="ref" autocomplete="off" spellcheck="false"></label><button class="kp-b go" type="submit">Look at it</button></form>' + (P.card ? "" : '<div class="kp-log" id="kp-log" aria-live="polite">' + P.log + "</div>") + kept,
    };
    const found = show(all), open = all.find((p) => p.id === P.open);
    paint(host, "plugins", first, rail([{ id: "installed", t: "Installed", n: installed.length }, { id: "official", t: "Official", n: official.length }, { id: "build", t: "Build one" }, { id: "link", t: "Add by link" }], ws.length ? "" : P.view), search("plugins", "plugins", P.q), ws.length ? found.length + " of " + all.length : installed.length + " installed",
      '<section class="kp-g">' + (ws.length ? (found.length ? rows(found) : '<p class="kp-none">No plugin matches "' + esc(P.q) + '".</p>') : views[P.view]()) + "</section>", P.card ? cardPanel(P.card) : open ? plugPanel(open) : "");
  }
  async function pluginClick(host, d, t, say, again) {
    if (d.aloff || d.alcheck) {
      t.disabled = true; P.open = d.alcheck || "off:" + d.aloff; P.log = d.aloff ? "Fetching its card…" : "Looking for a newer version…"; drawPlugins(host);
      const r = await api(d.aloff ? "addons/look" : "addons/check", d.aloff ? { official: d.aloff } : { name: d.alcheck });
      P.log = r.ok && !r.same ? "" : esc(r.message || ""); if (r.ok && !r.same) P.card = { ...r, kind: d.aloff ? "add" : "update" };
      drawPlugins(host); return true;
    }
    if (d.aladd) {
      const box = host.querySelector("[data-alcode]"); if (box && !box.checked) { say("Tick the box first: its code runs inside Kurooto."); return true; }
      t.disabled = true; const r = await api("addons/" + (P.card.kind === "update" ? "update" : "add"), { token: d.aladd, code: !!box });
      P.log = esc(r.message || ""); if (r.ok) { P.open = (P.card.card || {}).name || ""; P.card = null; P.view = "installed"; } await again(); return true;
    }
    if (d.bact) {
      t.disabled = true; const r = await api("builds/act", { id: d.bid, act: d.bact }); P.log = "";
      if (d.bact === "add" || d.bact === "undo") { await again(); } else await built(host);
      say(r.message || r.error || ""); return true;
    }
    if (d.aldrop) { await api("addons/drop", { token: d.aldrop }); P.card = null; P.log = ""; await again(); return true; }
    if (d.alremove || d.alundo) { const r = await api(d.alremove ? "addons/remove" : "addons/undo", { name: d.alremove || d.alundo }); P.log = ""; P.open = ""; P.said.note = r.message; await again(); return true; }
    return false;
  }
  async function plugins(host) { host.onclick = host.onchange = host.onsubmit = null; await loadPlugins(); if (current() !== "plugins") return; drawPlugins(host, true); actions(host, "plugins"); }

  // --------------------------------------------------------------------------------------------------- Settings
  const G = { q: "", sec: "", jump: "", secs: [], guide: null, row: {}, said: {} };
  const FIXED = { "look.layout": [["dense", "One full-screen board"], ["roomy", "Bigger panes and type"]], "notes.layout": [["kurooto", "Kurooto: a folder per subject"], ["zettelkasten", "Zettelkasten"]], "look.links_in": [["default", "The default browser"], ["here", "This browser"]] };
  const entry = (key) => G.guide.settings[key] || (G.guide.parents || {})[key] || null;
  const nameOf = (key) => { const e = entry(key); return (e && e.name) || words(key.split(".").slice(-1)[0]); };
  const at = (o, path) => path.split(".").reduce((x, k) => (x === null || x === undefined ? undefined : x[k]), o);
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const plainText = (v) => (v === true ? "on" : v === false ? "off" : v === null || v === undefined || v === "" ? "nothing" : Array.isArray(v) ? (v.length ? v.join(", ") : "nothing") : typeof v === "object" ? JSON.stringify(v) : String(v));
  const tidy = (l) => String(l).replace(/^[\w-]+: (.)/, (_, c) => c.toUpperCase()).replace(/ \((since |before )?\d+\.\d+(\.\d+)?\)$/, ""); // "stable: older and steadier" → "Older and steadier"
  const label = (r, v) => { const o = (r.choices || []).find(([id]) => id === v); return o ? tidy(o[1]) : Array.isArray(v) && r.choices ? (v.map((x) => (r.choices.find(([id]) => id === x) || [x, x])[1]).join(", ") || "nothing") : plainText(v) + (r.unit && typeof v === "number" ? " " + r.unit : ""); };
  // Two sections show something instead of a setting (a command to bind, your Claude accounts), so the guide has no
  // entry for them: theirs.
  const SHOWN = {
    quick_ask: { values: "Nothing to change here: it's the command to copy.", default: "The command for this computer.", when: "Never; the key you bind it to is set in your system's own settings.", cost: "Nothing by itself. What you ask in the window goes to your AI.", needs: "A desktop, and Kurooto running." },
    claude_accounts: { values: "A name of your own for each account you added.", default: "Your usual Claude sign-in, and no others.", when: "Rename one to tell two accounts apart. Its id stays the same.", cost: "What you ask goes to the account that answers, and counts towards that account's limits.", needs: "Claude Code installed, and each account signed in on this computer." },
  };
  // The guide's text about a setting, with a choice's or another setting's plain name where it has the raw one
  const said = (r, t) => esc(t || "").replace(/`([^`]+)`/g, (whole, c) => {
    const raw = c.replace(/&quot;|&#39;|"/g, ""), o = (r.choices || []).find(([id]) => String(id) === raw && raw), e = !o && raw.includes(".") && entry(raw);
    return o ? "<b>" + esc(tidy(o[1])) + "</b>" : e && e.name ? "<b>" + esc(e.name) + "</b> (<code>" + esc(raw) + "</code>)" : "<code>" + c + "</code>";
  });
  // Every value it takes: a list's choices by name with what a command calls each, else the guide's words
  const takes = (r, e) => { const ch = r.choices || [], v = e.values || ""; if (!ch.length || (!v.startsWith("One of:") && ch.every(([id]) => v.includes(String(id))))) return said(r, v);
    return (Array.isArray(r.v) ? "Any of: " : "One of: ") + ch.map(([id, l]) => "<b>" + esc(tidy(l)) + "</b>" + (tidy(l).toLowerCase() === String(id).toLowerCase() ? "" : " (<code>" + esc(id === "" ? "empty" : id) + "</code>)")).join(", ") + "."; };
  function setTip(r) {
    const e = entry(r.key) || SHOWN[r.sec.section] || {}, kids = e.children || [];
    return "<h4>" + esc(r.name) + "</h4><p>" + said(r, e.tip || r.tip) + "</p>" + (e.what ? "<p>" + said(r, e.what) + "</p>" : "") + dl([
      ["Values", takes(r, e)], ["Format", r.choices ? "" : said(r, e.format)], ["Default", r.def !== undefined && !r.group && (!e.default || /^`[^`]*`$/.test(e.default)) ? esc(words(label(r, r.def))) : said(r, e.default)], ["When to change it", said(r, e.when)], ["What it costs or sends", said(r, e.cost)], ["Needs", said(r, e.needs)],
      ["Inside it", kids.map((k) => "<b>" + esc(nameOf(k)) + "</b>: " + text((entry(k) || {}).tip)).join("<br>")],
    ]) + '<p class="raw">Its name in commands and files: <code>' + esc(r.key) + "</code>" + (G.guide.page && e.anchor ? ' <a href="' + esc(G.guide.page + "#" + e.anchor) + '" target="_blank" rel="noopener">In the settings guide</a>' : "") + "</p>";
  }
  // Every setting as a row: a group of settings (an object the guide explains part by part) becomes a heading and a
  // row for each part, so nothing has to be typed as code; what can't be drawn any other way is edited as text.
  function rowsOf(sec) {
    const out = [], defs = sec.defaults || {}, post = sec.post;
    const add = (path, v, depth, under) => {
      const key = sec.section + "." + path, e = entry(key) || {}, kids = v && typeof v === "object" && !Array.isArray(v) ? Object.keys(v).filter((k) => entry(key + "." + k)) : [];
      const r = { key, path, sec, depth, under, v, def: at(defs, path), name: nameOf(key), tip: e.tip || (sec.tips || {})[path] || (sec.help || {})[path] || "", help: (sec.help || {})[path], unit: e.unit, input: e.input, many: e.many, group: kids.length > 0,
        choices: (sec.choices || {})[path] || e.options || FIXED[key], fixed: (sec.fixed || {})[path], post, remove: sec.remove && !(sec.fixed || {})[path] ? sec.remove : "" };
      r.changed = !r.group && !r.fixed && !post && r.def !== undefined && !same(r.v, r.def);
      r.g = e.g || (entry(sec.section + "." + path.split(".")[0]) || {}).g || G.bySec[sec.section] || "dashboard";
      r.hay = [sec.title, key, r.name, words(path), r.tip, e.what, e.values, e.when, e.needs, plainText(v), under ? under.name : ""].filter(Boolean).join("\n").toLowerCase();
      out.push(r); G.row[key] = r; TIPS["s:" + key] = () => setTip(r);
      for (const k of kids) add(path + "." + k, v[k], depth + 1, r);
    };
    for (const [k, v] of Object.entries(sec.values)) add(k, v, 0, null);
    return out;
  }
  const isTime = (r) => r.input === "time" || (typeof r.v === "string" && /^([01]\d|2[0-3]):[0-5]\d$/.test(r.v));
  function ctl(r) {
    const id = "k-" + r.key.replace(/\W/g, "-"), a = 'id="' + id + '" data-key="' + esc(r.key) + '" aria-label="' + esc(r.name) + '"', v = r.v, ch = r.choices;
    if (r.fixed) return '<span class="kp-fixed">' + esc(r.fixed) + "</span>";
    if (typeof v === "boolean") return sw('data-key="' + esc(r.key) + '"', v, r.name);
    if (Array.isArray(v) && ch) return '<div class="kp-chips" data-key="' + esc(r.key) + '" data-many role="group" aria-label="' + esc(r.name) + '">' + [...ch, ...v.filter((x) => !ch.some(([c]) => c === x)).map((x) => [x, String(x)])].map(([c, l]) => '<button type="button" class="kp-chip" data-val="' + esc(c) + '" aria-pressed="' + v.includes(c) + '">' + esc(l) + "</button>").join("") + "</div>";
    if (Array.isArray(v) && v.length === 2 && v.every((x) => typeof x === "string" && /^\d\d:\d\d$/.test(x))) return '<div class="kp-two" data-key="' + esc(r.key) + '" data-pair><input type="time" value="' + esc(v[0]) + '" aria-label="From"><span>to</span><input type="time" value="' + esc(v[1]) + '" aria-label="To"></div>';
    if (Array.isArray(v) && v.every((x) => typeof x === "string" || typeof x === "number")) return '<div class="kp-chips" data-key="' + esc(r.key) + '" data-list>' + v.map((x, i) => '<span class="kp-chip has"><span>' + esc(x) + '</span><button type="button" data-del="' + i + '" aria-label="Remove ' + esc(x) + '">' + ico("x") + "</button></span>").join("") + '<input class="kp-add" data-add placeholder="' + (v.length ? "Add another" : "Add one") + '" aria-label="Add to ' + esc(r.name) + '"></div>';
    if (ch) return '<select ' + a + ">" + (ch.some(([c]) => c === v) ? ch : [[v, plainText(v)], ...ch]).map(([c, l]) => '<option value="' + esc(c) + '"' + (c === v ? " selected" : "") + ">" + esc(tidy(l)) + "</option>").join("") + "</select>";
    if (v && typeof v === "object") return '<textarea ' + a + ' data-json spellcheck="false" rows="' + Math.min(8, JSON.stringify(v, null, 2).split("\n").length) + '">' + esc(JSON.stringify(v, null, 2)) + "</textarea>";
    if (isTime(r)) return '<input type="time" ' + a + ' value="' + esc(v || "") + '">';
    if (typeof v === "number" || (v === null && typeof r.def === "number")) return '<span class="kp-num"><input type="number" step="any" ' + a + ' value="' + esc(v ?? "") + '">' + (r.unit ? "<span>" + esc(r.unit) + "</span>" : "") + "</span>";
    if (r.input === "longtext") return '<textarea ' + a + ' rows="3">' + esc(v ?? "") + "</textarea>";
    return '<input type="' + (r.input === "date" ? "date" : "text") + '" ' + a + ' value="' + esc(v ?? "") + '" spellcheck="false" autocomplete="off">' + (r.remove ? '<button type="button" class="kp-b quiet" data-remove="' + esc(r.path) + '">Remove</button>' : "");
  }
  const wide = (r) => Array.isArray(r.v) || (r.v && typeof r.v === "object" && !r.group) || r.input === "longtext" || (typeof r.v === "string" && r.v.length > 32);
  const setRow = (r) => { const said = G.said[r.key];
    return '<div class="kp-set' + (r.group ? " grp" : "") + (r.depth ? " in" : "") + (r.changed ? " chg" : "") + (wide(r) && !r.choices || Array.isArray(r.v) ? " wide" : "") + '" data-row="' + esc(r.key) + '"><div class="kp-st"><div class="kp-who"><label class="kp-t" data-tip="s:' + esc(r.key) + '"' + (r.group || typeof r.v === "boolean" ? "" : ' for="k-' + r.key.replace(/\W/g, "-") + '"') + ">" + esc(r.name) + "</label>" + infoBtn("s:" + r.key, r.name) + "</div>" + (r.tip && G.lines ? "<p>" + text(r.tip) + "</p>" : "") + (r.help && r.help !== r.tip ? "<p>" + esc(r.help) + "</p>" : "")
      + (r.changed ? '<p class="kp-chg">Changed. The default is ' + esc(label(r, r.def)) + '. <button type="button" class="kp-link" data-reset="' + esc(r.key) + '">Reset</button></p>' : "") + (said ? '<p class="' + (said[0] ? "kp-ok" : "kp-bad") + '" role="status">' + esc(said[1]) + "</p>" : "") + "</div>" + (r.group ? "" : '<div class="kp-ctl">' + ctl(r) + "</div>") + "</div>"; };
  function setBody(rows) { // under their feature's name when a section holds more than one
    const bySec = new Map(); for (const r of rows) { if (!bySec.has(r.sec)) bySec.set(r.sec, []); bySec.get(r.sec).push(r); }
    return byName([...bySec], ([s]) => s.title).map(([s, l]) => (bySec.size > 1 ? "<h4>" + esc(s.title) + "</h4>" : "") + '<div class="kp-sets">' + inOrder(l).map(setRow).join("") + "</div>").join("");
  }
  function drawSettings(host, first) {
    const all = G.secs.flatMap(rowsOf), real = all.filter((r) => !r.group), gs = new Map(G.guide.groups.map((g) => [g.id, { ...g, rows: [] }]));
    for (const r of all) { if (!gs.has(r.g)) gs.set(r.g, { id: r.g, title: words(r.g), intro: "", rows: [] }); gs.get(r.g).rows.push(r); }
    const has = byName([...gs.values()].filter((g) => g.rows.length), (g) => g.title), chg = (g) => g.rows.filter((r) => r.changed).length;
    if (G.jump) { const r = all.find((x) => x.sec.section === G.jump); if (r) { G.sec = r.g; G.q = ""; } G.jump = ""; }
    if (G.sec !== "changed" && !has.some((g) => g.id === G.sec)) G.sec = (has.find((g) => g.id === "you") || has[0]).id;
    const placed = new Set(CLUSTER.flatMap(([, ids]) => ids)), item = (g) => ({ id: g.id, t: g.title, n: chg(g) || "", mark: true, nt: chg(g) + " changed from the default" });
    const nch = real.filter((r) => r.changed).length;
    const items = [{ id: "changed", t: "Changed by you", n: nch }, ...byName(CLUSTER, ([h]) => h).flatMap(([h, ids]) => { const l = byName(ids.map((i) => has.find((g) => g.id === i)).filter(Boolean), (g) => g.title); return l.length ? [{ h }, ...l.map(item)] : []; }), ...has.filter((g) => !placed.has(g.id)).map(item)];
    const ws = split(G.q), keep = (rows) => { const ok = new Set(rows.filter((r) => hit(r.hay, ws))); for (const r of rows) if (ok.has(r) && r.under) ok.add(r.under); return rows.filter((r) => ok.has(r)); };
    const got = ws.length ? has.map((g) => ({ ...g, rows: keep(g.rows) })).filter((g) => g.rows.length) : [], cur = has.find((g) => g.id === G.sec);
    // what the words name comes before what only mentions them
    const near = (r) => hit((r.name + " " + r.key + " " + words(r.path) + " " + (r.under ? r.under.name : "")).toLowerCase(), ws), best = [], rest = [];
    for (const g of got) { const a = g.rows.filter((r) => near(r) || (r.group && g.rows.some((x) => x.under === r && near(x)))), b = g.rows.filter((r) => !a.includes(r)); if (a.length) best.push({ ...g, rows: a }); if (b.length) rest.push({ ...g, rows: b }); }
    const found = [...best, ...(best.length && rest.length ? [{ also: true, rows: [] }] : []), ...rest];
    const list = ws.length ? (found.length ? found.map((g) => g.also ? '<p class="kp-also">These only mention it</p>' : '<section class="kp-g"><h3>' + esc(g.title) + "</h3>" + setBody(g.rows) + "</section>").join("") : '<p class="kp-none">No setting matches "' + esc(G.q) + '". A feature that\'s off keeps its settings out of here until you turn it on.</p>')
      : G.sec === "changed" ? '<section class="kp-g"><h3>Changed by you</h3>' + (nch ? '<p class="kp-intro">Everything that differs from how Kurooto comes.</p>' + has.map((g) => ({ g, l: g.rows.filter((r) => r.changed) })).filter((x) => x.l.length).map(({ g, l }) => "<h4>" + esc(g.title) + '</h4><div class="kp-sets">' + byName(l.map((r) => ({ ...r, depth: 0, name: r.under ? r.under.name + ": " + r.name.toLowerCase() : r.name })), (r) => r.name).map(setRow).join("") + "</div>").join("") : '<p class="kp-none">Nothing yet. Every setting is as it came.</p>') + "</section>"
        : '<section class="kp-g"><h3>' + esc(cur.title) + "</h3>" + (cur.intro ? '<p class="kp-intro">' + text(cur.intro) + "</p>" : "") + setBody(cur.rows) + (cur.id === "notes" ? '<p class="kp-foot"><a href="/setup#notes">Fit Kurooto to your notes</a>: it proposes where each kind of note goes and moves its own there, with Undo.</p>' : "") + "</section>";
    paint(host, "settings", first, rail(items, ws.length ? "" : G.sec), search("settings", "settings by name or by what they do", G.q), ws.length ? found.reduce((n, g) => n + g.rows.filter((r) => !r.group).length, 0) + " of " + real.length : real.length + " settings", list, "");
  }
  async function loadSettings() {
    const [{ sections }, guide] = await Promise.all([api("settings"), settingsGuide()]);
    const look = sections.find((s) => s.section === "look"); G.lines = !look || look.values.settings_guide !== false; // off: names only, the tooltips stay
    setOrder(sections); G.secs = sections; G.guide = { groups: [], parents: {}, ...guide }; G.row = {}; G.bySec = {};
    for (const [k, e] of Object.entries(G.guide.settings)) G.bySec[k.split(".")[0]] ??= e.g;
    Object.assign(G.bySec, { autostart: "computer", quick_ask: "computer", claude_accounts: "ai" });
  }
  async function save(host, key, value, reset) {
    const r = G.row[key], out = reset ? await api("settings", { key, reset: true }) : r.post ? await api(r.post, { [r.path]: value }) : await api("settings", { key, value });
    const ok = !!(out.ok || (!out.error && r.post)), mine = {};
    G.said[key] = mine[0] = [ok, out.message || out.error || (ok ? (reset ? "Back to the default." : "Saved.") : "That didn't save.")];
    if (ok && !r.post) settingChanged(key, reset ? r.def : value);
    await loadSettings(); if (!live(host, "settings")) return;
    const f = document.activeElement && document.activeElement.id; drawSettings(host); const el = f && document.getElementById(f); if (el) el.focus({ preventScroll: true });
    if (ok) setTimeout(() => { if (G.said[key] === mine[0]) { delete G.said[key]; const p = host.querySelector('[data-row="' + CSS.escape(key) + '"] [role=status]'); if (p) p.remove(); } }, 4000);
  }
  async function settings(host) {
    host.onclick = host.onchange = host.onsubmit = host.onkeydown = null;
    if (FIND.settings) { G.q = FIND.settings; FIND.settings = ""; }
    await loadSettings(); if (current() !== "settings") return;
    drawSettings(host, true);
    host.onclick = async (e) => {
      if (tapTip(e)) return;
      const t = e.target.closest("button"); if (!t) return; const d = t.dataset;
      if (d.sec) { G.sec = d.sec; G.q = ""; host.querySelector(".find-in").value = ""; drawSettings(host); host.querySelector(".kp-list").scrollTop = 0; return; }
      if (d.reset) { await save(host, d.reset, null, true); return; }
      if (d.remove) { const row = G.row[t.closest("[data-row]").dataset.row]; if (!confirm("Remove " + d.remove + "? Kurooto's sign-in folder for it is deleted. To use it again, add it and sign in again.")) return; const r = await api(row.remove, { id: d.remove, yes: true }); G.said[row.key] = [r.ok, r.message || r.error || ""]; await loadSettings(); drawSettings(host); return; }
      if (t.matches(".kp-sw")) { const v = t.getAttribute("aria-checked") !== "true"; t.setAttribute("aria-checked", String(v)); await save(host, d.key, v); return; }
      const box = t.closest("[data-key]"); if (!box) return; const r = G.row[box.dataset.key];
      if (t.matches(".kp-chip")) { const val = (r.choices.find(([c]) => String(c) === d.val) || [d.val])[0]; await save(host, r.key, r.v.includes(val) ? r.v.filter((x) => x !== val) : [...r.v, val]); }
      else if (d.del !== undefined) await save(host, r.key, r.v.filter((_, i) => i !== Number(d.del)));
    };
    host.onkeydown = (e) => { if (e.key === "Enter" && e.target.matches("[data-add]")) { e.preventDefault(); e.target.blur(); } };
    host.onchange = async (e) => {
      const t = e.target, box = t.closest("[data-key]"); if (!box || t.type === "search") return; const r = G.row[box.dataset.key];
      if (t.dataset.add !== undefined) { const v = t.value.trim(); if (v) await save(host, r.key, [...r.v, r.v.length && r.v.every((x) => typeof x === "number") ? Number(v) : v]); return; }
      if (box.dataset.pair !== undefined) { await save(host, r.key, [...box.querySelectorAll("input")].map((i) => i.value)); return; }
      let v = t.value;
      if (t.dataset.json !== undefined) { try { v = JSON.parse(v); } catch { G.said[r.key] = [false, "That isn't valid JSON, so it wasn't saved."]; t.closest(".kp-set").querySelector(".kp-st").insertAdjacentHTML("beforeend", '<p class="kp-bad" role="status">That isn\'t valid JSON, so it wasn\'t saved.</p>'); delete G.said[r.key]; return; } }
      else if (t.type === "number") v = t.value === "" ? null : Number(t.value);
      else if (r.choices) { const c = r.choices.find(([x]) => String(x) === v); if (c) v = c[0]; }
      await save(host, r.key, v);
    };
  }
  return { features, plugins, settings, built, tips: TIPS, PURPOSE, GOES, CLUSTER, leave: () => hideTip() };
})();
