// The Projects page (0.10.0, projects.chat.on; web/projects_api.py, core/projectspace.py): each project's own context,
// the same as /project in a chat. Its instructions (saved to instructions.md in your notes), its files (drop them on
// the page: a text file goes into your notes, the rest stays in the files folder on this computer), folders linked to
// it and read in place, what was kept for it (edit or forget a line), its chats with a "New chat here" button, and its
// two switches (also get everything Kurooto tells your AI; the AI may keep lines by itself). Removing a file or a
// project asks first, goes to a trash for 30 days and offers Undo. A file goes up in parts through the Chat page's
// upload (chat/upload), then projects/file/add files it. Loaded on demand by home.js (renderProjects), which calls
// PROJECTSPAGE.mount(body, api, opts). Nothing here is fetched from the internet.
"use strict";
(function () {
  const S = { body: null, api: null, opts: {}, list: null, slug: "", one: null, note: "", bad: false, busy: false };
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  // (0.10.1) The look, shared with the Chat page: Figtree, roomy, tonal cards instead of lines, a project as a home.
  const CSS = `.pp{--cf:"Figtree",var(--ui,system-ui),sans-serif;--tone:color-mix(in srgb,var(--fg) 4%,var(--bg));--tone2:color-mix(in srgb,var(--fg) 7%,var(--bg));--hov:color-mix(in srgb,var(--fg) 7%,transparent);--soft:color-mix(in srgb,var(--fg) 62%,var(--bg));--edge:color-mix(in srgb,var(--fg) 9%,transparent);
    display:grid;grid-template-columns:minmax(220px,272px) minmax(0,1fr);gap:16px;min-height:460px;font-family:var(--cf);font-size:15px;line-height:1.55;color:var(--fg)}
  body[data-design] .pp,body[data-design] .pp *{font-variant-numeric:normal!important}
  .pp button,.pp input,.pp textarea{font-family:var(--cf)}
  .pp .ic{width:18px;height:18px;flex:none;fill:none;stroke:currentColor;stroke-width:1.75;stroke-linecap:round;stroke-linejoin:round}
  .pp :focus-visible{outline:2px solid color-mix(in srgb,var(--accent-text) 80%,transparent);outline-offset:2px}
  .pp .ls{display:flex;flex-direction:column;gap:2px;background:var(--tone);border-radius:20px;padding:12px 10px;align-self:start;position:sticky;top:0}
  .pp .ls form{display:flex;align-items:center;gap:8px;padding:4px 4px 4px 12px;margin-bottom:8px;border-radius:14px;background:var(--tone2)}
  .pp .ls form .ic{color:var(--soft)}
  .pp .ls input{flex:1;min-width:0;margin:0;padding:7px 0;border:0;outline:0;background:none;color:var(--fg);font-size:14.5px}.pp .ls input::placeholder{color:var(--soft)}
  .pp .ls form button{padding:6px 12px;border:0;border-radius:10px;background:var(--accent);color:var(--accent-contrast);font-size:13px;font-weight:600;cursor:pointer}
  .pp .ls .lbl{font-size:12px;font-weight:600;color:var(--soft);padding:8px 12px 4px}
  .pp .ls button.s{display:flex;align-items:center;gap:10px;text-align:left;width:100%;padding:9px 12px;border:0;background:none;color:inherit;border-radius:12px;cursor:pointer;transition:background-color .15s}
  .pp .ls button.s:hover{background:var(--hov)}.pp .ls button.s.on{background:var(--tone2)}
  .pp .ls .fo{color:var(--accent-text)}.pp .ls .tx{display:flex;flex-direction:column;min-width:0}
  .pp .ls .nm{font-weight:500;font-size:14.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.pp .ls .ln{color:var(--soft);font-size:12.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .pp .dt{min-width:0;max-width:62rem;margin:0 auto;padding:6px 8px 40px}
  .pp .hero{display:flex;flex-direction:column;gap:10px;padding:18px 4px 22px}
  .pp .hero h2{color:var(--fg);margin:0;font-size:clamp(26px,2.6vw,32px);font-weight:650;letter-spacing:-.02em;text-transform:none;font-family:var(--cf)}
  .pp .facts{display:flex;flex-wrap:wrap;gap:8px}.pp .facts span{font-size:12.5px;color:var(--soft);background:var(--tone);border-radius:999px;padding:4px 11px}
  .pp .start{display:flex;align-items:center;gap:12px;width:100%;margin-top:8px;padding:16px 20px;border:1px solid var(--edge);border-radius:22px;background:var(--panel);color:var(--soft);font-size:16px;text-align:left;cursor:pointer;box-shadow:0 18px 40px -26px rgba(0,0,0,.7);transition:border-color .2s,color .2s}
  .pp .start:hover{border-color:color-mix(in srgb,var(--accent-text) 40%,transparent);color:var(--fg)}
  .pp .start .plus{display:inline-grid;place-items:center;width:34px;height:34px;border-radius:50%;background:var(--accent);color:var(--accent-contrast)}
  .pp .pgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,360px),1fr));gap:14px;align-items:start}
  .pp .pcard{background:var(--tone);border-radius:22px;padding:18px 20px}
  .pp .pcard.wide{grid-column:1/-1}
  .pp .ch{display:flex;align-items:center;gap:10px;margin:0 0 4px}.pp .ch .ic{color:var(--accent-text)}
  .pp .pcard h3{color:var(--fg);margin:0;font-size:15.5px;font-weight:600;text-transform:none;letter-spacing:0;font-family:var(--cf)}
  .pp .pcard .help{margin:0 0 12px;color:var(--soft);font-size:13.5px}.pp .pcard .help code{font-family:var(--code,var(--mono));font-size:12px}
  .pp .pcard .help.pre{white-space:pre-line}.pp .ls .all{margin:10px 8px 4px;align-self:flex-start}
  .pp .d{color:var(--soft)}
  .pp textarea.ins{display:block;width:100%;box-sizing:border-box;min-height:10em;margin:0;padding:12px 14px;border:0;border-radius:14px;background:var(--panel);color:var(--fg);font-size:15px;line-height:1.6;resize:vertical;outline:0}
  .pp textarea.ins:focus{box-shadow:0 0 0 2px color-mix(in srgb,var(--accent-text) 35%,transparent)}
  .pp .prow{display:flex;gap:12px;align-items:center;padding:10px 4px;border-radius:12px}.pp .prow+.row{border-top:1px solid var(--edge)}
  .pp .prow .t{flex:1;min-width:0;overflow-wrap:anywhere}.pp .prow .t b{font-weight:500}.pp .prow .t .d{font-size:12.5px}
  .pp .prow .ico{display:inline-grid;place-items:center;width:34px;height:34px;flex:none;border-radius:10px;background:var(--panel);color:var(--soft)}
  .pp .prow a{color:var(--fg);text-decoration:none;font-weight:500}.pp .prow a:hover{text-decoration:underline;text-underline-offset:3px}
  .pp .pill,.pp .prow button{padding:6px 12px;border:0;border-radius:999px;background:var(--tone2);color:var(--fg);font-size:12.5px;cursor:pointer;white-space:nowrap;transition:background-color .15s}
  .pp .pill:hover,.pp .prow button:hover{background:color-mix(in srgb,var(--fg) 12%,var(--bg))}
  .pp .pill.primary{background:var(--accent);color:var(--accent-contrast);font-weight:600;padding:8px 16px;font-size:13.5px}
  .pp .acts{display:flex;justify-content:flex-end;margin-top:10px}
  .pp .drop{display:flex;flex-direction:column;align-items:center;gap:6px;margin:12px 0 2px;padding:18px;border:1.5px dashed color-mix(in srgb,var(--fg) 18%,transparent);border-radius:16px;text-align:center;color:var(--soft);font-size:13.5px;cursor:pointer;transition:border-color .15s,background-color .15s}
  .pp .drop:hover,.pp .drop.over{border-color:var(--accent-text);background:var(--hov);color:var(--fg)}.pp input.pick{display:none}
  .pp .add{display:flex;align-items:center;gap:8px;margin-top:12px;padding:4px 4px 4px 14px;border-radius:14px;background:var(--panel)}
  .pp .add input{flex:1;min-width:0;margin:0;padding:8px 0;border:0;outline:0;background:none;color:var(--fg);font-size:14px}.pp .add input::placeholder{color:var(--soft)}
  .pp label.sw{display:flex;gap:14px;align-items:flex-start;padding:10px 4px;cursor:pointer}.pp label.sw+label.sw{border-top:1px solid var(--edge)}
  .pp label.sw input{appearance:none;-webkit-appearance:none;flex:none;width:38px;height:22px;margin:1px 0 0;border-radius:999px;background:var(--tone2);position:relative;cursor:pointer;transition:background-color .2s}
  .pp label.sw input::after{content:"";position:absolute;top:3px;left:3px;width:16px;height:16px;border-radius:50%;background:var(--fg);transition:transform .2s cubic-bezier(.23,1,.32,1)}
  .pp label.sw input:checked{background:var(--accent)}.pp label.sw input:checked::after{transform:translateX(16px);background:var(--accent-contrast)}
  .pp label.sw input:disabled{opacity:.4}
  .pp .undo{margin:6px 0;font-size:13px}.pp .undo button{margin-left:6px}
  .pp .gone{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-top:22px;padding:14px 20px;border-radius:18px;border:1px solid var(--edge);font-size:13.5px;color:var(--soft)}
  .pp .gone button{border:0;background:none;color:var(--bad);font-size:13.5px;cursor:pointer;padding:6px 10px;border-radius:10px}.pp .gone button:hover{background:color-mix(in srgb,var(--bad) 12%,transparent)}
  .pp .say{min-height:1.4em;font-size:13px;color:var(--soft);text-align:center;padding:8px 0}.pp .say.bad{color:var(--bad)}
  .pp .none{padding:40px 8px;text-align:center}.pp .none h2{color:var(--fg);margin:0 0 8px;font-size:26px;font-weight:600;text-transform:none;font-family:var(--cf)}.pp .none p{color:var(--soft);margin:0}
  @media (prefers-reduced-motion:reduce){.pp *{transition:none!important}}
  @media (max-width:760px){.pp{grid-template-columns:1fr}.pp .ls{position:static}.pp .gone{flex-direction:column;align-items:flex-start}}`;
  const ICONS = {
    folder: '<path d="M3.5 7.5A2 2 0 0 1 5.5 5.5h4l2 2.2h7a2 2 0 0 1 2 2v7.8a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z"/>',
    plus: '<path d="M12 5v14M5 12h14"/>', chat: '<path d="M5 18.5V7a2.5 2.5 0 0 1 2.5-2.5h9A2.5 2.5 0 0 1 19 7v6a2.5 2.5 0 0 1-2.5 2.5H9z"/>',
    note: '<path d="M7 3.5h7.5L19 8v12.5H7A2 2 0 0 1 5 18.5V5.5a2 2 0 0 1 2-2zM14.5 3.5V8H19M9 12.5h6M9 16h4"/>',
    file: '<path d="M13.5 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8.5z"/><path d="M13.5 3v5.5H19"/>',
    up: '<path d="M12 16V4M7 8.5 12 4l5 4.5M5 20h14"/>', link: '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
    mem: '<path d="M12 4.5a4 4 0 0 0-4 4 3.5 3.5 0 0 0-2 6.3A3.5 3.5 0 0 0 12 19.5a3.5 3.5 0 0 0 6-4.7 3.5 3.5 0 0 0-2-6.3 4 4 0 0 0-4-4zM12 4.5v15"/>',
    sw: '<path d="M4 8h10M18 8h2M4 16h2M10 16h10"/><circle cx="16" cy="8" r="2"/><circle cx="8" cy="16" r="2"/>',
  };
  const icon = (n) => `<svg class="ic" viewBox="0 0 24 24" aria-hidden="true">${ICONS[n] || ""}</svg>`;
  const size = (n) => (n >= 1048576 ? `${(n / 1048576).toFixed(1)} MB` : n >= 1024 ? `${Math.round(n / 1024)} KB` : `${n || 0} B`);
  const ago = (t) => { const d = Math.max(0, Date.now() / 1000 - t); return d < 3600 ? `${Math.round(d / 60)} min ago` : d < 86400 ? `${Math.round(d / 3600)} h ago` : `${Math.round(d / 86400)} d ago`; };
  const say = (text, bad) => { S.note = text || ""; S.bad = !!bad; const el = S.body && S.body.querySelector(".pp .say"); if (el) { el.textContent = S.note; el.classList.toggle("bad", S.bad); } };
  const here = () => S.body && S.body.isConnected && S.body.querySelector(".pp");

  function mount(body, api, opts) {
    S.body = body; S.api = api; S.opts = opts || {}; S.note = "";
    try { S.slug = localStorage.getItem("kurooto.projects.open") || ""; } catch { S.slug = ""; }
    if (!document.getElementById("projects-css")) { const st = document.createElement("style"); st.id = "projects-css"; st.textContent = CSS; document.head.appendChild(st); }
    body.onclick = click; body.onsubmit = submit; body.onchange = changed;
    body.innerHTML = '<p class="d">Loading the projects…</p>';
    load();
  }
  async function load(keep) {
    let r; try { r = await S.api("projects"); } catch { if (S.body) S.body.innerHTML = '<p class="d">The Projects page could not load.</p>'; return; }
    if (!S.body || !S.body.isConnected) return;
    if (!r || r.on === false) { S.list = null; S.body.innerHTML = `<p class="d">${esc((r && r.note) || "Projects are off (Settings: projects.chat.on).")}</p>`; return; }
    S.list = r;
    if (!r.projects.some((p) => p.slug === S.slug)) S.slug = r.projects.length ? r.projects[0].slug : "";
    S.one = null;
    if (S.slug) await loadOne();
    render();
    if (keep) say(S.note, S.bad);
  }
  async function loadOne() {
    try { const r = await S.api(`projects/one?project=${encodeURIComponent(S.slug)}`); S.one = r && r.ok ? r.project : null; } catch { S.one = null; }
  }
  async function open(slug) {
    S.slug = slug; S.note = ""; S.tnote = null;
    try { localStorage.setItem("kurooto.projects.open", slug); } catch { /* fine */ }
    await loadOne(); render();
  }

  function listHtml() {
    const rows = S.list.projects.map((p) => {
      const bits = [p.threads ? "threads" : "", p.instructions ? "instructions" : "", p.files ? `${p.files} file${p.files === 1 ? "" : "s"}` : "", p.memory ? `${p.memory} kept` : ""].filter(Boolean).join(" · ");
      return `<button class="s${p.slug === S.slug ? " on" : ""}" data-open="${esc(p.slug)}"><span class="fo">${icon("folder")}</span><span class="tx"><span class="nm">${esc(p.title)}</span><span class="ln">${esc(bits || (p.folder ? "repository" : "empty"))}</span></span></button>`;
    }).join("");
    return `<nav class="ls" aria-label="projects"><form data-new="1">${icon("plus")}<input name="name" placeholder="New project" maxlength="60" aria-label="New project's name" autocomplete="off"><button type="submit">Make</button></form>${rows ? `<div class="lbl">Projects</div>${rows}` : '<p class="d" style="padding:8px 12px">No projects yet.</p>'}${(S.list.threads || {}).left > 1 ? `<button class="pill all" data-th-all="1" title="Each gets a main chat; its chats become threads">Convert all ${S.list.threads.left} to threads</button>` : ""}</nav>`;
  }
  function detailHtml() {
    const p = S.one;
    if (!p) return `<div class="dt"><div class="none"><h2>${S.list.projects.length ? "Pick a project" : "Your first project"}</h2><p>A project is a place with its own instructions, files and memory, and its own chats. Name one on the left to start.</p></div></div>`;
    const a = S.list.attach || {};
    const files = p.files.map((f) => `<div class="prow"><span class="ico">${icon(f.where === "notes" ? "note" : "file")}</span><span class="t"><b>${esc(f.name)}</b><br><span class="d">${size(f.size)} · ${f.where === "notes" ? "in your notes" : "files folder, this computer only"}${f.pinned ? " · pinned" : ""}${f.sensitive ? " · looks sensitive: not in the AI's request by itself" : ""}${f.summary ? ` · ${esc(f.summary)}` : ""}</span></span><button data-pin="${esc(f.name)}" data-on="${f.pinned ? "" : "1"}">${f.pinned ? "Unpin" : "Pin"}</button><button data-rm="${esc(f.name)}">Remove</button></div>`).join("");
    const links = p.links.map((l) => `<div class="prow"><span class="ico">${icon("folder")}</span><span class="t"><b>${esc(l.label)}/</b><br><span class="d">${esc(l.path)} · read in place, never copied</span></span><button data-unlink="${esc(l.path)}">Unlink</button></div>`).join("");
    const mem = p.memory_on ? (p.locked ? '<p class="d">Its key can\'t be read yet (a keychain still locked).</p>' : p.memory.map((m) => `<div class="prow"><span class="t">${esc(m.text)}<br><span class="d">${m.via === "you" ? "you added it" : "kept by the AI"}, ${ago(m.at)}</span></span><button data-medit="${m.id}">Edit</button><button data-mforget="${m.id}">Forget</button></div>`).join("") || '<p class="d">Nothing kept yet. Lines kept here go with every request in this project.</p>') : '<p class="d">Project memory is off (Settings: projects.memory.on).</p>';
    const chats = p.chats.map((c) => `<div class="prow"><span class="ico">${icon("chat")}</span><span class="t"><a href="#" data-chat="${esc(c.id)}">${esc(c.title)}</a><br><span class="d">${ago(c.updated)}</span></span></div>`).join("");
    const trash = p.trash.map((t) => `<div class="undo d">${esc(t.name)} was removed. <button class="pill" data-restore="${esc(t.id)}">Put it back</button></div>`).join("");
    const facts = [p.folder ? `repository: ${p.folder}` : "", `${p.files.length} file${p.files.length === 1 ? "" : "s"}`, p.memory_on && !p.locked ? `${p.memory.length} kept` : "", (p.threads || {}).on ? "" : `${p.chats.length} chat${p.chats.length === 1 ? "" : "s"}`].filter(Boolean);
    const card = (cls, ic, title, help, body) => `<div class="pcard${cls ? ` ${cls}` : ""}" role="group" aria-label="${title}"><div class="ch">${icon(ic)}<h3>${title}</h3></div>${help ? `<p class="help">${help}</p>` : ""}${body}</div>`;
    // (0.13.0) with threads: a main chat that answers or passes work on, and the overview; without: what converting does
    const T = p.threads || {}, th = S.list.threads || {};
    const threads = !th.on ? "" : T.on
      ? card("wide", "sw", "Threads", "Write in the main chat: it answers, passes things to a thread, or starts new ones and brings back what they came to.", `${window.THREADS.panel(T, { wide: true, ...(S.tnote || {}) })}<div class="acts"><button class="pill" data-th="back">Back to plain chats</button></div>`)
      : card("wide", "sw", "Threads", "", `<p class="help pre">${esc(T.preview || "")}</p><div class="acts"><button class="pill primary" data-th="convert">Convert this project</button></div>`);
    const main = T.on ? `<button class="start" data-th-main="1"><span class="plus">${icon("chat")}</span>Open the main chat</button>` : "";
    return `<div class="dt"><div class="hero"><h2>${esc(p.title)}</h2><div class="facts">${facts.map((f) => `<span>${esc(f)}</span>`).join("")}</div>
      ${main || (S.list.chats ? `<button class="start" data-chat-new="1"><span class="plus">${icon("plus")}</span>New chat in ${esc(p.title)}</button>` : '<p class="d">Chats in a project are the phone app\'s chats: turn on Phone calls to use them here.</p>')}</div>
      <div class="pgrid">
      ${threads}
      ${T.on ? "" : card("wide", "chat", "Chats", "", chats || '<p class="d">No chat in this project yet.</p>')}
      ${card("", "note", "Instructions", `Its system prompt, kept in <code>${esc(p.instructions_file)}</code> in your notes. The first ${p.instructions_cap.toLocaleString()} characters go with every request here.`, `<textarea class="ins" aria-label="Instructions" placeholder="e.g. Answer in LaTeX. Cite from refs.bib. Be terse.">${esc(p.instructions)}</textarea><div class="acts"><button class="pill primary" data-save="1">Save instructions</button></div>`)}
      ${card("", "file", "Files", "Text files go into your notes; PDFs and big files stay in your files folder, on this computer.", `${files}${trash}${a.on ? `<div class="drop" data-drop="1" tabindex="0" role="button">${icon("up")}<span>Drop files here, or click to pick</span></div><input type="file" class="pick" multiple hidden>` : '<p class="d">Attaching files on the dashboard is off (Settings: dashboard.chat_attach).</p>'}`)}
      ${card("", "mem", "Memory", "What was kept for this project: never in your notes, never synced.", `${mem}${p.memory_on ? '<form class="add" data-madd="1"><input name="text" placeholder="Add a line for this project" maxlength="300" aria-label="A line to keep"><button class="pill" type="submit">Keep</button></form>' : ""}`)}
      ${card("", "link", "Linked folders", "Folders read in place, e.g. a course's sources.", `${links || '<p class="d">None linked yet.</p>'}<form class="add" data-link="1"><input name="path" placeholder="A folder, e.g. sources/bayesian-statistics" aria-label="Folder to link"><button class="pill" type="submit">Link</button></form>`)}
      ${card("wide", "sw", "How its chats work", "", `<label class="sw"><input type="checkbox" data-set="inherit_global"${p.settings.inherit_global ? " checked" : ""}><span>Also give its chats everything Kurooto tells your AI (your profile, how you like to be helped, what it remembers). <span class="d">Off: only its own instructions, memory and files.</span></span></label>
      <label class="sw"><input type="checkbox" data-set="memory_auto"${p.settings.memory_auto ? " checked" : ""}${p.memory_on ? "" : " disabled"}><span>The AI may keep lines for this project by itself. <span class="d">Each is shown under its reply, with Undo; never health, money or passwords.</span></span></label>`)}
      </div>
      <div class="gone"><span>Removing it sends its files in the files folder to a trash for 30 days and forgets its memory; your notes stay as they are.</span><button data-del="1">Remove this project…</button></div></div>`;
  }
  function render() {
    if (!S.body || !S.body.isConnected || !S.list) return;
    const ta = S.body.querySelector(".pp textarea.ins"), draft = ta ? ta.value : null, scroll = S.body.scrollTop, tk = window.THREADS ? window.THREADS.keep(S.body) : null;
    S.body.innerHTML = `<div class="pp">${listHtml()}<div>${detailHtml()}<div class="say" aria-live="polite"></div></div></div>`;
    if (tk) window.THREADS.restore(S.body, tk);
    const nt = S.body.querySelector(".pp textarea.ins");
    if (nt && draft !== null && S.one && draft !== S.one.instructions) nt.value = draft;
    S.body.scrollTop = scroll; say(S.note, S.bad);
  }

  // ------------------------------------------------------------------------------------------------ acting
  async function call(path, body, ok) {
    let r; try { r = await S.api(path, { project: S.slug, ...body }); } catch { r = { ok: false, note: "Kurooto didn't answer. Is it running?" }; }
    S.note = r.note || ""; S.bad = r.ok === false;
    if (r.ok !== false && ok) ok(r);
    await loadOne(); render();
    return r;
  }
  const goChat = (sid) => { try { localStorage.setItem("kurooto.chat.session", sid); } catch { /* fine */ } if (S.opts.open) S.opts.open("chat"); };
  const tctx = () => ({ api: S.api, slug: S.slug, open: goChat, got: (r) => { S.tnote = { note: r.note || "", bad: r.ok === false }; if (r.page && S.one) S.one.threads = r.page; render(); } }); // (0.13.0) threads.js
  async function submit(e) {
    e.preventDefault();
    if (e.target.dataset.tvForm) { await window.THREADS.submit(e.target, tctx()); return; }
    const f = e.target, d = new FormData(f);
    if (f.dataset.new) {
      const name = String(d.get("name") || "").trim(); if (!name) return;
      const r = await S.api("projects/new", { name }); S.note = r.note || ""; S.bad = r.ok === false;
      if (r.project) { S.slug = r.project; try { localStorage.setItem("kurooto.projects.open", S.slug); } catch { /* fine */ } }
      await load(true); return;
    }
    if (f.dataset.link) { const path = String(d.get("path") || "").trim(); if (path) await call("projects/link", { path }); return; }
    if (f.dataset.madd) { const text = String(d.get("text") || "").trim(); if (text) await call("projects/memory/add", { text }); }
  }
  async function click(e) {
    const t = e.target.closest("button, a[data-chat], [data-drop]"); if (!t || !S.body.contains(t)) return;
    const d = t.dataset;
    if (d.tv || d.tvGo) { await window.THREADS.click(t, tctx()); return; }
    if (d.th) { // into threads, or back: nothing is moved or deleted either way
      t.disabled = true; const r = await S.api("projects/threads", { act: d.th, project: S.slug }).catch(() => ({ ok: false, note: "Kurooto didn't answer. Is it running?" }));
      S.tnote = null; S.note = r.note || ""; S.bad = r.ok === false; await load(true); return;
    }
    if (d.thMain) { const r = await S.api("projects/threads", { act: "main", project: S.slug }); if (r.session) goChat(r.session); else say(r.note || "It can't be opened right now.", true); return; }
    if (d.thAll) {
      if (!confirm("Give every project a main chat, with its chats as threads? Nothing is moved or deleted, and each can go back on its own.")) return;
      const r = await S.api("projects/threads", { act: "convert_all" }); S.note = r.note || ""; S.bad = r.ok === false; await load(true); return;
    }
    if (d.open) { await open(d.open); return; }
    if (d.drop) { const inp = S.body.querySelector(".pp input.pick"); if (inp) inp.click(); return; }
    if (d.save) { const ta = S.body.querySelector(".pp textarea.ins"); await call("projects/instructions", { text: ta.value }); return; }
    if (d.pin) { await call("projects/file/pin", { name: d.pin, on: !!d.on }); return; }
    if (d.rm) { if (!confirm(`Take ${d.rm} out of this project? It waits in a trash for 30 days, and you can put it back.`)) return; await call("projects/file/remove", { name: d.rm }); return; }
    if (d.restore) { await call("projects/file/restore", { id: d.restore }); return; }
    if (d.unlink) { await call("projects/unlink", { path: d.unlink }); return; }
    if (d.medit) {
      const row = S.one.memory.find((m) => String(m.id) === d.medit), text = prompt("Change this line:", row ? row.text : ""); if (!text || !text.trim()) return;
      await call("projects/memory/edit", { id: Number(d.medit), text: text.trim() }); return;
    }
    if (d.mforget) { await call("projects/memory/forget", { id: Number(d.mforget) }); return; }
    if (d.chat) { e.preventDefault(); try { localStorage.setItem("kurooto.chat.session", d.chat); } catch { /* fine */ } if (S.opts.open) S.opts.open("chat"); return; }
    if (d.chatNew) {
      const r = await call("projects/chat", {}); if (r.ok && r.session) { try { localStorage.setItem("kurooto.chat.session", r.session); } catch { /* fine */ } if (S.opts.open) S.opts.open("chat"); } return;
    }
    if (d.del) {
      if (!confirm(`Remove the project "${S.one.title}"? Its files in the files folder go to a trash for 30 days and its memory is forgotten. Your notes stay as they are.`)) return;
      const r = await S.api("projects/delete", { project: S.slug });
      S.note = r.note || ""; S.bad = r.ok === false; S.slug = ""; await load(true);
      if (r.undo) { const u = document.createElement("button"); u.textContent = "Undo"; u.onclick = async () => { const z = await S.api("projects/undelete", { ref: r.undo }); S.note = z.note || ""; await load(true); }; const s = S.body.querySelector(".pp .say"); if (s) s.appendChild(u); }
    }
  }
  async function changed(e) {
    const t = e.target;
    if (t.dataset && t.dataset.tvSet) { await window.THREADS.change(t, tctx()); return; }
    if (t.matches && t.matches(".pp input.pick")) { const list = [...(t.files || [])]; t.value = ""; await addFiles(list); return; }
    if (t.dataset && t.dataset.set) await call("projects/settings", { key: t.dataset.set, value: t.checked });
  }

  // ----------------------------------------------------------------------------------------------- files
  const b64 = (buf) => { const u = new Uint8Array(buf); let s = ""; for (let i = 0; i < u.length; i += 0x8000) s += String.fromCharCode.apply(null, u.subarray(i, i + 0x8000)); return btoa(s); };
  async function upload(file, n, of) {
    const A = S.list.attach, parts = Math.max(1, Math.ceil(file.size / A.part));
    let id = "";
    for (let p = 0; p < parts; p++) {
      say(`Sending ${file.name}${of > 1 ? ` (${n} of ${of})` : ""}${parts > 1 ? `: ${Math.round((p / parts) * 100)}%` : "…"}`);
      const data = b64(await file.slice(p * A.part, (p + 1) * A.part).arrayBuffer());
      const r = await S.api("projects/upload", { part: p, parts, size: file.size, name: file.name, data, ...(id ? { id } : {}) });
      if (!r || !r.ok) throw new Error((r && r.note) || `${file.name} didn't go.`);
      if (r.file) return r.file.id;
      id = r.id;
    }
    throw new Error(`${file.name} didn't go.`);
  }
  async function addFiles(list) {
    if (!S.one || !list.length || S.busy) return;
    const A = S.list.attach || {}, notes = [];
    S.busy = true;
    try {
      let i = 0;
      for (const f of list) {
        i++;
        if (!f.size) { notes.push(`${f.name} is empty`); continue; }
        if (f.size > A.max) { notes.push(`${f.name} is ${size(f.size)}; the limit is ${size(A.max)}`); continue; }
        try {
          const id = await upload(f, i, list.length);
          const r = await S.api("projects/file/add", { project: S.slug, id });
          notes.push(r.note || (r.ok ? `Filed ${f.name}.` : `${f.name} didn't go.`));
        } catch (err) { notes.push(String((err && err.message) || err)); }
      }
    } finally { S.busy = false; }
    S.note = notes.join(" "); S.bad = false;
    await loadOne(); render();
  }
  const dragged = (e) => e.dataTransfer && [...e.dataTransfer.types].includes("Files");
  document.addEventListener("dragover", (e) => { if (!here() || !dragged(e)) return; e.preventDefault(); const z = S.body.querySelector(".pp .drop"); if (z) z.classList.add("over"); });
  document.addEventListener("dragleave", (e) => { if (!e.relatedTarget) { const z = S.body && S.body.querySelector(".pp .drop"); if (z) z.classList.remove("over"); } });
  document.addEventListener("drop", (e) => { if (!here() || !dragged(e)) return; e.preventDefault(); const z = S.body.querySelector(".pp .drop"); if (z) z.classList.remove("over"); addFiles([...e.dataTransfer.files]); });

  window.PROJECTSPAGE = { mount };
})();
