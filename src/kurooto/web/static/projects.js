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
  const CSS = `.pp{display:grid;grid-template-columns:minmax(180px,240px) minmax(0,1fr);gap:14px;min-height:420px}
  .pp .ls{display:flex;flex-direction:column;gap:2px;border-right:1px solid var(--rule,var(--line));padding-right:10px}
  .pp .ls button.s{display:flex;flex-direction:column;align-items:stretch;text-align:left;width:100%;padding:6px 8px;border:1px solid transparent;background:none;color:inherit;border-radius:6px;cursor:pointer;font:inherit}
  .pp .ls button.s.on{background:var(--raised,var(--panel));border-color:var(--rule,var(--line))}
  .pp .ls .nm{font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.pp .ls .ln{color:var(--dim);font-size:12px}
  .pp .ls form{display:flex;gap:6px;margin-top:8px}.pp .ls input{flex:1;min-width:0}
  .pp .dt{min-width:0}.pp h4{margin:16px 0 6px}.pp h4:first-child{margin-top:0}
  .pp textarea.ins{width:100%;min-height:9em;font:inherit;padding:6px 8px;background:var(--panel);color:var(--fg);border:1px solid var(--rule,var(--line));resize:vertical}
  .pp .row{display:flex;gap:8px;align-items:baseline;padding:4px 0;border-top:1px solid var(--rule,var(--line))}.pp .row:first-of-type{border-top:0}
  .pp .row .t{flex:1;min-width:0;overflow-wrap:anywhere}.pp .row .d{font-size:12px}.pp .row button{font-size:12px}
  .pp .drop{border:2px dashed var(--rule,var(--line));border-radius:8px;padding:14px;text-align:center;color:var(--dim);margin:6px 0;cursor:pointer}
  .pp .drop.over{border-color:var(--accent);color:var(--fg)}.pp input.pick{display:none}
  .pp .say{min-height:1.3em;font-size:12px;color:var(--dim)}.pp .say.bad{color:var(--bad)}
  .pp .add{display:flex;gap:6px;margin-top:6px}.pp .add input{flex:1;min-width:0}
  .pp label.sw{display:flex;gap:8px;align-items:baseline;padding:3px 0}
  .pp .undo{margin:6px 0}
  @media (max-width:720px){.pp{grid-template-columns:1fr}.pp .ls{border-right:0}}`;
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
    S.slug = slug; S.note = "";
    try { localStorage.setItem("kurooto.projects.open", slug); } catch { /* fine */ }
    await loadOne(); render();
  }

  function listHtml() {
    const rows = S.list.projects.map((p) => {
      const bits = [p.instructions ? "instructions" : "", p.files ? `${p.files} file${p.files === 1 ? "" : "s"}` : "", p.memory ? `${p.memory} kept` : ""].filter(Boolean).join(" · ");
      return `<button class="s${p.slug === S.slug ? " on" : ""}" data-open="${esc(p.slug)}"><span class="nm">${esc(p.title)}</span><span class="ln">${esc(bits || (p.folder ? "repository" : "empty"))}</span></button>`;
    }).join("");
    return `<nav class="ls" aria-label="projects">${rows || '<p class="d">No projects yet.</p>'}<form data-new="1"><input name="name" placeholder="New project" maxlength="60" aria-label="New project's name" autocomplete="off"><button type="submit">Make</button></form></nav>`;
  }
  function detailHtml() {
    const p = S.one;
    if (!p) return `<div class="dt"><p class="d">${S.list.projects.length ? "Pick a project." : "Make a project: a place with its own instructions, files and memory, and its own chats."}</p></div>`;
    const a = S.list.attach || {};
    const files = p.files.map((f) => `<div class="row"><span class="t"><b>${esc(f.name)}</b> <span class="d">${size(f.size)} · ${f.where === "notes" ? "in your notes" : "files folder, this computer only"}${f.pinned ? " · pinned" : ""}${f.sensitive ? " · looks sensitive: not in the AI's request by itself" : ""}</span>${f.summary ? `<br><span class="d">${esc(f.summary)}</span>` : ""}</span><button data-pin="${esc(f.name)}" data-on="${f.pinned ? "" : "1"}">${f.pinned ? "unpin" : "pin"}</button><button data-rm="${esc(f.name)}">remove</button></div>`).join("");
    const links = p.links.map((l) => `<div class="row"><span class="t"><b>${esc(l.label)}/</b> <span class="d">${esc(l.path)} (read in place, never copied)</span></span><button data-unlink="${esc(l.path)}">unlink</button></div>`).join("");
    const mem = p.memory_on ? (p.locked ? '<p class="d">Its key can\'t be read yet (a keychain still locked).</p>' : p.memory.map((m) => `<div class="row"><span class="t">${esc(m.text)} <span class="d">${m.via === "you" ? "you added it" : "kept by the AI"}, ${ago(m.at)}</span></span><button data-medit="${m.id}">edit</button><button data-mforget="${m.id}">forget</button></div>`).join("") || '<p class="d">Nothing kept yet.</p>') : '<p class="d">Project memory is off (Settings: projects.memory.on).</p>';
    const chats = p.chats.map((c) => `<div class="row"><span class="t"><a href="#" data-chat="${esc(c.id)}">${esc(c.title)}</a> <span class="d">${ago(c.updated)}</span></span></div>`).join("");
    const trash = p.trash.map((t) => `<div class="undo d">${esc(t.name)} was removed. <button data-restore="${esc(t.id)}">Put it back</button></div>`).join("");
    return `<div class="dt"><h4>${esc(p.title)}${p.folder ? ` <span class="d">repository: ${esc(p.folder)}</span>` : ""}</h4>
      <h4>Instructions</h4><p class="d">Its system prompt, in <code>${esc(p.instructions_file)}</code> in your notes (edit it there too). The first ${p.instructions_cap.toLocaleString()} characters go with every request in this project.</p>
      <textarea class="ins" aria-label="Instructions" placeholder="e.g. Answer in LaTeX. Cite from refs.bib. Be terse.">${esc(p.instructions)}</textarea><div class="add"><button class="primary" data-save="1">Save instructions</button></div>
      <h4>Files</h4>${files || '<p class="d">No files yet.</p>'}${trash}
      ${a.on ? `<div class="drop" data-drop="1" tabindex="0" role="button">Drop files here, or click to pick. Text files go into your notes (up to the size limit), the rest stays in your files folder.</div><input type="file" class="pick" multiple hidden>` : '<p class="d">Attaching files on the dashboard is off (Settings: dashboard.chat_attach).</p>'}
      <h4>Linked folders</h4>${links || '<p class="d">None. A link reads a folder in place, e.g. a course\'s sources.</p>'}
      <form class="add" data-link="1"><input name="path" placeholder="a folder in your notes or files folder, e.g. sources/bayesian-statistics" aria-label="Folder to link"><button type="submit">Link</button></form>
      <h4>Memory</h4>${mem}${p.memory_on ? '<form class="add" data-madd="1"><input name="text" placeholder="Add a line for this project" maxlength="300" aria-label="A line to keep"><button type="submit">Keep</button></form>' : ""}
      <h4>Chats</h4>${chats || '<p class="d">No chat in this project yet.</p>'}${S.list.chats ? '<div class="add"><button data-chat-new="1">New chat here</button></div>' : '<p class="d">Chats in a project are the phone app\'s chats: turn on Phone calls to use them here.</p>'}
      <h4>Switches</h4>
      <label class="sw"><input type="checkbox" data-set="inherit_global"${p.settings.inherit_global ? " checked" : ""}> Also give its chats everything Kurooto tells your AI (your profile, how you like to be helped, what it remembers). Off: only its own instructions, memory and files.</label>
      <label class="sw"><input type="checkbox" data-set="memory_auto"${p.settings.memory_auto ? " checked" : ""}${p.memory_on ? "" : " disabled"}> The AI may keep lines for this project by itself (each shown under its reply, with Undo; never health, money or passwords).</label>
      <h4>Remove</h4><p class="d">Its files in the files folder go to a trash for 30 days; its memory is forgotten; your notes are left as they are.</p><button data-del="1">Remove this project…</button></div>`;
  }
  function render() {
    if (!S.body || !S.body.isConnected || !S.list) return;
    const ta = S.body.querySelector(".pp textarea.ins"), draft = ta ? ta.value : null, scroll = S.body.scrollTop;
    S.body.innerHTML = `<div class="pp">${listHtml()}<div>${detailHtml()}<div class="say" aria-live="polite"></div></div></div>`;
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
  async function submit(e) {
    e.preventDefault();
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
