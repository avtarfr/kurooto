// A project's threads (0.13.0, feature "threads"; kurooto/crew), drawn the same beside a chat (chat.js) and on the
// Projects page (projects.js): Waiting on you, Working, Ready to look at, Idle, Done, with what each came to; a box to
// start one; its schedule, files, today's limits and the project's own switches. Every action goes through one door,
// POST projects/threads {act, project, ...} (crew/acts.py), whose answer carries the overview again. Loaded by home.js.
"use strict";
(function () {
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  const CSS = `.tv{--tsoft:color-mix(in srgb,var(--fg) 62%,var(--bg));--thov:color-mix(in srgb,var(--fg) 7%,transparent);--tt2:color-mix(in srgb,var(--fg) 7%,var(--bg));display:flex;flex-direction:column;gap:16px;font-size:14px;line-height:1.45;color:var(--fg)}
  .tv p,.tv h4{margin:0}.tv h4{font-size:12.5px;font-weight:600;color:var(--tsoft);text-transform:none;letter-spacing:0;font-family:inherit}
  .tv .d{color:var(--tsoft);font-size:12.5px}
  .tv .tg{display:flex;flex-direction:column;gap:2px}
  .tv .tr{display:flex;gap:10px;align-items:flex-start;padding:8px 8px;margin:0 -8px;border-radius:12px;transition:background-color .15s}
  .tv .tr.on{background:var(--tt2)}
  .tv .tr .b{flex:1;min-width:0;display:block;padding:0;border:0;background:none;color:inherit;font:inherit;text-align:left;cursor:pointer}
  .tv .tr .b b{display:block;font-weight:550;overflow-wrap:anywhere}
  .tv .tr .b .d{display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden;overflow-wrap:anywhere}
  .tdot{flex:none;width:9px;height:9px;margin-top:6px;border-radius:50%;box-shadow:inset 0 0 0 1.5px color-mix(in srgb,var(--fg) 45%,transparent)}
  .tdot.waiting{background:var(--warn,#d9a441);box-shadow:none}.tdot.ready{background:var(--accent-text);box-shadow:none}
  .tdot.working{background:var(--accent-text);box-shadow:none;animation:tvb 1.4s ease-in-out infinite}
  .tdot.done{background:color-mix(in srgb,var(--fg) 28%,transparent);box-shadow:none}
  @keyframes tvb{50%{opacity:.35}}
  .tv button.p{flex:none;padding:5px 11px;border:0;border-radius:999px;background:var(--tt2);color:var(--fg);font:inherit;font-size:12.5px;cursor:pointer;transition:background-color .15s,transform .12s}
  .tv button.p:active{transform:scale(.97)}
  .tv button.p.go{background:var(--accent);color:var(--accent-contrast);font-weight:600}
  .tv button.p:disabled{opacity:.5;cursor:default}
  .tv form{display:flex;flex-direction:column;gap:8px;margin:0}
  .tv textarea,.tv input[type=text]{box-sizing:border-box;width:100%;margin:0;padding:10px 12px;border:0;outline:0;border-radius:12px;background:var(--tt2);color:var(--fg);font:inherit;resize:vertical}
  .tv textarea:focus,.tv input[type=text]:focus{box-shadow:0 0 0 2px color-mix(in srgb,var(--accent-text) 40%,transparent)}
  .tv .f{display:flex;align-items:center;gap:10px;justify-content:space-between}
  .tv label.c{display:flex;gap:8px;align-items:center;cursor:pointer;font-size:12.5px;color:var(--tsoft)}
  .tv details>summary{cursor:pointer;font-size:13px;font-weight:550;padding:4px 0}.tv details[open]>summary{margin-bottom:6px}
  .tv label.k{display:flex;gap:12px;align-items:center;justify-content:space-between;padding:7px 0;cursor:pointer}
  .tv label.k input{appearance:none;-webkit-appearance:none;flex:none;width:36px;height:21px;margin:0;border-radius:999px;background:color-mix(in srgb,var(--fg) 16%,var(--bg));position:relative;cursor:pointer;transition:background-color .18s}
  .tv label.k input::after{content:"";position:absolute;top:3px;left:3px;width:15px;height:15px;border-radius:50%;background:var(--fg);transition:transform .18s cubic-bezier(.23,1,.32,1)}
  .tv label.k input:checked{background:var(--accent)}.tv label.k input:checked::after{transform:translateX(15px);background:var(--accent-contrast)}
  .tv label.k input:disabled{opacity:.4;cursor:default}
  .tv .say{font-size:13px;color:var(--tsoft);white-space:pre-line;min-height:0}.tv .say:empty{display:none}.tv .say.bad{color:var(--bad)}
  .tv .pv{white-space:pre-line}
  .tv.wide .cols{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:18px 28px;align-items:start}
  @media (hover:hover){.tv .tr:hover{background:var(--thov)}.tv button.p:hover{background:color-mix(in srgb,var(--fg) 13%,var(--bg))}.tv button.p.go:hover{background:color-mix(in srgb,var(--accent) 88%,var(--fg))}}
  @media (prefers-reduced-motion:reduce){.tdot.working{animation:none}.tv *{transition:none!important}}`;
  const NEEDS_AGENT = ["briefing", "pick_up", "remind"]; // shown once the project's agent is on
  const STATE = { waiting: "waiting on you", working: "working", ready: "ready to look at", idle: "idle", done: "done" };
  function style() { if (!document.getElementById("threads-css")) { const el = document.createElement("style"); el.id = "threads-css"; el.textContent = CSS; document.head.appendChild(el); } }
  const dot = (state) => (state ? `<span class="tdot ${esc(state)}" title="${STATE[state] || ""}"></span>` : "");

  function row(t, sid) {
    const act = t.state === "working" ? ["stop", "Stop"] : t.state === "done" ? ["open", "Open again"] : ["done", "Done"];
    return `<div class="tr${t.id === sid ? " on" : ""}">${dot(t.state)}<button type="button" class="b" data-tv-go="${esc(t.id)}"><b>${esc(t.title)}</b>${t.project ? `<span class="d">${esc(t.project)}</span>` : ""}${t.line ? `<span class="d">${esc(t.line)}</span>` : ""}</button><button type="button" class="p" data-tv="${act[0]}" data-tv-id="${esc(t.id)}" data-tv-in="${esc(t.slug)}" aria-label="${act[1]}: ${esc(t.title)}">${act[1]}</button></div>`;
  }
  // p: the overview (crew/view.py page); o: {sid, wide, note, bad}
  function panel(p, o = {}) {
    style();
    const note = `<div class="say${o.bad ? " bad" : ""}" aria-live="polite">${esc(o.note || "")}</div>`;
    if (!p.on) return `<div class="tv" data-tv-root="1"><p class="d">Threads aren't on here.</p>${note}</div>`;
    const all = p.slug === "", some = p.groups.filter((g) => g.threads.length && g.id !== "done"), done = p.groups.find((g) => g.id === "done").threads;
    const groups = some.map((g) => `<div class="tg" role="group" aria-label="${esc(g.title)}"><h4>${esc(g.title)}</h4>${g.threads.map((t) => row(t, o.sid)).join("")}</div>`).join("");
    const L = p.limits, sched = p.settings.find((s) => s.key === "scheduled");
    const start = `<form data-tv-form="start"><textarea name="text" rows="2" maxlength="4000" placeholder="${all ? "Start a thread" : `Start a thread in ${esc(p.title)}`}" aria-label="What the thread should do"></textarea><div class="f">${all ? "<span></span>" : '<label class="c" title="It works on a copy and shows you the changes; nothing changes until you say yes"><input type="checkbox" name="files"> may change its files</label>'}<button class="p go" type="submit">Start</button></div></form>`;
    const every = p.every.map((r) => `<div class="tr"><span class="b"><b>${esc(r.label)}</b><span class="d">${esc(r.what)}</span></span><button type="button" class="p" data-tv="unschedule" data-tv-id="${esc(r.id)}">Take off</button></div>`).join("");
    const plan = sched && sched.on ? `<details data-tv-keep="every"${p.every.length ? " open" : ""}><summary>On a schedule${p.every.length ? ` (${p.every.length})` : ""}</summary>${every}<form data-tv-form="every"><input type="text" name="text" maxlength="600" placeholder="weekdays at 9: look for new papers" aria-label="When, then what it does"><div class="f"><span></span><button class="p" type="submit">Add</button></div></form></details>` : "";
    const files = p.files.length ? `<div class="tg"><h4>Latest files</h4>${p.files.map((f) => `<p>${esc(f.name)} <span class="d">${esc(String(f.at || "").slice(0, 10))}</span></p>`).join("")}</div>` : "";
    const fin = done.length ? `<details data-tv-keep="done"><summary>Done (${done.length})</summary><div class="tg">${done.slice(0, 40).map((t) => row(t, o.sid)).join("")}</div></details>` : "";
    const sw = `<details data-tv-keep="sw"${o.wide ? " open" : ""}><summary>Switches</summary>${p.settings.filter((s) => !NEEDS_AGENT.includes(s.key) || (p.settings.find((x) => x.key === "agent") || {}).on).map((s) => `<label class="k"${s.can ? "" : ' title="Off for every project in Settings"'}><span>${esc(s.title)}${s.can ? "" : ' <span class="d">off in Settings</span>'}</span><input type="checkbox" role="switch" data-tv-set="${esc(s.key)}"${s.on ? " checked" : ""}${s.can ? "" : " disabled"}></label>`).join("")}</details>`;
    const lim = `<p class="d">Today: ${L.threads} of ${L.a_day} threads started, ${L.ai} of ${L.ai_a_day} AI requests. Up to ${L.at_once} work at once.</p>`;
    const none = some.length || done.length ? "" : '<p class="d">No threads yet. Write what one should do, or ask for it in the chat.</p>';
    if (o.wide) return `<div class="tv wide" data-tv-root="1">${note}<div class="cols"><div class="tv">${none}${groups}${fin}</div><div class="tv">${start}${plan}${sw}${lim}</div></div></div>`;
    return `<div class="tv" data-tv-root="1">${note}${none}${groups}${start}${plan}${files}${fin}${sw}${lim}</div>`;
  }

  // ---------------------------------------------------------------------------------------------- acting
  // c: {api, slug, got(answer), open(sid)}
  async function send(c, body) {
    let r; try { r = await c.api("projects/threads", { project: c.slug, ...(c.slug === "" ? { all: true } : {}), ...body }); } catch { r = { ok: false, note: "Kurooto didn't answer. Is it running?" }; }
    c.got(r); return r;
  }
  async function click(t, c) { // true: it was ours
    const d = t.dataset;
    if (d.tvGo) { c.open(d.tvGo); return true; }
    if (!d.tv) return false;
    t.disabled = true;
    await send(c, d.tv === "unschedule" ? { act: d.tv, id: d.tvId } : { act: d.tv, thread: d.tvId, project: d.tvIn });
    return true;
  }
  async function submit(f, c) {
    if (!f.dataset.tvForm) return false;
    const box = f.elements.text, text = box.value.trim(); if (!text) return true;
    const go = f.querySelector("button[type=submit]"); go.disabled = true;
    const r = await send(c, { act: f.dataset.tvForm, text, ...(f.elements.files && f.elements.files.checked ? { files: true } : {}) });
    const now = document.querySelector(`[data-tv-form="${f.dataset.tvForm}"]`); // drawn again meanwhile, with the words kept
    if (now) { if (r.ok !== false) { now.elements.text.value = ""; if (now.elements.files) now.elements.files.checked = false; } now.querySelector("button[type=submit]").disabled = false; }
    return true;
  }
  async function change(t, c) { if (!t.dataset || !t.dataset.tvSet) return false; await send(c, { act: "set", key: t.dataset.tvSet, on: t.checked }); return true; }
  // a redraw keeps what you were writing and what you had opened
  function keep(root) {
    const el = root && root.querySelector("[data-tv-root]"); if (!el) return null;
    const a = document.activeElement;
    return { words: [...el.querySelectorAll("[data-tv-form]")].map((f) => ({ k: f.dataset.tvForm, v: f.elements.text.value, c: !!(f.elements.files && f.elements.files.checked), at: f.elements.text === a ? [a.selectionStart, a.selectionEnd] : null })), open: Object.fromEntries([...el.querySelectorAll("[data-tv-keep]")].map((x) => [x.dataset.tvKeep, x.open])) };
  }
  function restore(root, k) {
    const el = root && k && root.querySelector("[data-tv-root]"); if (!el) return;
    for (const w of k.words) { const f = el.querySelector(`[data-tv-form="${w.k}"]`); if (!f) continue; f.elements.text.value = w.v; if (f.elements.files) f.elements.files.checked = w.c; if (w.at) { f.elements.text.focus({ preventScroll: true }); f.elements.text.setSelectionRange(w.at[0], w.at[1]); } }
    for (const x of el.querySelectorAll("[data-tv-keep]")) if (x.dataset.tvKeep in k.open) x.open = k.open[x.dataset.tvKeep];
  }
  window.THREADS = { panel, click, submit, change, send, keep, restore, dot, style, STATE };
})();
