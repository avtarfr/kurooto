// The Alive page (0.11.0, Alt+V, modules/alive.py): where Kurooto thinks you are and why, how much it speaks up by
// itself, what it brought up lately and why it did so the way it did, what it's thinking about on its own, and what it
// does with its time: walks out there and in your notes, an obsession, the bench, its views and bets.
// Globals from home.js: api, esc. Everything it shows comes from GET /api/alive.
window.ALIVE = (() => {
  "use strict";
  const LEVELS = [
    ["quiet", "Quiet", "Speaks up only for what really can't wait. The rest is kept for when you talk."],
    ["normal", "Normal", "Speaks up for what matters, and calls when it can't wait."],
    ["max", "MAX", "Brings up everything worth knowing as it happens, and calls sooner."],
  ];
  const WAY = { say: "Said aloud", message: "Message", call: "Call", save: "Kept for later", quiet: "Nothing said" };
  const FROM = { surprise: "from a surprise", project: "from a project", curiosity: "curiosity", walk: "from a walk", notes: "from your notes" };
  const END = { settled: "Settled", stopped: "Stopped: two steps found nothing new", "open question": "Not settled: a fresh reader broke it twice" };
  let host = null, open = new Set();

  const when = (t) => {
    const d = new Date(t * 1000), day = d.toDateString() === new Date().toDateString();
    return day ? d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : d.toLocaleDateString([], { day: "numeric", month: "short" });
  };
  const links = (s) => esc(s).replace(/https?:\/\/[^\s<>"')\]]+/g, (u) => `<a href="${u}" target="_blank" rel="noreferrer">${u.replace(/^https?:\/\/(www\.)?/, "").slice(0, 60)}</a>`);
  const n = (k, one, many) => `${k} ${k === 1 ? one : many}`;

  function where(d) {
    if (!d.state) return '<p class="al-now">Where you are: not looked at</p><p class="al-q">Turn on “Know where you are” in Settings, Alive.</p>';
    const label = d.state.label === "not known" ? "I can't tell where you are" : `You're ${d.state.label}`;
    return `<p class="al-now">${esc(d.state.state === "just_woke" ? "You just woke up" : label)}</p><p class="al-q">Since ${when(d.state.since)}. ${esc(d.state.why.replace(/^./, (c) => c.toUpperCase()))}.</p>`;
  }
  // what that is worked out from: a sense that went quiet is said outright, the rest is behind a fold
  function senses(d) {
    const s = d.senses || []; if (!s.length) return "";
    const bad = s.filter((x) => x.quiet);
    const row = (x) => `<li>${esc(x.name.replace(/^./, (c) => c.toUpperCase()))}${x.now ? `: ${esc(x.now)}` : ""}${x.settled == null ? "" : `${x.now ? "," : ":"} settled it ${n(x.settled, "time", "times")} in two weeks`}</li>`;
    return `${bad.length ? `<p class="al-warn">${bad.map((x) => `${esc(x.name.replace(/^./, (c) => c.toUpperCase()))} ${esc(x.now)}`).join(". ")}. Where you are may be off.</p>` : ""}
      <details data-fold="senses"${open.has("senses") ? " open" : ""}><summary>What it goes by</summary><ul class="al-s">${s.map(row).join("")}</ul></details>`;
  }
  function level(d) {
    const now = LEVELS.find((l) => l[0] === d.level) || LEVELS[1];
    return `<h3 id="al-lv">How much it speaks up by itself</h3><div class="al-seg" role="radiogroup" aria-labelledby="al-lv">${LEVELS.map(([k, name]) => `<button type="button" role="radio" aria-checked="${k === now[0]}" tabindex="${k === now[0] ? 0 : -1}" data-level="${k}">${name}</button>`).join("")}</div><p class="al-q">${now[2]}</p>`;
  }
  // what MAX lifts: closed until you ask, one line a limit (core/limits.py)
  function limits(d) {
    const l = d.limits; if (!l || !l.rows.length || d.level !== "max") return "";
    const row = (r) => `<tr><td>${esc(r.what)}</td><td>${esc(r.normal)}</td><td>${esc(r.now)}${r.yours ? " (yours)" : ""}</td></tr>`;
    return `<details data-fold="limits"${open.has("limits") ? " open" : ""}><summary>${l.on ? `${l.rows.length} limits lifted` : "Limits are kept"}</summary>
      <p class="al-q">${l.on ? "They only kept it quiet or small. On Normal they all come back at once; a value you set yourself stays yours." : "They hold at MAX too, because you kept them."} <button type="button" class="al-x" data-limits="${l.switch ? 0 : 1}">${l.switch ? "Keep them at MAX too" : "Lift them at MAX"}</button></p>
      <div class="al-lim" tabindex="0" role="region" aria-label="The limits"><table><thead><tr><th scope="col">Limit</th><th scope="col">Normal</th><th scope="col">Now</th></tr></thead><tbody>${l.rows.map(row).join("")}</tbody></table></div></details>`;
  }
  function raised(d) {
    const kept = d.kept.length ? `<h3>Kept for when you next talk</h3><ul class="al-l">${d.kept.map((k) => `<li><p>${links(k.text)}</p></li>`).join("")}</ul>` : "";
    const due = d.promised.length ? `<h3>What it said it would do</h3><ul class="al-l">${d.promised.map((p) => `<li><p>${esc(p)}</p></li>`).join("")}</ul>` : "";
    const rows = d.log.length ? `<ul class="al-l">${d.log.map((r) => `<li><p>${links(r.text)}</p><p class="al-q"><b>${WAY[r.way] || esc(r.way)}</b>, ${when(r.at)}. ${esc(r.why.replace(/^[^:]*: /, "").replace(/^./, (c) => c.toUpperCase()))}.</p></li>`).join("")}</ul>`
      : '<p class="al-q">Nothing yet. When a deadline moves, work stops fitting or it\'s time to leave, it shows here with the reason it was a message, a call or nothing.</p>';
    return `${kept}${due}<h3>What it brought up</h3>${rows}`;
  }
  function thought(t, done) {
    const steps = t.steps || [], meta = done ? `${END[t.state] || esc(t.state)}, ${when(t.ended)}` : steps.length ? n(steps.length, "step", "steps") + (t.conclusion ? ", a fresh reader is checking it" : "") : "Not started yet";
    return `<li data-id="${esc(t.id)}"><p class="al-t">${esc(t.q)}</p>${t.conclusion ? `<p>${links(t.conclusion)}</p>` : ""}${!t.conclusion && t.take ? `<p>${links(t.take)}</p>` : ""}${t.flaw ? `<p>What broke it: ${links(t.flaw)}</p>` : ""}
      <p class="al-q">${meta}${FROM[t.from] ? `, ${FROM[t.from]}` : ""}<button type="button" class="al-x" data-forget="${esc(t.id)}" aria-label="Delete the thought: ${esc(t.q)}">Delete</button></p>
      ${steps.length ? `<details${open.has(t.id) ? " open" : ""}><summary>How it got here</summary><ol>${steps.map((s) => `<li>${links(s.found)}</li>`).join("")}</ol></details>` : ""}</li>`;
  }
  function thoughts(d) {
    const t = d.thoughts;
    if (!d.think && !t.open.length && !t.done.length)
      return '<h3>What it thinks about</h3><p class="al-q">Off. Turned on, it follows questions of its own, mostly about the world, with your AIs and the web, day and night. What it finds comes up when you talk; it interrupts you only when something changes today. It uses your AIs\' limits; your own requests always go first.</p><button type="button" class="al-go" data-think="1">Let it think</button>';
    return `<h3>What it's thinking about</h3>${t.open.length ? `<ul class="al-l">${t.open.map((x) => thought(x, false)).join("")}</ul>` : '<p class="al-q">No open question right now.</p>'}
      ${t.idle ? `<p class="al-q">Not thinking this moment: ${esc(t.idle)}.</p>` : ""}
      ${t.done.length ? `<h3>What came of it</h3><ul class="al-l">${t.done.slice(0, 30).map((x) => thought(x, true)).join("")}</ul>` : ""}`;
  }

  // what it would like for itself, and what came of it (alive/wants.py); a no stays a no
  const YOU = (s) => s.replace("they said", "you said").replace("their answer", "your answer");
  function wants(d) {
    const w = d.wants || []; if (!w.length) return "";
    const li = (x) => `<li data-id="${esc(x.id)}"><p class="al-t">${esc(x.title || x.what)}</p>${x.title ? `<p>${esc(x.what)}</p>` : ""}${x.why ? `<p>${esc(x.why)}</p>` : ""}${x.answer ? `<p>You said: ${esc(x.answer)}</p>` : ""}
      <p class="al-q">${esc(YOU(x.said).replace(/^./, (c) => c.toUpperCase()))}, ${when(x.at)}<button type="button" class="al-x" data-forget="${esc(x.id)}" aria-label="${["waiting", "building", "asked"].includes(x.state) ? "Say no to" : "Delete"}: ${esc(x.what)}">${["waiting", "building", "asked"].includes(x.state) ? "No" : "Delete"}</button></p></li>`;
    return `<h3>What it would like for itself</h3><ul class="al-l">${w.slice(0, 12).map(li).join("")}</ul>`;
  }

  // what it does with its own time (0.16.0): where it's been, what has it, what it built, what it thinks and bets on.
  // Each shows its newest few; the rest is behind a fold. A part with nothing to show isn't there at all.
  const cap = (s) => String(s || "").replace(/^./, (c) => c.toUpperCase());
  const page = (x) => `<a href="${esc(x.url)}" target="_blank" rel="noreferrer">${esc(x.title || x.url)}</a>`;
  const gone = (id, what) => `<button type="button" class="al-x" data-forget="${esc(id)}" aria-label="Delete: ${esc(what)}">Delete</button>`;
  const fold = (id, name, inner) => `<details data-fold="${esc(id)}"${open.has(id) ? " open" : ""}><summary>${name}</summary>${inner}</details>`;
  function part(title, id, rows, few = 2) {
    if (!rows.length) return "";
    const more = rows.slice(few);
    return `<h3>${title}</h3><ul class="al-l">${rows.slice(0, few).join("")}</ul>${more.length ? fold(id, `${more.length} more`, `<ul class="al-l">${more.join("")}</ul>`) : ""}`;
  }
  const quotes = (rows) => `<ol>${rows.map((x) => `<li>${page(x)}${x.line ? `<q>${esc(x.line)}</q>` : ""}${x.note ? `<span>${esc(x.note)}</span>` : ""}${x.wrong ? `<span>Wrong before: ${esc(x.wrong)}</span>` : ""}</li>`).join("")}</ol>`;
  function walks(d) {
    return part("Where it's been", "walks", (d.walks || []).map((w) => {
      const last = w.trail[w.trail.length - 1];
      return `<li><p class="al-t">${esc(cap(w.subject || last.title))}</p>${w.take || w.found ? `<p>${links(w.take || w.found)}</p>` : ""}
        <p class="al-q">${when(w.at)}, ${n(w.trail.length, "page", "pages")}${w.sent ? ", you sent it" : ""}${gone(w.id, w.subject)}</p>${fold("w" + w.id, "The way there", quotes(w.trail))}</li>`;
    }), 3);
  }
  // through your notes (0.16.2): each opens in your editor; a link it drew can be taken out here
  const noteBtn = (x) => `<button type="button" class="al-n" data-note="${esc(x.slug)}">${esc(x.title)}</button>`;
  function roams(d) {
    return part("In your notes", "roams", (d.roams || []).map((w) => {
      const k = w.link, c = w.clash;
      return `<li><p class="al-t">${esc(cap(w.subject))}</p>${w.take ? `<p>${links(w.take)}</p>` : ""}
        ${k ? `<p>${k.undone ? "Linked, and you took it out" : "Linked"}: ${esc(k.from)} to ${esc(k.to)}. ${esc(k.reason)}${k.undone || !k.rid ? "" : `<button type="button" class="al-x" data-untidy="${esc(k.rid)}" aria-label="Undo the link from ${esc(k.from)} to ${esc(k.to)}">Undo</button>`}</p>` : ""}
        ${c ? `<p>These don't agree: ${esc(c.a)} and ${esc(c.b)}. ${esc(c.why)}</p>` : ""}
        <p class="al-q">${when(w.at)}, ${n(w.trail.length, "note", "notes")}${w.sent ? ", you sent it" : ""}${gone(w.id, w.subject)}</p>${fold("r" + w.id, "The way through", `<ol>${w.trail.map((x) => `<li>${noteBtn(x)}<q>${esc(x.line)}</q>${x.note ? `<span>${esc(x.note)}</span>` : ""}</li>`).join("")}</ol>`)}</li>`;
    }), 3);
  }
  function obsession(d) {
    const o = d.obsession || {}, row = (x, on) => `<li><p class="al-t">${esc(cap(x.topic))}</p>${x.verdict ? `<p>${links(x.verdict)}</p>` : ""}${x.loose ? `<p>Never found out: ${esc(x.loose)}</p>` : ""}
      <p class="al-q">${on ? "Since" : "Until"} ${when(on ? x.since : x.ended)}, ${n(x.digs.length, "source", "sources")}${gone(x.id, x.topic)}</p>${x.digs.length ? fold("o" + x.id, "What it dug up", quotes(x.digs)) : ""}</li>`;
    const now = o.now && o.now.id ? `<h3>What it can't leave alone</h3><ul class="al-l">${row(o.now, true)}</ul>` : "";
    return now + part("What had it before", "obsessions", (o.past || []).map((x) => row(x, false)), 1);
  }
  function bench(d) {
    const b = d.bench || {}, row = (x, on) => `<li><p class="al-t">${esc(cap(x.name))}</p><p>${esc(x.verdict || x.why || "")}</p>${x.pic ? `<img src="${esc(x.pic)}" alt="What ${esc(x.name)} drew" loading="lazy">` : ""}
      <p class="al-q">${on ? "On the bench now" : `${x.state === "done" ? "Finished" : "Binned"}, ${when(x.ended)}`}, ${n(x.versions.length, "version", "versions")}${gone(x.id, x.name)}</p>${x.bet ? `<p class="al-q">It expected: ${esc(x.bet)}</p>` : ""}
      ${x.code ? fold("b" + x.id, "The program", `<pre tabindex="0">${esc(x.code)}</pre>`) : ""}</li>`;
    return part("What it builds for fun", "bench", [...(b.now && b.now.id ? [row(b.now, true)] : []), ...(b.past || []).map((x) => row(x, false))], 1);
  }
  const SIDE = { open: "You disagreed; it's checking", changed: "It changed its mind", held: "It stands by it", shelved: "You left it there" };
  function views(d) {
    return part("What it thinks", "views", (d.views || []).map((v) => `<li><p class="al-t">${esc(v.claim)}</p>${v.objection ? `<p>You said: ${esc(v.objection)}</p>` : ""}<p>It would change its mind for: ${esc(v.flips)}</p>
      <p class="al-q">${v.objection ? `${SIDE[v.state] || SIDE.held}, ` : ""}${when(v.at)}${gone(v.id, v.claim)}</p></li>`));
  }
  const BET = { offered: "Waiting for your side", on: "Running", right: "It was right", wrong: "It was wrong", void: "Off" };
  function bets(d) {
    const b = d.bets || { bets: [] }, tally = b.right + b.wrong ? ` <span class="al-q">${b.right} right, ${b.wrong} wrong</span>` : "";
    return part(`Its bets${tally}`, "bets", b.bets.map((x) => `<li><p class="al-t">${esc(x.claim)}</p><p class="al-q">${BET[x.state] || ""}. It says ${x.p}%${x.yours ? `, you say it ${x.yours === "yes" ? "happens" : "doesn't"}` : ""}. By ${esc(x.by)}, <a href="${esc(x.settles)}" target="_blank" rel="noreferrer">settled here</a>${gone(x.id, x.claim)}</p></li>`));
  }
  function looked(d) {
    return part("Runs of yours it looked into", "looked", (d.looked || []).map((x) => `<li><p>${links(x.text)}</p><p class="al-q">${when(x.at)}${x.wrong ? ", wrong, you said" : ""}</p></li>`));
  }
  const DID = { told: "It told you", objected: "You argued about", argued: "You two argued it out", "took back": "It took back", sent: "You sent it to look at", bench: "Built together", bet: "You bet on", walked: "You wandered off to", watched: "You showed it" };
  function past(d) {
    return part("What you two had", "shared", (d.shared || []).map((m) => `<li><p>${esc(DID[m.kind] || "")}: ${esc(m.what)}</p>${m.theirs ? `<p>You said: ${esc(m.theirs)}</p>` : ""}<p class="al-q">${when(m.at)}${gone(m.id, m.what)}</p></li>`));
  }

  async function draw(body) {
    host = body;
    let d;
    try { d = await api("alive"); } catch { body.innerHTML = '<div class="al"><p class="al-q">The Alive page could not load. Open it again in a moment.</p></div>'; return; }
    if (!d.on) { body.innerHTML = '<div class="al"><p class="al-q">Alive is off. Turn it on on the Features page.</p></div>'; return; }
    body.innerHTML = `<div class="al"><div class="al-a">${where(d)}${senses(d)}${level(d)}${limits(d)}${raised(d)}${looked(d)}${past(d)}<p class="al-said" role="status"></p></div><div class="al-b">${obsession(d)}${walks(d)}${roams(d)}${bench(d)}${thoughts(d)}${views(d)}${bets(d)}${wants(d)}</div></div>`;
    body.querySelectorAll("details").forEach((x) => { x.ontoggle = () => { const id = x.dataset.fold || x.closest("[data-id]").dataset.id; if (x.open) open.add(id); else open.delete(id); }; });
    body.onkeydown = (e) => {
      const at = LEVELS.findIndex((l) => l[0] === (e.target.dataset || {}).level), by = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
      if (at < 0 || !by) return;
      e.preventDefault(); set(LEVELS[(at + by + 3) % 3][0]);
    };
    body.onclick = async (e) => {
      const b = e.target.closest("[data-level], [data-think], [data-forget], [data-limits], [data-note], [data-untidy]"); if (!b) return;
      if (b.dataset.level) { set(b.dataset.level); return; }
      if (b.dataset.note) { const r = await api("open-note", { id: b.dataset.note }).catch(() => null); if (!r || r.ok === false) say((r && r.message) || "That note didn't open."); return; }
      b.disabled = true;
      if (b.dataset.untidy) { const r = await api("tidied/undo", { id: b.dataset.untidy }).catch(() => null); await draw(body); say((r && r.message) || "That didn't work. Try again."); return; }
      const r = b.dataset.limits ? await api("settings", { key: "alive.no_limits", value: b.dataset.limits === "1" }).catch(() => null) : b.dataset.think ? await api("settings", { key: "alive.think", value: true }).catch(() => null) : await api("alive/forget", { id: b.dataset.forget }).catch(() => null);
      if (r && r.ok !== false) draw(body); else { b.disabled = false; say("That didn't work. Try again."); }
    };
  }
  const say = (t) => { const p = host && host.querySelector(".al-said"); if (p) p.textContent = t; };
  async function set(k) {
    const r = await api("settings", { key: "alive.level", value: k }).catch(() => null);
    if (!r || r.ok === false) { say("That didn't save. Try again."); return; }
    await draw(host);
    const b = host.querySelector(`[data-level="${k}"]`); if (b) b.focus({ preventScroll: true });
  }
  return { draw };
})();
