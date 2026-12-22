// The Arena page (0.12.1, Alt+X, modules/arena.py): Ring mode's panel as it works, a column for each seat and a row for
// each round, and Competition's rounds, their two answers side by side without the names until you've picked.
// Globals from home.js: api, esc. Everything it shows comes from GET /api/arena; chat.js draws the Markdown.
window.ARENA = (() => {
  "use strict";
  const KIND = { ideas: "Ideas", answers: "Answers to each other", picks: "Picks" };
  let host = null, D = null, open = "", wide = new Set(), timer = 0;

  const when = (t) => {
    const d = new Date(t * 1000), day = d.toDateString() === new Date().toDateString();
    return day ? d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : d.toLocaleDateString([], { day: "numeric", month: "short" });
  };
  const md = (t) => `<div class="ar-md">${window.CHATPAGE && window.CHATPAGE.md ? window.CHATPAGE.md(String(t)) : esc(t)}</div>`;
  // a long text is cut to a few lines until you ask for the rest
  const text = (id, t) => {
    const long = t.length > 420, all = wide.has(id);
    return `<div class="ar-text${long && !all ? " cut" : ""}">${md(t)}</div>${long ? `<button type="button" class="ar-more" data-wide="${esc(id)}" aria-expanded="${all}">${all ? "Less" : "All of it"}</button>` : ""}`;
  };

  function state(r) {
    const last = r.plan.length;
    if (r.state === "card") return `Not started. ${r.seats.length} seats, ${last} rounds`;
    if (r.state === "summing") return "The chair is writing the result";
    if (r.state === "done") return `Done, ${last} rounds`;
    if (r.state === "stopped") return "Stopped";
    if (r.state === "failed") return "Stopped: fewer than two of its AIs could answer";
    const here = new Set(r.posts.filter((p) => p.round === r.round).map((p) => p.name));
    const wait = r.seats.map((s) => s.name).filter((n) => !here.has(n) && !r.out.includes(n));
    return `Round ${r.round + 1} of ${last}. Waiting for ${(wait.length > 2 ? `${wait.slice(0, -1).join(", ")} and ${wait[wait.length - 1]}` : wait.join(" and ")) || "the next round"}`;
  }
  function panel(r) {
    const live = r.state === "running" || r.state === "summing";
    const rows = r.plan.map((k, n) => [k, n]).filter(([, n]) => n <= r.round && (live || r.posts.some((p) => p.round === n)));
    const cell = (s, n) => {
      const p = r.posts.find((x) => x.round === n && x.name === s.name);
      if (p) return text(`${r.id}.${n}.${s.name}`, p.text) + (p.by ? `<p class="ar-q">Answered by ${esc(p.by)}</p>` : "");
      return `<p class="ar-q">${r.out.includes(s.name) ? "Dropped out: this AI couldn't answer." : live && n === r.round ? "Writing" : ""}</p>`;
    };
    const acts = r.state === "card" ? [["go", "Go"], ["no", "No"]] : live ? [["stop", "Stop"]] : r.state === "done" ? [["note", "Keep as a note"], ["more", "Another round"]] : [];
    return `<article class="ar-panel"><h3>${esc(r.q)}</h3><p class="ar-q" role="status">${esc(state(r))}</p>
      ${r.result ? `<div class="ar-result">${md(r.result)}</div>` : ""}
      ${acts.length ? `<p class="ar-acts">${acts.map(([k, n]) => `<button type="button" data-what="ring" data-id="${esc(r.id)}" data-act="${k}">${n}</button>`).join("")}</p>` : ""}
      ${rows.length ? `<div class="ar-wide" tabindex="0" role="region" aria-label="What each wrote"><table style="--n:${r.seats.length}"><thead><tr><th scope="col">Round</th>${r.seats.map((s) => `<th scope="col" title="${esc(s.angle)}">${esc(s.name)}<span>${esc(s.ai)}</span></th>`).join("")}</tr></thead>
      <tbody>${rows.reverse().map(([k, n]) => `<tr><th scope="row">${n + 1}<span>${KIND[k]}</span></th>${r.seats.map((s) => `<td data-seat="${esc(s.name)}">${cell(s, n)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>` : ""}</article>`;
  }
  function ring(d) {
    if (!d) return "";
    const now = d.rows.find((r) => r.id === open) || d.rows[0], rest = d.rows.filter((r) => r !== now);
    return `${now ? panel(now) : '<p class="ar-q">No panel yet. Ask one something you go back and forth on.</p>'}
      ${rest.length ? `<h3>Earlier panels</h3><ul class="ar-old">${rest.map((r) => `<li><button type="button" data-open="${esc(r.id)}">${esc(r.q.slice(0, 140))}</button><span class="ar-q">${when(r.at)}</span></li>`).join("")}</ul>` : ""}`;
  }

  function score(t) {
    const [x, y] = t.names, row = (who, s) => `<tr><th scope="row">${who}</th><td>${s[x]}</td><td>${s[y]}</td></tr>`;
    return `<table class="ar-score"><thead><tr><th scope="col">${t.rounds} round${t.rounds === 1 ? "" : "s"}</th><th scope="col">${esc(x)}</th><th scope="col">${esc(y)}</th></tr></thead><tbody>${row("You picked", t.you)}${row("The judge picked", t.judge)}</tbody></table>
      ${t.both ? `<p class="ar-q">You and the judge agreed ${t.agreed} of ${t.both} times.</p>` : ""}`;
  }
  function duel(r) {
    const two = r.answers.length === 2;
    const head = (i) => `<h4>${"AB"[i]}${r.who.length ? `: ${esc(r.who[i])}` : ""}${r.you === i ? " (your pick)" : ""}</h4>`;
    const st = r.state === "asking" ? "Both are answering" : r.state === "failed" ? "One of them couldn't answer" : r.picked && r.state === "judging" ? "Noted. It's still being judged" : "";
    return `<article class="ar-duel"><h3>${esc(r.q)}</h3><p class="ar-q" role="status">${st || when(r.at)}</p>
      ${two ? `<div class="ar-two">${[0, 1].map((i) => `<div>${head(i)}${r.picked ? text(`${r.id}.${i}`, r.answers[i]) : md(r.answers[i])}${r.picked ? "" : `<button type="button" class="ar-go" data-what="compete" data-id="${esc(r.id)}" data-act="${"ab"[i]}">${"AB"[i]} is better</button>`}</div>`).join("")}</div>` : ""}
      ${two && !r.picked ? `<p class="ar-acts"><button type="button" data-what="compete" data-id="${esc(r.id)}" data-act="tie">The same</button><button type="button" data-what="compete" data-id="${esc(r.id)}" data-act="none">Just show who's who</button></p>` : ""}
      ${r.said ? `<p class="ar-said">${esc(r.said)}</p>` : ""}</article>`;
  }
  const compete = (d) => (d ? `${d.totals.map(score).join("")}${d.rows.map(duel).join("") || '<p class="ar-q">No round yet. Ask something you can judge the answer to.</p>'}` : "");

  const form = (what, label, ph, button, note) => `<form data-form="${what}"><label for="ar-${what}">${label}</label><textarea id="ar-${what}" rows="3" placeholder="${ph}"></textarea>
    <p class="ar-start"><button type="submit" class="ar-go">${button}</button><span class="ar-q">${note}</span></p></form>`;

  function fill() {
    const a = host.querySelector('[data-live="ring"]'), b = host.querySelector('[data-live="compete"]');
    const at = document.activeElement && host.contains(document.activeElement) ? document.activeElement.dataset : null;
    if (a) a.innerHTML = ring(D.ring);
    if (b) b.innerHTML = compete(D.compete);
    if (at && at.wide) { const x = host.querySelector(`[data-wide="${CSS.escape(at.wide)}"]`); if (x) x.focus({ preventScroll: true }); }
  }
  async function draw(body) {
    host = body;
    try { D = await api("arena"); } catch { body.innerHTML = '<div class="ar"><p class="ar-q">The Arena page could not load. Open it again in a moment.</p></div>'; return; }
    if (!D.on) { body.innerHTML = '<div class="ar"><p class="ar-q">Competition and Ring mode are off. Turn one on on the Features page.</p></div>'; return; }
    const s = D.compete && D.compete.seats;
    body.innerHTML = `<div class="ar"><p class="ar-msg" role="status"></p>
      ${D.ring ? `<div class="ar-part"><h2>Ring mode</h2>${form("ring", "What should they argue about?", "Which of these two should I do first, and why?", "Start the panel", D.ring.cost ? `Takes ${esc(D.ring.cost)}.` : "Needs two seats whose AI is set up here.")}<div data-live="ring"></div></div>` : ""}
      ${D.compete ? `<div class="ar-part"><h2>Competition</h2>${form("compete", "What should both answer?", "Explain it the way you'd want it explained", "Ask both", `${esc(s[0])} against ${esc(s[1])}, judged by you and ${esc(s[2])}.`)}<div data-live="compete"></div></div>` : ""}</div>`;
    fill();
    body.onsubmit = async (e) => {
      const f = e.target.closest("[data-form]"); if (!f) return;
      e.preventDefault();
      const box = f.querySelector("textarea"), b = f.querySelector("button"); b.disabled = true;
      const r = await api("arena", { what: f.dataset.form, q: box.value }).catch(() => null);
      const n = (D[f.dataset.form].rows[0] || {}).id; D = await api("arena").catch(() => D);
      const began = (D[f.dataset.form].rows[0] || {}).id !== n; // it shows below: nothing more to say
      b.disabled = false; say(!r ? "That didn't work. Try again." : began ? "" : r.message);
      if (began) { box.value = ""; open = ""; }
      live();
    };
    body.onclick = async (e) => {
      const b = e.target.closest("[data-wide], [data-open], [data-act]"); if (!b) return;
      if (b.dataset.wide) { const k = b.dataset.wide; if (wide.has(k)) wide.delete(k); else wide.add(k); fill(); return; }
      if (b.dataset.open) { open = b.dataset.open; fill(); return; }
      b.disabled = true;
      const r = await api("arena", { what: b.dataset.what, id: b.dataset.id, act: b.dataset.act }).catch(() => null);
      if (!r) { b.disabled = false; say("That didn't work. Try again."); return; }
      say(b.dataset.what === "compete" ? "" : r.message); live();
    };
  }
  const say = (t) => { const p = host && host.querySelector(".ar-msg"); if (p) p.textContent = t; };
  // something moved: fetch once for a burst of events, and redraw all but the boxes you may be writing in
  function live() {
    clearTimeout(timer);
    timer = setTimeout(async () => {
      if (!host || !host.querySelector(".ar")) return;
      const d = await api("arena").catch(() => null); if (!d || !host.querySelector(".ar")) return;
      D = d; fill();
    }, 200);
  }
  return { draw, live };
})();
