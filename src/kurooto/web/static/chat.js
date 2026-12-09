// The Chat page (0.8.14, look.chat_page; web/chat_api.py): the phone app's chat on the dashboard. The same chats and
// messages as the app, newest at the bottom, Kurooto's buttons under its messages, files as links, the app's "Waiting
// for you" questions with their answers, and a box to write in the open chat. A tap or a message here goes the same
// way as one in the app, so a question settles everywhere and the chat's AI context carries. Loaded on demand by
// home.js (renderChat), which calls CHATPAGE.mount(body, api, opts) and hands every {t: "chat"} live message to
// CHATPAGE.live(m). Nothing here is fetched from the internet; the links in messages open like any other link.
// Attachments (0.9.0, dashboard.chat_attach): a picture pasted (Ctrl+V), files dropped anywhere on the page or picked
// with the paperclip wait above the box with a small preview and × to take them off, then go up in parts with the
// message (chat/upload, then chat/send's files) and reach the AI as a file sent from the phone does.
"use strict";
(function () {
  const S = { body: null, api: null, opts: {}, list: null, sid: "main", msgs: [], reply: null, note: "", busy: false, timer: 0, readAt: "", files: [], newProject: "", find: "", hits: null, showArchived: false, flash: "", streams: {}, jobs: {} };
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  // .cp .log undoes style.css's .log (a 180 px box): the messages fill the page, the box to write in at its foot
  const CSS = `.cp{display:grid;grid-template-columns:minmax(180px,240px) minmax(0,1fr);gap:14px;height:100%;min-height:420px}
  body:not(.dense) .cp{height:72vh}
  .cp .ss{display:flex;flex-direction:column;gap:2px;overflow:auto;border-right:1px solid var(--rule,var(--line));padding-right:10px}
  .cp .ss button.s{display:flex;flex-direction:column;align-items:stretch;text-align:left;width:100%;padding:6px 8px;border:1px solid transparent;background:none;color:inherit;border-radius:6px;cursor:pointer;font:inherit}
  .cp .ss button.s.on{background:var(--raised,var(--panel));border-color:var(--rule,var(--line))}
  .cp .ss .top{display:flex;gap:6px;align-items:baseline}.cp .ss .nm{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-weight:600}
  .cp .ss .ln{color:var(--dim);font-size:12px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .cp .ss .un{background:var(--accent);color:var(--accent-contrast);border-radius:9px;padding:0 6px;font-size:11px;font-weight:600}
  .cp .ss .wk{color:var(--accent-text);font-size:11px}.cp .ss .new{margin-top:6px}
  .cp .ss select.np,.cp .hd select.pj,.cp .hd select.br{font:inherit;font-size:12px;max-width:100%;background:var(--panel);color:var(--fg);border:1px solid var(--rule,var(--line));border-radius:6px;padding:3px 4px}
  .cp .th{display:flex;flex-direction:column;min-width:0;min-height:0}
  .cp .hd{display:flex;gap:8px;align-items:center;padding-bottom:6px;border-bottom:1px solid var(--rule,var(--line))}
  .cp .hd b{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.cp .hd .d{font-size:12px}
  .cp .wt{border:1px solid var(--rule,var(--line));border-radius:8px;padding:6px 10px;margin:8px 0 0;max-height:34%;overflow:auto}
  .cp .wt h4{margin:0 0 4px}.cp .wi{padding:6px 0;border-top:1px solid var(--rule,var(--line))}.cp .wi:first-of-type{border-top:0}
  .cp .wi .tx{white-space:pre-wrap;overflow-wrap:anywhere}
  .cp .log{flex:1;overflow:auto;padding:10px 2px;display:flex;flex-direction:column;gap:8px;min-height:0;max-height:none;margin:0}
  .cp .day{align-self:center;color:var(--dim);font-size:11px;margin:6px 0 0}
  .cp .m{max-width:78%;align-self:flex-start;background:var(--raised,var(--panel));border:1px solid var(--rule,var(--line));border-radius:10px;padding:7px 10px}
  .cp .m.you{align-self:flex-end;background:color-mix(in srgb,var(--accent) 16%,var(--panel))}
  .cp .m .tt{font-weight:600;margin-bottom:2px}.cp .m .tx{white-space:pre-wrap;overflow-wrap:anywhere}
  .cp .m .tx code{font-family:var(--code,var(--mono));font-size:.92em;background:color-mix(in srgb,var(--fg) 8%,transparent);padding:0 3px;border-radius:3px}
  .cp .m .q{border-left:2px solid var(--lav);padding-left:6px;color:var(--dim);font-size:12px;margin-bottom:4px;white-space:pre-wrap;overflow-wrap:anywhere}
  .cp .m .meta{color:var(--dim);font-size:11px;margin-top:3px;display:flex;gap:8px;align-items:center}
  .cp .m .meta button{border:0;background:none;color:var(--dim);padding:0;font-size:11px;cursor:pointer;text-decoration:underline}
  .cp .m .bt{display:flex;flex-wrap:wrap;gap:6px;margin-top:6px}.cp .m .bt a{padding:5px 12px;border:1px solid var(--rule,var(--line));border-radius:6px;font-size:13px}
  .cp .m .fl{margin-top:4px}.cp .m.gone .tx{color:var(--dim);font-style:italic}
  .cp .in{border-top:1px solid var(--rule,var(--line));padding-top:8px}
  .cp .in .re{font-size:12px;color:var(--dim);margin-bottom:4px;display:flex;gap:8px}.cp .in .re span{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .cp .in form{display:flex;gap:8px;align-items:flex-end}.cp .in textarea{flex:1;resize:none;min-height:2.4em;max-height:9em;font:inherit;padding:6px 8px;background:var(--panel);color:var(--fg);border:1px solid var(--rule,var(--line))}
  .cp .say{min-height:1.3em;font-size:12px;color:var(--dim)}.cp .say.bad{color:var(--bad)}
  .cp .in .clip{display:flex;align-items:center;justify-content:center;padding:6px 8px;background:none;border:1px solid var(--rule,var(--line));border-radius:6px;color:var(--dim);cursor:pointer}.cp .in .clip:hover{color:var(--fg)}
  .cp .at{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:6px}
  .cp .at .ch{display:flex;align-items:center;gap:6px;max-width:260px;padding:3px 2px 3px 3px;border:1px solid var(--rule,var(--line));border-radius:8px;background:var(--raised,var(--panel));font-size:12px}
  .cp .at img,.cp .at .ic{width:40px;height:40px;object-fit:cover;border-radius:5px;flex:none}
  .cp .at .ic{display:flex;align-items:center;justify-content:center;background:color-mix(in srgb,var(--fg) 8%,transparent);color:var(--dim);font-size:10px;text-transform:uppercase;overflow:hidden}
  .cp .at .nm{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .cp .at button{border:0;background:none;color:var(--dim);cursor:pointer;font-size:16px;line-height:1;padding:2px 6px}.cp .at button:hover{color:var(--fg)}
  .cp.drop .th{outline:2px dashed var(--accent);outline-offset:-2px;border-radius:8px}.cp input.pick{display:none}
  .cp .m .tx.md{white-space:normal}.cp .m .tx.md>:first-child{margin-top:0}.cp .m .tx.md>:last-child{margin-bottom:0}
  .cp .m.streaming{border-style:dashed}
  .cp .cmpg{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:8px;align-items:start}.cp .cmpg .m{max-width:none;margin:0}
  .cp .cmpk{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:4px 0}
  .cp{position:relative}.cp .ins{position:absolute;top:0;right:0;bottom:0;width:min(560px,100%);overflow:auto;background:var(--panel);border-left:1px solid var(--rule,var(--line));padding:10px 14px;z-index:6}
  .cp .ins .ih{display:flex;justify-content:space-between;align-items:center}.cp .ins pre{white-space:pre-wrap;word-break:break-word;font-size:.85em;max-height:40vh;overflow:auto;background:var(--bg);padding:6px}
  .cp .ins summary{cursor:pointer;margin:6px 0}.cp .ins .insitems{margin:4px 0;padding-left:1.2em}.cp .ins .insitems li{margin:3px 0}
  .cp.noart [data-art]{display:none}.cp .art .artb{display:flex;gap:10px;align-items:center;flex-wrap:wrap}.cp .art pre{max-height:none}
  .cp .art .arte{width:100%;min-height:50vh;font-family:var(--code,var(--mono));font-size:.9em;background:var(--bg);color:var(--fg);border:1px solid var(--rule,var(--line));padding:6px}
  .cp .art .artm{min-height:4em}
  .cp .art .artf{width:100%;height:70vh;border:1px solid var(--rule,var(--line));background:#fff}
  .cp .in{position:relative}.cp .pk{position:absolute;bottom:100%;left:0;right:0;max-height:16em;overflow:auto;background:var(--panel);border:1px solid var(--rule,var(--line));z-index:5}
  .cp .pk button{display:block;width:100%;text-align:left;padding:4px 8px;background:none;border:0;color:var(--fg);font:inherit;cursor:pointer;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .cp .pk button.on,.cp .pk button:hover{background:var(--rule,var(--line))}
  .cp .ss input.fd{font:inherit;font-size:12px;width:100%;box-sizing:border-box;margin-bottom:6px;padding:4px 6px;background:var(--panel);color:var(--fg);border:1px solid var(--rule,var(--line));border-radius:6px}
  .cp .ss .hit .ln{white-space:normal}.cp .m.flash{outline:2px solid var(--accent);outline-offset:2px}
  .cp .md p{margin:.45em 0}.cp .md h1,.cp .md h2,.cp .md h3,.cp .md h4{margin:.7em 0 .3em;line-height:1.25}.cp .md h1{font-size:1.25em}.cp .md h2{font-size:1.15em}.cp .md h3,.cp .md h4{font-size:1.02em}
  .cp .md ul,.cp .md ol{margin:.35em 0;padding-left:1.4em}.cp .md li{margin:.15em 0}.cp .md li.i1{margin-left:1.2em}.cp .md li.i2{margin-left:2.4em}
  .cp .md blockquote{margin:.4em 0;padding-left:.7em;border-left:3px solid var(--lav);color:var(--dim)}.cp .md hr{border:0;border-top:1px solid var(--rule,var(--line));margin:.6em 0}
  .cp .md table{border-collapse:collapse;margin:.4em 0;display:block;overflow-x:auto;max-width:100%}.cp .md th,.cp .md td{border:1px solid var(--rule,var(--line));padding:3px 8px;text-align:left}.cp .md th{background:color-mix(in srgb,var(--fg) 6%,transparent)}
  .cp .md .cb{margin:.45em 0;border:1px solid var(--rule,var(--line));border-radius:6px;overflow:hidden}.cp .md .cbh{display:flex;justify-content:space-between;align-items:center;padding:2px 8px;font-size:11px;color:var(--dim);background:color-mix(in srgb,var(--fg) 6%,transparent)}
  .cp .md .cbh button{border:0;background:none;color:var(--dim);cursor:pointer;font-size:11px;text-decoration:underline;padding:0}.cp .md pre{margin:0;padding:8px 10px;overflow-x:auto;font-family:var(--code,var(--mono));font-size:.9em;line-height:1.4}
  .cp .m .md pre code{background:none;padding:0;border-radius:0}.cp .md .kd{display:block;overflow-x:auto;margin:.4em 0}.cp .md .tex{font-family:var(--code,var(--mono));color:var(--dim)}
  @media (max-width:720px){.cp{grid-template-columns:1fr;height:auto}.cp .ss{border-right:0;max-height:30vh}.cp .log{max-height:60vh}}`;

  // ------------------------------------------------------------------------------------------- helpers
  const here = () => S.body && S.body.isConnected && S.body.querySelector(".cp");
  const hhmm = (t) => new Date(t * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  const dayOf = (t) => new Date(t * 1000).toLocaleDateString([], { weekday: "short", day: "numeric", month: "short" });
  const size = (n) => (n >= 1048576 ? `${(n / 1048576).toFixed(1)} MB` : n >= 1024 ? `${Math.round(n / 1024)} KB` : `${n || 0} B`);
  const newId = () => Array.from(crypto.getRandomValues(new Uint8Array(8)), (b) => b.toString(16).padStart(2, "0")).join("");
  // what Kurooto writes, safely: escaped first, then `code`, *bold* / **bold** and web links (links.js opens them)
  function rich(text) {
    let h = esc(text);
    h = h.replace(/`([^`\n]+)`/g, "<code>$1</code>");
    h = h.replace(/\*\*([^*\n]+)\*\*/g, "<b>$1</b>").replace(/(^|[\s(])\*(\S(?:[^*\n]*\S)?)\*(?=[\s).,;:!?]|$)/g, "$1<b>$2</b>");
    return h.replace(/https?:\/\/[^\s<>"']+[^\s<>"'.,;:!?)]/g, (u) => `<a href="${u}" target="_blank" rel="noopener noreferrer">${u}</a>`);
  }
  // (0.10.0, dashboard.chat_markdown) Markdown, fenced code with Copy and LaTeX (home.js's KaTeX, vendored), for what
  // Kurooto writes. Safe by construction: code and maths are taken out first, the rest is escaped, and only the tags
  // made here are produced; links are http(s) only. Maths waits for KaTeX the first time, then the page draws again.
  function md(text) {
    const keep = [], hold = (h) => `\u0000${keep.push(h) - 1}\u0000`;
    let t = String(text || "").replace(/\r\n?/g, "\n");
    t = t.replace(/```([^\n`]*)\n([\s\S]*?)(?:```|$(?![\s\S]))/g, (_, lang, code) => hold(
      `<div class="cb"><div class="cbh"><span>${esc(lang.trim() || "code")}</span><span><button type="button" data-art="1" title="Open it beside the chat: its versions, download, preview">open</button> <button type="button" data-copy="1">copy</button></span></div><pre><code>${esc(code.replace(/\n$/, ""))}</code></pre></div>`));
    const math = (tex, dsp) => {
      if (!window.katex) { mathWanted(); return hold(`<span class="tex">${esc(dsp ? `$$${tex}$$` : `$${tex}$`)}</span>`); }
      try {
        const h = window.katex.renderToString(tex, { displayMode: dsp, throwOnError: false, trust: false, output: "html" });
        return hold(dsp ? `<span class="kd">${h}</span>` : h);
      } catch { return hold(`<span class="tex">${esc(tex)}</span>`); }
    };
    t = t.replace(/\$\$([\s\S]+?)\$\$/g, (_, x) => math(x.trim(), true)).replace(/\\\[([\s\S]+?)\\\]/g, (_, x) => math(x.trim(), true));
    t = t.replace(/\\\(([\s\S]+?)\\\)/g, (_, x) => math(x.trim(), false));
    t = t.replace(/(^|[^\\$\w])\$(?=\S)([^$\n]+?)(?<=\S)\$(?![\w$])/g, (_, pre, x) => pre + math(x, false));
    t = t.replace(/`([^`\n]+)`/g, (_, x) => hold(`<code>${esc(x)}</code>`));
    const inl = (x) => esc(x)
      .replace(/\[([^\]\n]+)\]\((https?:\/\/[^\s)]+)\)/g, (_, label, u) => hold(`<a href="${u}" target="_blank" rel="noopener noreferrer">${label}</a>`))
      .replace(/https?:\/\/[^\s<>"']+[^\s<>"'.,;:!?)]/g, (u) => hold(`<a href="${u}" target="_blank" rel="noopener noreferrer">${u}</a>`))
      .replace(/\*\*([^*\n]+)\*\*|__([^_\n]+)__/g, (_, a, b) => `<b>${a || b}</b>`)
      .replace(/(^|[\s(])\*(\S(?:[^*\n]*\S)?)\*(?=[\s).,;:!?]|$)|(^|[\s(])_(\S(?:[^_\n]*\S)?)_(?=[\s).,;:!?]|$)/g, (_, p1, a, p2, b) => `${p1 || p2 || ""}<i>${a || b}</i>`)
      .replace(/~~([^~\n]+)~~/g, "<s>$1</s>");
    const lines = t.split("\n"), out = [];
    let para = [];
    const flush = () => { if (para.length) out.push(`<p>${para.map(inl).join("<br>")}</p>`); para = []; };
    const cells = (row) => row.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
    for (let i = 0; i < lines.length; i++) {
      const ln = lines[i];
      let m;
      if (!ln.trim()) { flush(); continue; }
      if (/^\u0000\d+\u0000$/.test(ln.trim())) { flush(); out.push(ln.trim()); continue; }
      if ((m = ln.match(/^(#{1,6})\s+(.*)$/))) { flush(); const n = Math.min(4, m[1].length); out.push(`<h${n}>${inl(m[2])}</h${n}>`); continue; }
      if (/^\s*([-*_])(\s*\1){2,}\s*$/.test(ln)) { flush(); out.push("<hr>"); continue; }
      if (/^\s*\|.*\|\s*$/.test(ln) && i + 1 < lines.length && /^\s*\|?\s*:?-{2,}/.test(lines[i + 1])) {
        flush();
        const head = cells(ln); i += 1;
        const body = [];
        while (i + 1 < lines.length && /^\s*\|.*\|\s*$/.test(lines[i + 1])) body.push(cells(lines[++i]));
        out.push(`<table><thead><tr>${head.map((c) => `<th>${inl(c)}</th>`).join("")}</tr></thead><tbody>${body.map((r) => `<tr>${r.map((c) => `<td>${inl(c)}</td>`).join("")}</tr>`).join("")}</tbody></table>`);
        continue;
      }
      if (/^\s*>/.test(ln)) {
        flush();
        const q = [ln.replace(/^\s*>\s?/, "")];
        while (i + 1 < lines.length && /^\s*>/.test(lines[i + 1])) q.push(lines[++i].replace(/^\s*>\s?/, ""));
        out.push(`<blockquote>${q.map(inl).join("<br>")}</blockquote>`);
        continue;
      }
      if ((m = ln.match(/^(\s*)([-*+]|\d+[.)])\s+(.*)$/))) {
        flush();
        const ordered = /\d/.test(m[2]), tag = ordered ? "ol" : "ul", items = [];
        let cur = m;
        for (;;) {
          const depth = Math.min(2, Math.floor(cur[1].replace(/\t/g, "  ").length / 2));
          items.push(`<li class="i${depth}">${inl(cur[3])}</li>`);
          const nx = i + 1 < lines.length ? lines[i + 1].match(/^(\s*)([-*+]|\d+[.)])\s+(.*)$/) : null;
          if (!nx || /\d/.test(nx[2]) !== ordered) break;
          cur = nx; i += 1;
        }
        const start = ordered ? parseInt(m[2], 10) : 1;
        out.push(`<${tag}${ordered && start !== 1 ? ` start="${start}"` : ""}>${items.join("")}</${tag}>`);
        continue;
      }
      para.push(ln);
    }
    flush();
    let html = out.join("");
    for (let k = 0; k < 3 && /\u0000\d+\u0000/.test(html); k++) html = html.replace(/\u0000(\d+)\u0000/g, (_, n) => keep[+n] ?? "");
    return html;
  }
  let mathAsked = false;
  function mathWanted() { // KaTeX loads the first time a message has maths; then the page is drawn again with it
    if (mathAsked || typeof window.loadKatex !== "function") return;
    mathAsked = true;
    const p = window.loadKatex();
    if (p && p.then) p.then(() => { if (window.katex) render(); });
  }
  const mdOn = () => !(S.list && S.list.markdown === false);
  const session = () => ((S.list && S.list.sessions) || []).find((r) => r.id === S.sid);
  const attachOn = () => !!(S.list && S.list.attach && S.list.attach.on);
  const say = (text, bad) => { S.note = text || ""; const el = S.body && S.body.querySelector(".cp .say"); if (el) { el.textContent = S.note; el.classList.toggle("bad", !!bad); } };

  // ---------------------------------------------------------------------------------------------- load
  function mount(body, api, opts) {
    S.body = body; S.api = api; S.opts = opts || {}; S.reply = null; S.note = "";
    try { S.sid = localStorage.getItem("kurooto.chat.session") || "main"; } catch { S.sid = "main"; }
    if (!document.getElementById("chat-css")) { const st = document.createElement("style"); st.id = "chat-css"; st.textContent = CSS; document.head.appendChild(st); }
    body.onclick = click; body.onsubmit = submit; body.onchange = (e) => { if (!projectPicked(e)) picked(e); };
    body.oninput = finding;
    body.innerHTML = '<p class="d">Loading the chat…</p>';
    load(true);
  }
  async function load(thread) {
    let r; try { r = await S.api("chat"); } catch { if (S.body) S.body.innerHTML = '<p class="d">The chat could not load.</p>'; return; }
    if (!S.body || !S.body.isConnected) return;
    if (!r || r.on === false || r.off || r.ok === false) { S.list = null; S.body.innerHTML = `<div class="cp-off"><p>${esc((r && r.note) || "The chat isn't available.")}</p>${r && r.on === false && S.opts.open ? '<p><a href="#" data-page="features">Features</a></p>' : ""}</div>`; return; }
    S.list = r;
    if (!session()) S.sid = "main";
    if (thread) await openThread(S.sid, false);
    render(); markRead();
  }
  async function openThread(sid, draw = true) {
    S.sid = sid; S.reply = null; S.inspect = null; S.art = null;
    try { localStorage.setItem("kurooto.chat.session", sid); } catch { /* fine */ }
    let r; try { r = await S.api(`chat/thread?session=${encodeURIComponent(sid)}`); } catch { r = null; }
    S.msgs = (r && r.msgs) || [];
    if (draw) render();
    markRead();
  }
  // the newest message here counts as read, as when the app shows the chat; the app keeps its own badge (its marks)
  function markRead() {
    const s = session(), lastMsg = S.msgs[S.msgs.length - 1];
    if (!s || !lastMsg || document.hidden || !here()) return;
    if (s.read === lastMsg.id || S.readAt === `${S.sid}:${lastMsg.id}`) return;
    S.readAt = `${S.sid}:${lastMsg.id}`; s.read = lastMsg.id; s.unread = 0;
    S.api("chat/op", { op: "read", session: S.sid, upto: lastMsg.id }).catch(() => {});
  }
  document.addEventListener("visibilitychange", () => { if (!document.hidden && here()) markRead(); });

  // -------------------------------------------------------------------------------------------- render
  function sessionsHtml() {
    const L = S.list, working = new Set(L.working || []), tl = L.tools || {};
    // (0.10.0, dashboard.chat_search) a search box at the top: its matches replace the list until it's emptied
    const box = tl.search ? `<input class="fd" type="search" data-find="1" placeholder="Search all chats" aria-label="Search all chats" value="${esc(S.find)}">` : "";
    if (tl.search && S.hits) {
      const hits = S.hits.length ? S.hits.map((h) => `<button class="s hit" data-hit="${esc(h.session)}" data-mid="${esc(h.id)}"><span class="top"><span class="nm">${esc(h.title || "Chat")}</span><span class="d">${esc(dayOf(h.at || 0))}</span></span><span class="ln">${h.from === "you" ? "you: " : ""}${esc(h.snip)}</span></button>`).join("") : '<p class="d">Nothing found.</p>';
      return `<nav class="ss" aria-label="chats">${box}${hits}</nav>`;
    }
    const archived = L.sessions.filter((r) => r.archived), shown = L.sessions.filter((r) => !r.archived || S.showArchived || r.id === S.sid);
    const more = tl.archive && archived.length ? `<button class="new" data-showarch="1">${S.showArchived ? "hide archived" : `archived (${archived.length})`}</button>` : "";
    const rows = shown.map((r) => `<button class="s${r.id === S.sid ? " on" : ""}" data-s="${esc(r.id)}"><span class="top"><span class="nm">${esc(r.title || "New chat")}</span>${working.has(r.id) ? '<span class="wk">working</span>' : ""}${r.unread ? `<span class="un" title="unread">${r.unread > 99 ? "99+" : r.unread}</span>` : ""}</span><span class="ln">${r.project_title ? `${esc(r.project_title)} · ` : ""}${esc(r.last || "")}</span></button>`).join("");
    const canNew = L.switches && L.switches.chat_sessions !== false;
    const projs = L.projects || []; // (0.10.0) a new chat can start in a project
    const pick = canNew && projs.length ? `<select class="np" data-newproj="1" aria-label="Project for a new chat" title="Start the new chat in a project (its instructions, memory and files)"><option value="">no project</option>${projs.map((p) => `<option value="${esc(p.slug)}"${p.slug === S.newProject ? " selected" : ""}>${esc(p.title)}</option>`).join("")}</select>` : "";
    return `<nav class="ss" aria-label="chats">${box}${rows}${canNew ? '<button class="new" data-new="1">+ new chat</button>' : ""}${pick}${more}</nav>`;
  }
  function waitingHtml() {
    const items = (S.list && S.list.waiting) || [];
    if (!items.length) return "";
    const one = (it) => {
      const bits = [];
      for (const c of it.choices || []) bits.push(`<button data-ans="${esc(it.id)}" data-v="${esc(c)}">${esc(c)}</button>`);
      (it.buttons || []).forEach((b, i) => bits.push(b.url ? `<a href="${esc(b.url)}" target="_blank" rel="noopener noreferrer">${esc(b.label)}</a>` : `<button data-wbtn="${esc(it.id)}" data-n="${i}">${esc(b.label)}</button>`));
      if (it.reply) bits.push(`<button data-wreply="${esc(it.id)}">answer…</button>`);
      if (it.later) bits.push(`<button data-ans="${esc(it.id)}" data-v="later">later</button>`);
      if (!it.qid) bits.push(`<button data-dismiss="${esc(it.id)}" title="take it off the list, here and on your phones">dismiss</button>`);
      return `<div class="wi"><div class="tx">${it.title ? `<b>${esc(it.title)}</b>\n` : ""}${rich(it.text)}</div><div class="bt">${bits.join(" ")}</div></div>`;
    };
    return `<section class="wt" aria-label="waiting for you"><h4>Waiting for you</h4>${items.map(one).join("")}</section>`;
  }
  function msgHtml(m) {
    const you = m.from === "you", gone = !!m.deleted;
    let h = `<div class="m${you ? " you" : ""}${gone ? " gone" : ""}${S.flash && S.flash === m.id ? " flash" : ""}" data-id="${esc(m.id)}">`;
    if (m.quote && !gone) h += `<div class="q">${esc((m.quote.from === "you" ? "you: " : "") + (m.quote.text || ""))}</div>`;
    if (m.title && !gone) h += `<div class="tt">${esc(m.title)}</div>`;
    h += gone ? `<div class="tx">deleted</div>` : !you && mdOn() ? `<div class="tx md">${md(m.text || "")}</div>` : `<div class="tx">${rich(m.text || "")}</div>`;
    for (const f of gone ? [] : m.files || (m.file ? [m.file] : [])) { // (0.9.0) files: all of them, when there are more than one
      const label = `${esc(f.name)} <span class="d">${size(f.size)}</span>`, kind = String(f.mime || "").startsWith("image/") ? "picture" : "file";
      h += `<div class="fl">${kind}: ${f.url ? `<a href="${esc(f.url)}" target="_blank" rel="noopener noreferrer">${label}</a>` : `${label} <span class="d">(on this computer)</span>`}</div>`;
    }
    if ((m.buttons || []).length && !gone) {
      h += `<div class="bt">${m.buttons.map((b, i) => (b.url ? `<a href="${esc(b.url)}" target="_blank" rel="noopener noreferrer">${esc(b.label)}</a>` : `<button data-btn="${esc(m.id)}" data-n="${i}">${esc(b.label)}</button>`)).join("")}</div>`;
    }
    const marks = [hhmm(m.at || 0)];
    if (m.edited && !gone) marks.push("edited");
    if (m.pinned) marks.push("pinned");
    const againable = !gone && (S.list.tools || {}).again && (you ? !(m.file || m.files) && (m.text || "").trim() : m.re);
    if (S.cmpFor === m.id) { // (0.10.0) which AIs to compare: two or three of those set up here
      h += `<div class="cmpk">${(S.list.brains || []).map((b) => `<label><input type="checkbox" data-cmpb="${esc(b.id)}"${(S.cmpPick || []).includes(b.id) ? " checked" : ""}> ${esc(b.label)}</label>`).join("")}<button data-cmpgo="${esc(m.id)}">ask these</button><button data-cmpfor="">cancel</button></div>`;
    }
    h += `<div class="meta"><span>${marks.join(" · ")}</span>${gone ? "" : `<button data-reply="${esc(m.id)}">reply</button>`}${againable ? `<button data-again="${esc(m.id)}" title="${you ? "Ask this once more" : "Ask the message this answers once more (with this chat's AI as set now)"}">again</button>` : ""}${againable && you ? `<button data-editagain="${esc(m.id)}" title="Change this message and ask it again">edit</button>` : ""}${againable && you && (S.list.tools || {}).compare && (S.list.brains || []).length > 1 ? `<button data-cmpfor="${esc(m.id)}" title="Ask two or three AIs this, side by side">compare</button>` : ""}${!gone && !you && m.re && (S.list.tools || {}).inspect ? `<button data-inspect="${esc(m.id)}" title="What the AI was sent for this answer, and which AI answered">context</button>` : ""}${!gone && (S.list.tools || {}).branch ? `<button data-branch="${esc(m.id)}" title="A new chat that carries this one up to here">branch</button>` : ""}</div></div>`;
    return h;
  }
  function threadHtml() {
    let h = "", day = "";
    // (0.10.0, compare) the answers to one compared message sit side by side where the first came, the latest per AI
    const groups = {};
    for (const m of S.msgs) if (m.cmp) (groups[m.cmp] = groups[m.cmp] || new Map()).set(m.cmpb || m.id, m);
    const drawn = new Set();
    for (const m of S.msgs) {
      const d = dayOf(m.at || 0);
      if (d !== day) { day = d; h += `<div class="day">${esc(d)}</div>`; }
      if (m.cmp) {
        if (drawn.has(m.cmp)) continue;
        drawn.add(m.cmp);
        h += `<div class="cmpg">${[...groups[m.cmp].values()].map(msgHtml).join("")}</div>`;
        continue;
      }
      h += msgHtml(m);
    }
    const sofar = S.streams[S.sid];
    if (sofar) h += `<div class="m streaming"><div class="tx${mdOn() ? " md" : ""}">${mdOn() ? md(sofar) : rich(sofar)}</div><div class="meta"><span>writing…</span></div></div>`;
    return h || `<p class="d">Nothing here yet. ${S.sid === "main" ? "Kurooto's own messages land here; write below to start." : "Write below to start this chat."}</p>`;
  }
  function render() {
    if (!S.body || !S.body.isConnected || !S.list) return;
    const old = S.body.querySelector(".cp .log"), atEnd = !old || old.scrollHeight - old.scrollTop - old.clientHeight < 40;
    const ta = S.body.querySelector(".cp textarea"), draft = ta ? ta.value : "", focused = ta && document.activeElement === ta;
    const ae = S.body.querySelector(".cp .art textarea.arte"); // (0.10.1) an artifact being edited survives a redraw
    const edit = ae && S.art ? { v: ae.value, a: ae.selectionStart, b: ae.selectionEnd, f: document.activeElement === ae, i: S.art.i, n: S.art.list.length } : null;
    const s = session() || { id: "main", title: S.list.name };
    const own = s.id !== "main" && S.list.switches && S.list.switches.chat_sessions !== false;
    const projs = (S.list.projects || []);
    const pj = own && projs.length ? `<select class="pj" data-proj="1" aria-label="This chat's project" title="Which project this chat works in">${["", ...projs.map((p) => p.slug)].map((v) => `<option value="${esc(v)}"${(s.project || "") === v ? " selected" : ""}>${v ? esc((projs.find((p) => p.slug === v) || {}).title) : "no project"}</option>`).join("")}</select>` : "";
    const brains = S.list.brains || [];
    const bp = own && brains.length ? `<select class="br" data-brain="1" aria-label="Which AI answers in this chat" title="Which AI answers here (or start a message with @claude, @gemini ...)">${["", ...brains.map((b) => b.id)].map((v) => `<option value="${esc(v)}"${(s.brain || "") === v ? " selected" : ""}>${v ? esc((brains.find((b) => b.id === v) || {}).label) : "main AI"}</option>`).join("")}</select><select class="br" data-effort="1" aria-label="How hard it thinks" title="How hard it thinks">${["", "low", "medium", "high"].map((v) => `<option value="${v}"${(s.effort || "") === v ? " selected" : ""}>${v || "effort: auto"}</option>`).join("")}</select>${modelPick(s, brains)}` : "";
    const tl = S.list.tools || {};
    const job = S.jobs[S.sid], busy = (S.list.working || []).includes(S.sid);
    const callb = tl.call && own ? `<button data-callabout="1" title="A call now that starts from this chat; what's said comes back into it">call</button>` : "";
    const hand = tl.handoff && S.opts.openTerm ? `<button data-handoff="1" title="Carry this chat on in agy or Claude Code, in a terminal here">terminal</button>` : "";
    const stop = busy && job ? `<button data-stopjob="${esc(job)}" title="Stop the AI working on this chat">stop</button>` : "";
    const extra = `${stop}${callb}${hand}${tl.export ? '<button data-export="1" title="Download this chat as a Markdown file">export</button><button data-print="1" title="A print view of this chat: print it, or save it as a PDF">PDF</button><button data-keep="1" title="Keep this chat as a Markdown file in your files">keep</button>' : ""}${own && tl.archive ? `<button data-arch="1">${s.archived ? "unarchive" : "archive"}</button>` : ""}`;
    const tools = (own ? `${pj}${bp}<button data-rename="1">rename</button><button data-pin="1">${s.pinned ? "unpin" : "pin"}</button><button data-del="1">delete</button>` : "") + extra;
    const re = S.reply ? S.msgs.find((m) => m.id === S.reply) : null;
    S.body.innerHTML = `<div class="cp${(S.list.tools || {}).artifacts ? "" : " noart"}">${sessionsHtml()}<div class="th"><div class="hd"><b>${esc(s.title || "New chat")}</b><span class="d">${s.project_title ? `project: ${esc(s.project_title)} · ` : ""}the same chat as the phone app</span>${tools}</div>${waitingHtml()}
      <div class="log" aria-live="polite">${threadHtml()}</div>
      <div class="in">${re ? `<div class="re"><span>replying to: ${esc((re.text || "").slice(0, 120))}</span><button data-noreply="1">cancel</button></div>` : ""}${trayHtml()}
      <form>${attachOn() ? `<button type="button" class="clip" data-clip="1" title="Attach pictures or files (or paste a picture, or drop files on the page)" aria-label="Attach pictures or files">${CLIP}</button>` : ""}<div class="pk" role="listbox" aria-label="Prompts" hidden></div><textarea rows="2" aria-label="Write to ${esc(S.list.name)}" placeholder="Write to ${esc(S.list.name)}: Enter sends, Shift+Enter a new line"></textarea><button class="primary" type="submit">Send</button></form>${attachOn() ? '<input type="file" class="pick" multiple hidden>' : ""}<div class="say"></div></div></div>${inspectHtml()}${artHtml()}</div>`;
    const log = S.body.querySelector(".cp .log");
    if (atEnd || !old) log.scrollTop = log.scrollHeight;
    const nta = S.body.querySelector(".cp textarea");
    nta.value = draft; if (focused || re) nta.focus({ preventScroll: true });
    nta.addEventListener("keydown", keys);
    nta.addEventListener("input", promptPick);
    say(S.note);
    const ne = edit && S.art && S.art.i === edit.i && S.art.list.length === edit.n && S.body.querySelector(".cp .art textarea.arte");
    if (ne) { ne.value = edit.v; ne.setSelectionRange(edit.a, edit.b); if (edit.f) ne.focus({ preventScroll: true }); }
    artAfter(); // (0.10.1) a Mermaid preview draws once the panel is there
  }

  // (0.10.0, dashboard.chat_artifacts) Artifacts: a code block opened beside the chat. Its versions are every block in
  // the same language in this chat's answers, oldest first; download is a data: link, as the page's CSP wants;
  // HTML and SVG preview in a sandboxed frame (no scripts, no same-origin).
  const FENCE = /```([^\n`]*)\n([\s\S]*?)(?:```|$(?![\s\S]))/g;
  const EXT = { mermaid: "mmd", python: "py", py: "py", javascript: "js", js: "js", typescript: "ts", ts: "ts", html: "html", svg: "svg", css: "css", json: "json", latex: "tex", tex: "tex", bash: "sh", sh: "sh", fish: "fish", r: "R", markdown: "md", md: "md", c: "c", cpp: "cpp", rust: "rs", go: "go", java: "java", yaml: "yaml", toml: "toml", sql: "sql" };
  function artVersions(lang) {
    const out = [];
    for (const m of S.msgs) {
      if (m.from === "you" || m.deleted) continue;
      for (const f of String(m.text || "").replace(/\r\n?/g, "\n").matchAll(FENCE)) {
        if ((f[1].trim() || "code").toLowerCase() === lang) out.push({ code: f[2].replace(/\n$/, ""), at: m.at || 0 });
      }
    }
    return out;
  }
  function openArt(lang, code) {
    const list = artVersions(lang);
    let i = list.map((v) => v.code).lastIndexOf(code);
    if (i < 0) { list.push({ code, at: 0 }); i = list.length - 1; }
    S.art = { lang, list, i, view: "code" }; S.inspect = null; render();
  }
  function artHtml() {
    const a = S.art; if (!a) return "";
    const v = a.list[a.i], ext = EXT[a.lang] || "txt", name = `artifact-${a.i + 1}.${ext}`;
    const href = `data:text/plain;charset=utf-8,${encodeURIComponent(v.code)}`;
    const canSee = a.lang === "html" || a.lang === "svg" || a.lang === "mermaid";
    const body = a.view === "edit" // (0.10.1) your edit: kept as a new version, or sent back to the AI
      ? `<textarea class="arte" aria-label="Edit it" spellcheck="false">${esc(v.code)}</textarea><p class="artb"><button data-artkeep="1">keep as a new version</button><button data-artask="1" title="Put it in the message box for the AI to work from">send to the AI</button></p>`
      : a.view === "preview" && a.lang === "mermaid" ? `<div class="artm" role="img" aria-label="The diagram">drawing…</div>`
      : a.view === "preview" && canSee
      ? `<iframe class="artf" sandbox="" title="Preview" srcdoc="${esc(a.lang === "svg" ? `<!doctype html><body style="margin:0">${v.code}</body>` : v.code)}"></iframe>`
      : `<pre>${esc(v.code)}</pre>`;
    return `<div class="ins art" role="dialog" aria-label="Artifact"><div class="ih"><b>${esc(a.lang)} <span class="d">version ${a.i + 1} of ${a.list.length}${v.mine ? " (your edit)" : ""}</span></b><button data-closeart="1" aria-label="Close">×</button></div>
      <p class="artb"><button data-artv="-1"${a.i ? "" : " disabled"}>‹ earlier</button><button data-artv="1"${a.i < a.list.length - 1 ? "" : " disabled"}>later ›</button>${canSee && a.view !== "preview" ? '<button data-artview="preview">preview</button>' : ""}${a.view !== "code" ? '<button data-artview="code">code</button>' : ""}${a.view !== "edit" ? '<button data-artview="edit">edit</button>' : ""}<button data-artcopy="1">copy</button><a href="${esc(href)}" download="${esc(name)}">download</a><button data-artsave="1" title="Keep it in your files">save</button>${a.lang === "latex" || a.lang === "tex" ? '<button data-artpdf="1" title="Compile it and open the PDF">PDF</button>' : ""}</p>${body}</div>`;
  }
  // (0.10.1) the chat's model of its AI: the ones that AI is set up with, the one in use, or another typed in
  function modelPick(s, brains) {
    const b = brains.find((x) => x.id === (s.brain || "")); if (!b) return "";
    const list = [...new Set([...(b.models || []), ...(s.model ? [s.model] : [])])];
    return `<select class="br" data-model="1" aria-label="Which model of that AI" title="Which model of ${esc(b.label)} (default: the one its effort picks)"><option value="">model: by effort</option>${list.map((m) => `<option value="${esc(m)}"${s.model === m ? " selected" : ""}>${esc(m)}</option>`).join("")}<option value="\u0000other">other…</option></select>`;
  }
  // (0.10.1) a Mermaid artifact's preview: the vendored Mermaid (loaded the first time, strict: no scripts or links
  // in diagrams) draws the SVG here, and it's shown in a sealed frame like HTML's
  let mermaidLoad = null;
  function loadMermaid() {
    if (window.mermaid) return Promise.resolve(window.mermaid);
    if (!mermaidLoad) {
      mermaidLoad = new Promise((ok, no) => {
        const s = document.createElement("script"); s.src = "/static/vendor/mermaid/mermaid.min.js";
        s.onload = () => { window.mermaid.initialize({ startOnLoad: false, securityLevel: "strict", theme: "neutral" }); ok(window.mermaid); };
        s.onerror = () => { mermaidLoad = null; no(new Error("couldn't load Mermaid")); };
        document.head.appendChild(s);
      });
    }
    return mermaidLoad;
  }
  let mermaidN = 0;
  async function artAfter() {
    const a = S.art, box = S.body && S.body.querySelector(".cp .art .artm");
    if (!a || !box || a.view !== "preview" || a.lang !== "mermaid") return;
    const code = a.list[a.i].code;
    try {
      const m = await loadMermaid();
      const { svg } = await m.render(`kmd${++mermaidN}`, code);
      if (S.art !== a || a.list[a.i].code !== code) return; // moved on meanwhile
      box.innerHTML = `<iframe class="artf" sandbox="" title="The diagram" srcdoc="${esc(`<!doctype html><body style="margin:0;background:#fff">${svg}</body>`)}"></iframe>`;
    } catch (e) {
      box.textContent = `The diagram has a mistake: ${String((e && e.message) || e).slice(0, 300)}`;
    }
  }
  // (0.10.0, jobs.inspect) "context": what one answer's request was sent, and what came of it (core/jobs.py inspect)
  function inspectHtml() {
    const r = S.inspect; if (!r) return "";
    const n = (s) => (s || "").length.toLocaleString();
    const sec = (title, text, open) => text ? `<details${open ? " open" : ""}><summary>${esc(title)} <span class="d">${n(text)} characters</span></summary><pre>${esc(text)}</pre></details>` : "";
    const P = r.parts || {}, tries = (r.tries || []).map((t) => `${esc(t.brain)}: ${esc(t.verdict || "")} in ${t.seconds}s${t.tool_calls ? `, ${t.tool_calls} tool uses` : ""}`).join("<br>");
    return `<div class="ins" role="dialog" aria-label="What was sent"><div class="ih"><b>What was sent</b><button data-closeins="1" aria-label="Close">×</button></div>
      <p>${esc(r.brain || "?")}${r.model ? ` (${esc(r.model)})` : ""} · ${esc(r.effort || "")} · ${r.seconds != null ? `${Math.round(r.seconds)} s` : esc(r.status)} · about ${r.tokens_about.toLocaleString()} tokens in (${r.chars.toLocaleString()} characters; an estimate)</p>
      ${r.receipt ? `<p class="d">${esc(r.receipt)}</p>` : ""}${tries ? `<p class="d">${tries}</p>` : ""}
      ${(r.order || []).length > 1 ? `<p class="d">Would have tried, in order: ${r.order.map(esc).join(" → ")}</p>` : ""}
      ${r.kept ? "" : `<p class="d">Its full context isn't kept any more (only the last 50 requests since Kurooto started are, in memory).</p>`}
      ${sec("Your message as the AI got it", r.prompt, true)}${sec("Project", P.project)}${(r.items || []).length ? `<details open><summary>Remembered items <span class="d">${r.items.length}; forget one and no request gets it again</span></summary><ul class="insitems">${r.items.map((i) => `<li><span class="d">${esc(i.kind || "")}</span> ${esc(i.text)} <button data-forgetitem="${esc(String(i.id))}" title="Forget it everywhere (as /memory forget)">forget</button></li>`).join("")}</ul></details>` : ""}${sec(`Remembered (${r.recalled || 0} items, as sent)`, P.memory)}${sec("Kurooto's own docs", P.selfdoc)}${sec("Scratch folder", P.scratch)}${sec("The whole context", r.context)}
      ${(r.tools || []).length ? `<details><summary>Tools <span class="d">${r.tools.length}</span></summary><p>${r.tools.map(esc).join(", ")}</p></details>` : ""}
      ${r.inherit ? "" : `<p class="d">This project doesn't use your global memory.</p>`}</div>`;
  }
  // the files waiting to go with the next message: a small picture or the file's kind, its name and size, and ×
  function trayHtml() {
    if (!S.files.length || !attachOn()) return "";
    const one = (f, i) => {
      const kind = (f.name.match(/\.([a-z0-9]{1,5})$/i) || [, "file"])[1];
      return `<span class="ch">${f.thumb ? `<img src="${esc(f.thumb)}" alt="">` : `<span class="ic">${esc(kind)}</span>`}<span class="nm" title="${esc(f.name)}">${esc(f.name)}</span><span class="d">${size(f.size)}</span><button type="button" data-unattach="${i}" title="Take it off" aria-label="Take ${esc(f.name)} off">×</button></span>`;
    };
    return `<div class="at" aria-label="attached">${S.files.map(one).join("")}</div>`;
  }
  // the paperclip (Feather's, MIT): drawn here, no picture fetched
  const CLIP = '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="M21.44 11.05l-9.19 9.19a6 6 0 0 1-8.49-8.49l9.19-9.19a4 4 0 0 1 5.66 5.66l-9.2 9.19a2 2 0 0 1-2.83-2.83l8.49-8.48" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>';

  // -------------------------------------------------------------------------------------------- acting
  // (0.10.0, dashboard.chat_prompts) "/" and a few letters at the start of an empty box: your prompt library (core/promptlib.py),
  // drawn in its own box so the page isn't redrawn while you type. Enter or Tab puts the prompt in the box to change or
  // send; Esc closes it.
  async function promptPick() {
    const ta = S.body.querySelector(".cp textarea"), box = S.body.querySelector(".cp .pk");
    if (!ta || !box) return;
    const m = /^\/([\w-]*)$/.exec(ta.value);
    if (!m) { box.hidden = true; S.pk = null; return; }
    if (S.prompts === undefined) {
      S.prompts = null;
      try { const r = await S.api("chat/prompts"); S.prompts = (r && r.ok && r.prompts) || []; } catch { S.prompts = []; }
    }
    const want = m[1].toLowerCase(), rows = (S.prompts || []).filter((p) => p.name.includes(want) || p.title.toLowerCase().includes(want)).slice(0, 8);
    if (!rows.length) { box.hidden = true; S.pk = null; return; }
    S.pk = { rows, i: 0 };
    drawPick();
  }
  function drawPick() {
    const box = S.body.querySelector(".cp .pk"); if (!box || !S.pk) return;
    box.innerHTML = S.pk.rows.map((p, i) => `<button type="button" role="option" aria-selected="${i === S.pk.i}" class="${i === S.pk.i ? "on" : ""}" data-prompt="${esc(p.name)}"><b>/${esc(p.name)}</b> <span class="d">${esc(p.description)}</span></button>`).join("");
    box.hidden = false;
  }
  async function usePrompt(name) {
    const ta = S.body.querySelector(".cp textarea"), box = S.body.querySelector(".cp .pk");
    let r; try { r = await S.api(`chat/prompt?name=${encodeURIComponent(name)}`); } catch { r = null; }
    if (box) box.hidden = true; S.pk = null;
    if (!r || !r.ok || !ta) { say((r && r.message) || "Couldn't open that prompt.", true); return; }
    ta.value = r.text; ta.focus(); S.filling = true; // (0.10.1) Tab / Shift+Tab: the next / previous <fill this in>
    const mark = /<[^<>\n]{1,40}>/.exec(r.text); // the first <fill this in>, selected
    if (mark) ta.setSelectionRange(mark.index, mark.index + mark[0].length); else ta.setSelectionRange(r.text.length, r.text.length);
  }
  function nextMark(ta, back) { // (0.10.1, dashboard.chat_prompts) the prompt's next <fill this in>, selected
    const marks = [...ta.value.matchAll(/<[^<>\n]{1,40}>/g)];
    if (!marks.length) { S.filling = false; return false; }
    const at = back ? ta.selectionStart : ta.selectionEnd;
    const m = back ? [...marks].reverse().find((x) => x.index + x[0].length <= at) || marks[marks.length - 1]
      : marks.find((x) => x.index >= at) || marks[0];
    ta.setSelectionRange(m.index, m.index + m[0].length);
    return true;
  }
  function keys(e) {
    if (S.filling && e.key === "Tab" && !S.pk && nextMark(e.target, e.shiftKey)) { e.preventDefault(); return; }
    if (S.pk && ["ArrowDown", "ArrowUp", "Enter", "Tab", "Escape"].includes(e.key)) {
      e.preventDefault();
      const n = S.pk.rows.length;
      if (e.key === "ArrowDown") { S.pk.i = (S.pk.i + 1) % n; drawPick(); }
      else if (e.key === "ArrowUp") { S.pk.i = (S.pk.i + n - 1) % n; drawPick(); }
      else if (e.key === "Escape") { S.body.querySelector(".cp .pk").hidden = true; S.pk = null; }
      else usePrompt(S.pk.rows[S.pk.i].name);
      return;
    }
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); e.target.form.requestSubmit(); }
    else if (e.key === "Escape" && S.reply) { e.preventDefault(); S.reply = null; render(); }
  }
  async function submit(e) {
    e.preventDefault();
    const ta = S.body.querySelector(".cp textarea"); const text = ta.value.trim(); if ((!text && !S.files.length) || S.busy) return;
    S.filling = false;
    S.busy = true; say("Sending…");
    let r;
    try {
      const ids = []; // each attached file goes up first (once: a message that fails keeps them, sent already)
      for (let i = 0; i < S.files.length; i++) ids.push(S.files[i].id || (S.files[i].id = await upload(S.files[i], i + 1, S.files.length)));
      r = await S.api("chat/send", { session: S.sid, text, reply: S.reply || "", ...(ids.length ? { files: ids } : {}) });
    } catch (err) { r = { ok: false, note: (err && err.refused) || "This page lost Kurooto. Is it running?" }; }
    S.busy = false;
    if (!r.ok) { say(r.note || "That didn't go.", true); return; }
    // the box may have been drawn again meanwhile (a live message while files went up): empty the one on the page
    for (const box of [ta, S.body.querySelector(".cp textarea")]) if (box) box.value = "";
    S.reply = null; S.note = ""; S.files = [];
    for (const m of r.said || []) upsert(m);
    render();
  }
  // one attached file, in parts the dashboard takes (chat/upload): its id once the last part is in
  const b64 = (buf) => { const u = new Uint8Array(buf); let s = ""; for (let i = 0; i < u.length; i += 0x8000) s += String.fromCharCode.apply(null, u.subarray(i, i + 0x8000)); return btoa(s); };
  async function upload(f, n, of) {
    const A = S.list.attach, parts = Math.max(1, Math.ceil(f.size / A.part));
    let id = "";
    for (let p = 0; p < parts; p++) {
      say(`Sending ${f.name}${of > 1 ? ` (${n} of ${of})` : ""}${parts > 1 ? `: ${Math.round((p / parts) * 100)}%` : "…"}`);
      const data = b64(await f.file.slice(p * A.part, (p + 1) * A.part).arrayBuffer());
      const r = await S.api("chat/upload", { part: p, parts, size: f.size, name: f.name, data, ...(id ? { id } : {}) });
      if (!r || !r.ok) throw { refused: (r && r.note) || `${f.name} didn't go.` };
      if (r.file) return r.file.id;
      id = r.id;
    }
    throw { refused: `${f.name} didn't go.` };
  }
  // files to attach (pasted, dropped or picked), checked against the limits before anything goes
  function add(list) {
    if (!attachOn() || !list.length || S.busy) return;
    const A = S.list.attach, no = [];
    for (const file of list) {
      const name = file.name || "pasted picture";
      if (S.files.length >= A.count) { no.push(`at most ${A.count} files a message`); break; }
      if (!file.size) { no.push(`${name} is empty`); continue; }
      if (file.size > A.max) { no.push(`${name} is ${size(file.size)}; the chat takes files up to ${size(A.max)}`); continue; }
      const f = { file, name, size: file.size, thumb: "", id: "" };
      S.files.push(f);
      if ((file.type || "").startsWith("image/")) thumb(f);
    }
    render();
    if (no.length) say(`Not attached: ${no.join("; ")}.`, true);
  }
  // a picture's preview: drawn small here (the page may show data: pictures only), never the whole picture
  async function thumb(f) {
    try {
      const bmp = await createImageBitmap(f.file), k = Math.min(1, 80 / Math.max(bmp.width, bmp.height));
      const c = document.createElement("canvas"); c.width = Math.max(1, Math.round(bmp.width * k)); c.height = Math.max(1, Math.round(bmp.height * k));
      c.getContext("2d").drawImage(bmp, 0, 0, c.width, c.height); if (bmp.close) bmp.close();
      f.thumb = c.toDataURL("image/jpeg", 0.8);
      if (S.files.includes(f)) render();
    } catch { /* one this browser can't draw (HEIC): its kind instead */ }
  }
  function picked(e) {
    const t = e.target; if (!t.matches || !t.matches(".cp input.pick")) return;
    const list = [...(t.files || [])]; t.value = ""; add(list);
  }
  // Ctrl+V of a picture (or files copied in a file manager) while the Chat page is open, unless another box has it
  document.addEventListener("paste", (e) => {
    if (!here() || !attachOn()) return;
    const files = [...((e.clipboardData && e.clipboardData.files) || [])]; if (!files.length) return;
    const t = e.target instanceof Element ? e.target : null;
    if (t && !S.body.contains(t) && t.closest("input, textarea, [contenteditable]")) return;
    if (![...e.clipboardData.types].includes("text/plain")) e.preventDefault(); // a copied web page's words still paste
    add(files);
  });
  // files dropped anywhere on the page while the chat is open: attached, never opened by the browser instead
  const dragged = (e) => e.dataTransfer && [...e.dataTransfer.types].includes("Files");
  const dropping = (on) => { const cp = here(); if (cp) cp.classList.toggle("drop", on); };
  document.addEventListener("dragover", (e) => { if (!here() || !attachOn() || !dragged(e)) return; e.preventDefault(); e.dataTransfer.dropEffect = "copy"; dropping(true); });
  document.addEventListener("dragleave", (e) => { if (!e.relatedTarget) dropping(false); });
  document.addEventListener("drop", (e) => {
    if (!here() || !attachOn() || !dragged(e)) return;
    e.preventDefault(); dropping(false);
    add([...e.dataTransfer.files]);
  });

  // (0.10.0) the pickers: which project the next new chat starts in, and which one the open chat works in
  // (0.10.0, dashboard.chat_search) the search box: a quarter of a second after typing stops, the matches replace the
  // list; empty (or Escape) brings the list back. The box keeps its focus and caret across the redraw.
  let findTimer = 0;
  function finding(e) {
    if (!e.target.matches || !e.target.matches(".cp input.fd")) return;
    S.find = e.target.value;
    clearTimeout(findTimer);
    findTimer = setTimeout(async () => {
      const q = S.find.trim();
      if (!q) { S.hits = null; render(); refocus(); return; }
      let r; try { r = await S.api(`chat/search?q=${encodeURIComponent(q)}`); } catch { r = null; }
      if (q !== S.find.trim()) return; // typed on meanwhile
      S.hits = r && r.ok ? r.hits : []; render(); refocus();
    }, 250);
  }
  function refocus() {
    const f = S.body && S.body.querySelector(".cp input.fd");
    if (f) { f.focus({ preventScroll: true }); f.setSelectionRange(f.value.length, f.value.length); f.onkeydown = (k) => { if (k.key === "Escape") { S.find = ""; S.hits = null; render(); } }; }
  }
  function projectPicked(e) {
    const t = e.target; if (!t.matches) return false;
    if (t.matches(".cp select.np")) { S.newProject = t.value; return true; }
    if (t.matches(".cp select.br")) { // (0.10.0) the chat's AI and effort
      const hd = t.closest(".hd"), brain = hd.querySelector("select[data-brain]").value, effort = hd.querySelector("select[data-effort]").value;
      const ms = hd.querySelector("select[data-model]"); // (0.10.1) the model; another AI picked: its own default
      let model = ms && !t.matches("[data-brain]") ? ms.value : "";
      if (model === "\u0000other") { model = (prompt("The model's name (as that AI calls it):") || "").trim(); if (!model) { render(); return true; } }
      S.api("chat/op", { op: "session.brain", session: S.sid, brain, effort, model }).then((r) => { say(r.note || "", !r.ok); if (r.sessions && S.list) S.list.sessions = r.sessions.map((x) => ({ ...((S.list.sessions || []).find((y) => y.id === x.id) || {}), ...x })); render(); });
      return true;
    }
    if (t.matches(".cp select.pj")) {
      S.api("chat/op", { op: "session.project", session: S.sid, project: t.value }).then((r) => { say(r.note || "", !r.ok); if (r.sessions && S.list) S.list.sessions = r.sessions.map((x) => ({ ...((S.list.sessions || []).find((y) => y.id === x.id) || {}), ...x })); render(); });
      return true;
    }
    return false;
  }
  function upsert(m) {
    if (!m || !m.id || (m.session || "main") !== S.sid) return false;
    const i = S.msgs.findIndex((x) => x.id === m.id);
    if (i >= 0) S.msgs[i] = m; else S.msgs.push(m);
    return true;
  }
  async function click(e) {
    const t = e.target.closest("button, a[data-page]"); if (!t || !S.body.contains(t)) return;
    const d = t.dataset;
    if (d.page) { e.preventDefault(); if (S.opts.open) S.opts.open(d.page); return; }
    if (d.showarch) { S.showArchived = !S.showArchived; render(); return; }
    if (d.stopjob) { // (0.10.0) Stop: the request is cancelled, a running AI program with everything it started
      let r; try { r = await S.api("jobs/cancel", { id: d.stopjob }); } catch { r = null; }
      say((r && r.message) || "Couldn't stop it.", !(r && r.ok)); delete S.streams[S.sid]; render();
      return;
    }
    if (d.again) { // (0.10.0) the same message once more; its answer comes in live like any other
      const r = await S.api("chat/op", { op: "msg.again", target: d.again });
      say(r.ok ? "Asking again…" : (r.note || "Couldn't ask again."), !r.ok);
      if (r.ok && r.said && r.said.length) { r.said.forEach(upsert); render(); }
      return;
    }
    if (d.prompt) { usePrompt(d.prompt); return; }
    if (d.callabout) { // (0.10.1) a call about this chat
      let r; try { r = await S.api("chat/call", { session: S.sid }); } catch { r = null; }
      say((r && r.note) || "Couldn't call.", !(r && r.ok)); return;
    }
    if (d.handoff) { // (0.10.0) the chat so far, to an AI program in a terminal tab
      const r = await S.api("chat/handoff", { session: S.sid });
      say((r && r.note) || "Couldn't hand it over.", !(r && r.ok));
      if (r && r.ok) S.opts.openTerm(r.term);
      return;
    }
    if (d.cmpfor !== undefined) { // open or close the AI chooser under that message
      S.cmpFor = d.cmpfor || null; S.cmpPick = S.cmpPick || (S.list.brains || []).slice(0, 2).map((b) => b.id); render(); return;
    }
    if (d.cmpgo) {
      const picked = [...S.body.querySelectorAll(".cmpk input[data-cmpb]:checked")].map((x) => x.dataset.cmpb);
      if (picked.length < 2 || picked.length > 3) { say("Pick two or three AIs.", true); return; }
      S.cmpPick = picked; S.cmpFor = null;
      const r = await S.api("chat/op", { op: "msg.compare", target: d.cmpgo, brains: picked });
      say(r.ok ? `Asking ${picked.length} AIs…` : (r.note || "Couldn't compare."), !r.ok);
      if (r.ok && r.said && r.said.length) r.said.forEach(upsert);
      render(); return;
    }
    if (d.inspect) {
      let r; try { r = await S.api(`chat/inspect?msg=${encodeURIComponent(d.inspect)}`); } catch { r = null; }
      if (!r || !r.ok) { say((r && r.message) || "Couldn't find what was sent.", true); return; }
      S.inspect = r; S.art = null; render(); return;
    }
    if (d.closeins) { S.inspect = null; render(); return; }
    if (d.forgetitem && S.inspect) { // (0.10.0) a remembered item, forgotten so no request gets it again
      let r; try { r = await S.api("jobs/forget", { id: S.inspect.id, item: d.forgetitem }); } catch { r = null; }
      say((r && r.message) || "Couldn't forget it.", !(r && r.ok));
      if (r && r.ok) { S.inspect.items = S.inspect.items.filter((i) => String(i.id) !== d.forgetitem); render(); }
      return;
    }
    if (d.editagain) { // (0.10.0) change your message, then ask it again
      const m = S.msgs.find((x) => x.id === d.editagain);
      const v = prompt("Change your message:", (m && m.text) || ""); if (!v || !v.trim() || (m && v.trim() === m.text)) return;
      const r = await S.api("chat/op", { op: "msg.edit", target: d.editagain, text: v.trim(), again: true });
      say(r.ok ? "Changed; asking again…" : (r.note || "Couldn't change it."), !r.ok);
      if (r.ok && r.said && r.said.length) { r.said.forEach(upsert); render(); }
      return;
    }
    if (d.branch) { // (0.10.0) a new chat with this one up to that message
      const sid = newId(), r = await S.api("chat/op", { op: "session.branch", target: d.branch, session: sid });
      say(r.ok ? "Branched into a new chat." : (r.note || "Couldn't branch."), !r.ok);
      if (r.ok) { await load(false); await openThread(sid); render(); }
      return;
    }
    if (d.hit) { // (0.10.0) a search match: its chat opens at that message
      S.flash = d.mid || ""; S.hits = null; S.find = "";
      await openThread(d.hit);
      const el = S.body.querySelector(`.cp .m[data-id="${CSS.escape(S.flash)}"]`); if (el) el.scrollIntoView({ block: "center" });
      setTimeout(() => { S.flash = ""; const x = S.body.querySelector(".cp .m.flash"); if (x) x.classList.remove("flash"); }, 2500);
      return;
    }
    if (d.export) { // (0.10.0) the chat as a Markdown file, made on the computer and downloaded here
      let r; try { r = await S.api(`chat/export?session=${encodeURIComponent(S.sid)}`); } catch { r = null; }
      if (!r || !r.ok) { say((r && r.note) || "Couldn't export this chat.", true); return; }
      const a = document.createElement("a"); a.href = `data:text/markdown;charset=utf-8,${encodeURIComponent(r.text)}`; a.download = r.name; // data:, as the page's CSP allows
      document.body.appendChild(a); a.click(); a.remove();
      return;
    }
    if (d.keep) { // (0.10.1) the chat's Markdown, kept in your files
      let r; try { r = await S.api("chat/keep", { session: S.sid }); } catch { r = null; }
      say((r && r.note) || "Couldn't keep it.", !(r && r.ok)); return;
    }
    if (d.print) { // (0.10.1) a print view, formatted as here (maths too), for the browser's Print or Save as PDF
      const s = session(), title = (s && s.title) || "Chat";
      const body = S.msgs.filter((m) => !m.deleted).map((m) => {
        const you = m.from === "you", who = you ? "You" : S.list.name;
        const text = !you && mdOn() ? md(m.text || "") : rich(m.text || "");
        return `<section class="${you ? "y" : "k"}"><h4>${esc(who)} <small>${esc(dayOf(m.at || 0))} ${esc(hhmm(m.at || 0))}</small></h4><div class="tx">${text}</div></section>`;
      }).join("");
      const w = window.open("", "_blank");
      if (!w) { say("The browser blocked the print view; allow pop-ups for this page.", true); return; }
      w.document.write(`<!doctype html><html><head><meta charset="utf-8"><title>${esc(title)}</title><link rel="stylesheet" href="${location.origin}/static/vendor/katex/katex.min.css"><style>body{font:14px/1.5 system-ui,sans-serif;max-width:46em;margin:2em auto;color:#111}h1{font-size:1.4em}section{border-top:1px solid #ddd;padding:.4em 0}section.y{background:#f6f6f6;padding-left:.6em}h4{margin:.2em 0;font-size:.95em}small{color:#777;font-weight:normal}pre{background:#f3f3f3;padding:.5em;white-space:pre-wrap}.cbh button,.cbh [data-art]{display:none}table{border-collapse:collapse}td,th{border:1px solid #ccc;padding:2px 6px}</style></head><body><h1>${esc(title)}</h1>${body}</body></html>`);
      w.document.close();
      setTimeout(() => { try { w.focus(); w.print(); } catch { /* the view stays open to print by hand */ } }, 600);
      return;
    }
    if (d.arch) { const s = session(); const r = await S.api("chat/op", { op: "session.archive", session: S.sid, on: !(s && s.archived) }); say(r.note || "", !r.ok); if (r.sessions && S.list) S.list.sessions = r.sessions.map((x) => ({ ...((S.list.sessions || []).find((y) => y.id === x.id) || {}), ...x })); render(); return; }
    if (d.art) { // (0.10.0) a code block opened as an artifact beside the chat
      const cb = t.closest(".cb"); if (!cb) return;
      openArt((cb.querySelector(".cbh > span").textContent || "code").trim().toLowerCase(), cb.querySelector("pre").textContent);
      return;
    }
    if (d.closeart) { S.art = null; render(); return; }
    if (d.artv && S.art) { S.art.i = Math.max(0, Math.min(S.art.list.length - 1, S.art.i + Number(d.artv))); render(); return; }
    if (d.artview && S.art) { S.art.view = d.artview; render(); return; }
    if (d.artkeep && S.art) { // (0.10.1) your edit, as a new version (on this page until it's saved or sent)
      const ta = S.body.querySelector(".cp .art textarea.arte"); if (!ta) return;
      if (ta.value === S.art.list[S.art.i].code) { say("Nothing changed."); return; }
      S.art.list.push({ code: ta.value, at: Date.now() / 1000, mine: true }); S.art.i = S.art.list.length - 1; S.art.view = "code";
      say("Kept as a new version: save, download or send it from here."); render(); return;
    }
    if (d.artask && S.art) { // (0.10.1) your edit, in the message box for the AI to work from
      const ta = S.body.querySelector(".cp .art textarea.arte"), box = S.body.querySelector(".cp .in textarea");
      if (!ta || !box) return;
      box.value = `Here's the ${S.art.lang} as I've changed it. \n\n\`\`\`${S.art.lang}\n${ta.value.replace(/\n$/, "")}\n\`\`\`\n`;
      box.focus(); box.setSelectionRange(box.value.indexOf("\n\n"), box.value.indexOf("\n\n"));
      say("It's in the message box: say what you want next, then send."); return;
    }
    if ((d.artsave || d.artpdf) && S.art) { // (0.10.0) kept in your files, or a LaTeX artifact made into a PDF
      t.disabled = true; say(d.artpdf ? "Making the PDF…" : "Saving…");
      let r; try { r = await S.api("chat/artifact", { action: d.artpdf ? "pdf" : "save", lang: S.art.lang, code: S.art.list[S.art.i].code }); } catch { r = null; }
      t.disabled = false; say((r && r.note) || "That didn't work.", !(r && r.ok));
      return;
    }
    if (d.artcopy && S.art) {
      try { await navigator.clipboard.writeText(S.art.list[S.art.i].code); say("Copied."); } catch { say("Couldn't copy: the browser refused the clipboard.", true); }
      return;
    }
    if (d.copy) { // (0.10.0) a code block's Copy
      const code = t.closest(".cb") && t.closest(".cb").querySelector("pre");
      try { await navigator.clipboard.writeText(code ? code.textContent : ""); t.textContent = "copied"; setTimeout(() => { t.textContent = "copy"; }, 1500); } catch { say("Couldn't copy: the browser refused the clipboard.", true); }
      return;
    }
    if (d.s) { if (d.s !== S.sid) { S.note = ""; await openThread(d.s); } return; }
    if (d.reply) { S.reply = d.reply; render(); return; }
    if (d.noreply) { S.reply = null; render(); return; }
    if (d.clip) { const inp = S.body.querySelector(".cp input.pick"); if (inp) inp.click(); return; }
    if (d.unattach) { if (!S.busy) { S.files.splice(Number(d.unattach), 1); render(); } return; }
    if (d.btn) { t.disabled = true; const r = await S.api("chat/button", { msg: d.btn, n: Number(d.n) }); say(r.note || (r.ok ? "" : "That button is out of date."), !r.ok); return; }
    if (d.ans || d.wbtn || d.dismiss) {
      const item = d.ans || d.wbtn || d.dismiss;
      const body = d.ans ? { item, answer: d.v } : d.wbtn ? { item, button: Number(d.n) } : { item, dismiss: true };
      t.disabled = true; const r = await S.api("chat/answer", body); say(r.note || "", !r.ok); load(false); return;
    }
    if (d.wreply) {
      const text = prompt("Your answer:"); if (!text || !text.trim()) return;
      const r = await S.api("chat/answer", { item: d.wreply, answer: text.trim() }); say(r.note || "", !r.ok); load(false); return;
    }
    if (d.new) {
      const sid = newId(), r = await S.api("chat/op", { op: "session.new", session: sid, ...(S.newProject ? { project: S.newProject } : {}) });
      if (!r.ok) { say(r.note || "No new chat.", true); return; }
      S.list.sessions = r.sessions || S.list.sessions; await openThread(sid); S.body.querySelector(".cp textarea").focus(); return;
    }
    if (d.rename) { const s = session(), v = prompt("Name this chat:", (s && s.title) || ""); if (!v || !v.trim()) return; const r = await S.api("chat/op", { op: "session.rename", session: S.sid, title: v.trim() }); say(r.note || "", !r.ok); return; }
    if (d.pin) { const s = session(); const r = await S.api("chat/op", { op: "session.pin", session: S.sid, on: !(s && s.pinned) }); say(r.note || "", !r.ok); return; }
    if (d.del) {
      const s = session(); if (!confirm(`Delete the chat "${(s && s.title) || "New chat"}"? It goes from your phones too, with its messages and the AI's memory of it.`)) return;
      const r = await S.api("chat/op", { op: "session.delete", session: S.sid }); if (!r.ok) { say(r.note || "", true); return; }
      S.sid = "main"; await load(true);
    }
  }

  // ---------------------------------------------------------------------------------------------- live
  // {t: "chat", kind: "msg"} adds or changes a message (the open chat shows it now; the list follows), "sessions" and
  // "waiting" ask for the list again, "status" is a chat's "working"/"idle"
  function live(m) {
    if (!here()) return;
    if (m.kind === "stream") { // (0.10.0, dashboard.chat_stream) the answer so far: one bubble, redrawn in place
      S.streams[m.session] = m.text || "";
      if (m.session !== S.sid) return;
      const el = S.body.querySelector(".cp .log .m.streaming .tx");
      if (el) { el.innerHTML = mdOn() ? md(m.text || "") : rich(m.text || ""); const log = S.body.querySelector(".cp .log"); if (log.scrollHeight - log.scrollTop - log.clientHeight < 80) log.scrollTop = log.scrollHeight; }
      else render();
      return;
    }
    if (m.kind === "msg" && m.msg) {
      if (m.msg.from !== "you") delete S.streams[m.msg.session || "main"];
      if (upsert(m.msg)) { render(); markRead(); }
      soon();
    } else if (m.kind === "status" && S.list) {
      const w = new Set(S.list.working || []);
      if (m.state === "working") { w.add(m.session); if (m.job) S.jobs[m.session] = m.job; } else { w.delete(m.session); delete S.jobs[m.session]; delete S.streams[m.session]; }
      S.list.working = [...w]; render();
    } else soon();
  }
  function soon() {
    clearTimeout(S.timer);
    S.timer = setTimeout(async () => {
      if (!here()) return;
      const had = S.sid; await load(false);
      if (S.sid !== had) { await openThread(S.sid, false); render(); } // the open chat was deleted somewhere else
    }, 300);
  }

  window.CHATPAGE = { mount, live };
})();
