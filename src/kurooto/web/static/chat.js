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
  // (0.10.1) The look: a calm room for one conversation. Figtree (fonts/, OFL), roomy type, tonal surfaces from the
  // theme instead of lines, the talk in a centred reading column, your words in soft bubbles and Kurooto's as plain
  // prose beside its moss circle; the AI's settings ride in the composer and the rest folds into one menu.
  // .cp .log also undoes style.css's .log (a 180 px box in 12 px monospace): the messages fill the page.
  const CSS = `.cp{--cf:"Figtree",var(--ui,system-ui),sans-serif;--col:46rem;--tone:color-mix(in srgb,var(--fg) 4%,var(--bg));--tone2:color-mix(in srgb,var(--fg) 7%,var(--bg));--hov:color-mix(in srgb,var(--fg) 7%,transparent);--soft:color-mix(in srgb,var(--fg) 62%,var(--bg));--edge:color-mix(in srgb,var(--fg) 9%,transparent);--bub:color-mix(in srgb,var(--accent) 17%,var(--panel));--lift:0 18px 40px -22px rgba(0,0,0,.65),0 2px 6px -2px rgba(0,0,0,.25);--ez:cubic-bezier(.23,1,.32,1);
    display:grid;grid-template-columns:minmax(220px,272px) minmax(0,1fr);gap:16px;height:100%;min-height:460px;font-family:var(--cf);font-size:15px;line-height:1.55;color:var(--fg);position:relative}
  body:not(.dense) .cp{height:calc(100vh - 132px)}
  body[data-design] .cp,body[data-design] .cp *{font-variant-numeric:normal!important}
  .cp button,.cp input,.cp select,.cp textarea{font-family:var(--cf)}
  .cp .ic{width:18px;height:18px;flex:none;fill:none;stroke:currentColor;stroke-width:1.75;stroke-linecap:round;stroke-linejoin:round}
  .cp :focus-visible{outline:2px solid color-mix(in srgb,var(--accent-text) 80%,transparent);outline-offset:2px}
  .cp *{scrollbar-width:thin;scrollbar-color:color-mix(in srgb,var(--fg) 16%,transparent) transparent}
  .cp ::-webkit-scrollbar{width:10px;height:10px}.cp ::-webkit-scrollbar-thumb{background:color-mix(in srgb,var(--fg) 16%,transparent);border-radius:10px;border:3px solid transparent;background-clip:content-box}
  .cp .ib{display:inline-grid;place-items:center;width:32px;height:32px;padding:0;border:0;border-radius:10px;background:none;color:var(--soft);cursor:pointer;transition:background-color .15s,color .15s}
  .cp .ib:hover{background:var(--hov);color:var(--fg)}.cp .ib:active{transform:scale(.94)}
  /* the side: new chat, search, your chats */
  .cp .ss{display:flex;flex-direction:column;gap:2px;overflow:auto;background:var(--tone);border-radius:20px;padding:12px 10px}
  .cp .ss .newc{display:flex;align-items:center;gap:10px;width:100%;padding:10px 12px;margin-bottom:6px;border:0;border-radius:14px;background:var(--tone2);color:var(--fg);font-size:14.5px;font-weight:600;cursor:pointer;transition:background-color .15s}
  .cp .ss .newc:hover{background:color-mix(in srgb,var(--fg) 11%,var(--bg))}
  .cp .ss .fdw{display:flex;align-items:center;gap:8px;padding:0 12px;margin:2px 0 8px;border-radius:12px;color:var(--soft);transition:background-color .15s}
  .cp .ss .fdw:focus-within,.cp .ss .fdw:hover{background:var(--hov)}
  .cp .ss input.fd{flex:1;min-width:0;margin:0;padding:9px 0;font-size:14px;background:none;border:0;outline:0;color:var(--fg)}
  .cp .ss input.fd::placeholder{color:var(--soft)}
  .cp .ss .lbl{font-size:12px;font-weight:600;color:var(--soft);padding:10px 12px 4px}
  .cp .ss button.s{display:flex;flex-direction:column;align-items:stretch;gap:1px;text-align:left;width:100%;padding:9px 12px;border:0;background:none;color:inherit;border-radius:12px;cursor:pointer;transition:background-color .15s}
  .cp .ss button.s:hover{background:var(--hov)}.cp .ss button.s.on{background:var(--tone2)}
  .cp .ss .top{display:flex;gap:8px;align-items:center}.cp .ss .nm{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:14.5px;font-weight:500}
  .cp .ss .ln{color:var(--soft);font-size:12.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .cp .ss .un{background:var(--accent);color:var(--accent-contrast);border-radius:999px;min-width:20px;padding:1px 7px;font-size:11.5px;font-weight:700;text-align:center}
  .cp .ss .wk{width:8px;height:8px;border-radius:50%;background:var(--accent-text);font-size:0;animation:cpbreathe 1.4s ease-in-out infinite}
  .cp .ss .arch{margin-top:auto;padding:9px 12px;border:0;border-radius:12px;background:none;color:var(--soft);text-align:left;font-size:13px;cursor:pointer}.cp .ss .arch:hover{background:var(--hov);color:var(--fg)}
  .cp .ss select.np{margin:0 0 6px;max-width:100%}
  .cp select.np,.cp select.pj,.cp select.br{appearance:none;-webkit-appearance:none;font-size:13px;line-height:1.2;max-width:100%;padding:6px 28px 6px 12px;border:0;border-radius:999px;color:var(--fg);cursor:pointer;background:var(--tone2) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%23888' stroke-width='2' stroke-linecap='round'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E") no-repeat right 10px center/12px}
  .cp select.br:hover,.cp select.pj:hover,.cp select.np:hover{background-color:color-mix(in srgb,var(--fg) 11%,var(--bg))}
  .cp .ss .hit .ln{white-space:normal}
  /* the conversation */
  .cp .th{display:flex;flex-direction:column;min-width:0;min-height:0;position:relative}
  .cp .hd{display:flex;gap:10px;align-items:center;min-height:48px;padding:2px 4px 2px 8px}
  .cp .hd b{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:16px;font-weight:600;letter-spacing:-.01em}
  .cp .hd .sp{flex:1}
  .cp .hd .chip{font-size:12.5px;color:var(--soft);background:var(--tone);border-radius:999px;padding:4px 10px;white-space:nowrap}
  .cp details.more{position:relative}.cp details.more>summary{list-style:none}.cp details.more>summary::-webkit-details-marker{display:none}
  .cp details.more .menu{position:absolute;right:0;top:calc(100% + 6px);z-index:8;min-width:236px;padding:6px;border-radius:16px;background:var(--panel);box-shadow:var(--lift);border:1px solid var(--edge);display:flex;flex-direction:column;animation:cpin .16s var(--ez)}
  .cp details.more .menu button{display:flex;align-items:center;gap:12px;width:100%;padding:9px 12px;border:0;border-radius:10px;background:none;color:var(--fg);font-size:14px;text-align:left;cursor:pointer}
  .cp details.more .menu button:hover{background:var(--hov)}.cp details.more .menu button .ic{color:var(--soft)}
  .cp details.more .menu .bad{color:var(--bad)}.cp details.more .menu .bad .ic{color:var(--bad)}
  .cp details.more .menu hr{border:0;border-top:1px solid var(--edge);margin:5px 8px}
  .cp .log{flex:1;overflow:auto;display:flex;flex-direction:column;gap:26px;min-height:0;max-height:none;margin:0;padding:18px max(20px,calc((100% - var(--col))/2)) 28px;font:inherit;color:var(--fg);white-space:normal}
  body .cp div.log{font-size:inherit;line-height:inherit;font-family:var(--cf)!important;letter-spacing:normal;color:var(--fg)} /* home-new.css sets .log in #ov-body monospace (an id outranks any class here) */
  .cp .day{align-self:center;color:var(--soft);font-size:12px;font-weight:500;margin:4px 0 -10px}
  .cp .older{align-self:center;background:none;border:0;color:var(--soft);font:inherit;font-size:12px;cursor:pointer;text-decoration:underline}
  .cp .m{position:relative;display:grid;grid-template-columns:30px minmax(0,1fr);column-gap:14px;align-items:start}
  .cp .m:not(.you)::before{content:"";grid-row:1/span 12;width:26px;height:26px;margin-top:1px;border-radius:50%;background:radial-gradient(circle at 34% 30%,var(--accent-text),var(--accent) 62%);box-shadow:inset 0 -2px 4px rgba(0,0,0,.18)}
  .cp .m:not(.you)>*{grid-column:2}
  .cp .m.you{display:flex;flex-direction:column;align-items:flex-end;align-self:flex-end;max-width:min(82%,36rem)}
  .cp .m.you>.tx{background:var(--bub);border-radius:22px 22px 6px 22px;padding:10px 16px}
  .cp .m .tx{font-size:16px;line-height:1.7;white-space:pre-wrap;overflow-wrap:anywhere}
  .cp .m .tt{font-weight:600;font-size:15px;margin-bottom:2px}
  .cp .m .lab{font-size:12.5px;font-weight:600;color:var(--soft);margin:3px 0 4px}
  .cp .m .rc{font-size:12.5px;color:var(--soft);margin-top:10px}
  .cp .m.ack .tx{color:var(--soft);font-size:14.5px}.cp .m.ack::before{transform:scale(.7);opacity:.7}
  .cp .m .tx code{font-family:var(--code,var(--mono));font-size:.86em;background:color-mix(in srgb,var(--fg) 9%,transparent);padding:1px 5px;border-radius:6px}
  .cp .m .q{background:var(--tone);border-radius:12px;padding:6px 12px;color:var(--soft);font-size:13px;margin-bottom:6px;white-space:pre-wrap;overflow-wrap:anywhere}
  .cp .m .meta{display:flex;gap:2px;align-items:center;margin-top:4px;min-height:32px;color:var(--soft);font-size:12px;opacity:0;transition:opacity .18s}
  .cp .m:hover .meta,.cp .m:focus-within .meta,.cp .m:last-child .meta{opacity:1}
  @media (hover:none){.cp .m .meta{opacity:1}}
  .cp .m .meta .tm{margin-right:6px}.cp .m.you .meta{flex-direction:row-reverse}.cp .m.you .meta .tm{margin:0 0 0 6px}
  .cp .m .meta .ib{width:30px;height:30px;border-radius:9px}.cp .m .meta .ib .ic{width:16px;height:16px}
  .cp .m .bt{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}
  .cp .m .bt button,.cp .m .bt a{padding:7px 14px;border:1px solid var(--edge);border-radius:999px;background:var(--tone);color:var(--fg);font-size:13.5px;text-decoration:none;cursor:pointer;transition:background-color .15s}
  .cp .m .bt button:hover,.cp .m .bt a:hover{background:var(--tone2)}
  .cp .m .fl{display:inline-flex;align-items:center;gap:8px;margin-top:8px;padding:8px 12px;border-radius:12px;background:var(--tone);font-size:13.5px}
  .cp .m .fl .d{color:var(--soft)}
  .cp .m.gone .tx{color:var(--soft);font-style:italic;background:none}
  .cp .m.flash .tx{box-shadow:0 0 0 2px var(--accent-text);border-radius:14px}
  .cp .m.streaming .tx::after{content:"";display:inline-block;width:9px;height:9px;margin-left:6px;border-radius:50%;background:var(--accent-text);vertical-align:middle;animation:cpbreathe 1.1s ease-in-out infinite}
  .cp .m.streaming .meta{opacity:1}
  .cp .wt{margin:6px max(20px,calc((100% - var(--col))/2)) 0;padding:14px 18px;border-radius:18px;background:color-mix(in srgb,var(--accent) 11%,var(--panel));max-height:34%;overflow:auto}
  .cp .wt h4{margin:0 0 6px;font-size:13px;font-weight:700}.cp .wi{padding:8px 0;border-top:1px solid var(--edge)}.cp .wi:first-of-type{border-top:0}
  .cp .wi .tx{white-space:pre-wrap;overflow-wrap:anywhere;font-size:14.5px}
  .cp .wi .bt{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}.cp .wi .bt button,.cp .wi .bt a{padding:6px 13px;border:0;border-radius:999px;background:var(--tone2);color:var(--fg);font-size:13px;cursor:pointer}
  /* nothing yet: a greeting and a few of your prompts */
  .cp .empty{margin:auto;padding:24px 0 40px;text-align:center;max-width:34rem}
  .cp .empty h2{color:var(--fg);text-transform:none;font-family:var(--cf);margin:0 0 10px;font-size:clamp(24px,2.6vw,30px);font-weight:600;letter-spacing:-.02em}
  .cp .empty p{margin:0;color:var(--soft);font-size:15px}
  .cp .empty .sugg{display:flex;flex-wrap:wrap;justify-content:center;gap:8px;margin-top:22px}
  .cp .empty .sugg button{padding:9px 16px;border:1px solid var(--edge);border-radius:999px;background:none;color:var(--fg);font-size:14px;cursor:pointer;transition:background-color .15s}.cp .empty .sugg button:hover{background:var(--hov)}
  /* the composer: a floating pill that carries the chat's AI, and turns Send into Stop while it works */
  .cp .in{position:relative;padding:4px max(16px,calc((100% - var(--col))/2)) 6px}
  .cp .in .re{display:flex;gap:8px;align-items:center;font-size:13px;color:var(--soft);margin:0 14px 6px}.cp .in .re span{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .cp .in .re button{border:0;background:none;color:var(--soft);cursor:pointer;font-size:13px;text-decoration:underline}
  .cp .in form.cmp{display:flex;flex-direction:column;gap:4px;padding:10px 10px 8px 16px;border-radius:26px;background:var(--panel);border:1px solid var(--edge);box-shadow:var(--lift);transition:border-color .2s,box-shadow .2s}
  .cp .in form.cmp:focus-within{border-color:color-mix(in srgb,var(--accent-text) 35%,transparent)}
  .cp .in textarea{display:block;width:100%;box-sizing:border-box;margin:0;resize:none;min-height:28px;max-height:38vh;padding:6px 2px;border:0;outline:0;background:none;color:var(--fg);font-size:16px;line-height:1.55;caret-color:var(--accent-text)}
  .cp .in textarea::placeholder{color:var(--soft)}
  .cp .in .cbar{display:flex;align-items:center;gap:6px;flex-wrap:nowrap;min-width:0}
  .cp .in .cbar select{min-width:0;flex:0 1 auto;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .cp .in .cbar>button{flex:none}
  .cp .in .cbar .sp{flex:1}
  .cp .in .clip{display:inline-grid;place-items:center;width:34px;height:34px;padding:0;border:0;border-radius:50%;background:var(--tone2);color:var(--fg);cursor:pointer}.cp .in .clip:hover{background:color-mix(in srgb,var(--fg) 12%,var(--bg))}.cp .in .mic.on{background:#c0392b;color:#fff;animation:cppulse 1.2s ease-in-out infinite}@keyframes cppulse{50%{opacity:.7}}
  .cp .in .go{display:inline-grid;place-items:center;width:36px;height:36px;padding:0;border:0;border-radius:50%;background:var(--accent);color:var(--accent-contrast);cursor:pointer;transition:opacity .15s,transform .15s var(--ez)}
  .cp .in .go:disabled{opacity:.32;cursor:default}.cp .in .go:not(:disabled):active{transform:scale(.92)}
  .cp .in .go.stop{background:var(--fg);color:var(--bg)}.cp .in .go .ic{stroke-width:2.2}
  .cp .say{min-height:1.4em;text-align:center;font-size:12.5px;color:var(--soft);padding-top:6px}.cp .say.bad{color:var(--bad)}
  .cp .at{display:flex;flex-wrap:wrap;gap:8px;margin:2px 0 4px}
  .cp .at .ch{display:flex;align-items:center;gap:8px;max-width:260px;padding:4px 4px 4px 4px;border-radius:14px;background:var(--tone2);font-size:13px}
  .cp .at img,.cp .at .ic{width:40px;height:40px;object-fit:cover;border-radius:10px;flex:none}
  .cp .at .ic{display:flex;align-items:center;justify-content:center;background:var(--hov);color:var(--soft);font-size:10px;text-transform:uppercase;overflow:hidden;stroke:none}
  .cp .at .nm{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.cp .at .d{color:var(--soft)}
  .cp .at button{border:0;background:none;color:var(--soft);cursor:pointer;font-size:16px;line-height:1;padding:2px 8px}.cp .at button:hover{color:var(--fg)}
  .cp.drop .th{outline:2px dashed var(--accent-text);outline-offset:-6px;border-radius:22px}.cp input.pick{display:none}
  .cp .pk{position:absolute;bottom:calc(100% - 2px);left:max(16px,calc((100% - var(--col))/2));right:max(16px,calc((100% - var(--col))/2));max-height:18em;overflow:auto;padding:6px;border-radius:16px;background:var(--panel);border:1px solid var(--edge);box-shadow:var(--lift);z-index:5}
  .cp .pk button{display:block;width:100%;text-align:left;padding:9px 12px;border:0;border-radius:10px;background:none;color:var(--fg);font-size:14px;cursor:pointer;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .cp .pk button.on,.cp .pk button:hover{background:var(--hov)}.cp .pk .d{color:var(--soft)}
  /* formatted answers */
  .cp .m .tx.md{white-space:normal}.cp .m .tx.md>:first-child{margin-top:0}.cp .m .tx.md>:last-child{margin-bottom:0}
  .cp .md p{margin:.6em 0}.cp .md h1,.cp .md h2,.cp .md h3,.cp .md h4{margin:1.1em 0 .4em;line-height:1.3;letter-spacing:-.01em}.cp .md h1{font-size:1.35em}.cp .md h2{font-size:1.2em}.cp .md h3,.cp .md h4{font-size:1.05em}
  .cp .md ul,.cp .md ol{margin:.5em 0;padding-left:1.5em}.cp .md li{margin:.3em 0}.cp .md li.i1{margin-left:1.2em}.cp .md li.i2{margin-left:2.4em}
  .cp .md blockquote{margin:.6em 0;padding:4px 14px;background:var(--tone);border-radius:12px;color:var(--soft)}.cp .md hr{border:0;border-top:1px solid var(--edge);margin:1em 0}
  .cp .md table{border-collapse:separate;border-spacing:0;margin:.7em 0;display:block;overflow-x:auto;max-width:100%;border:1px solid var(--edge);border-radius:12px;font-size:14.5px}
  .cp .md th,.cp .md td{border-bottom:1px solid var(--edge);padding:7px 12px;text-align:left}.cp .md tr:last-child td{border-bottom:0}.cp .md th{background:var(--tone);font-weight:600}
  .cp .md .cb{margin:.8em 0;border-radius:14px;overflow:hidden;background:color-mix(in srgb,var(--fg) 5%,var(--bg))}
  .cp .md .cbh{display:flex;justify-content:space-between;align-items:center;padding:6px 8px 6px 14px;font-size:12px;color:var(--soft);background:color-mix(in srgb,var(--fg) 7%,var(--bg))}
  .cp .md .cbh button{border:0;background:none;color:var(--soft);cursor:pointer;font-size:12px;padding:3px 8px;border-radius:7px}.cp .md .cbh button:hover{background:var(--hov);color:var(--fg)}
  .cp .md pre{margin:0;padding:12px 14px;overflow-x:auto;font-family:var(--code,var(--mono));font-size:13.5px;line-height:1.55}
  .cp .m .md pre code{background:none;padding:0;border-radius:0}.cp .md .kd{display:block;overflow-x:auto;margin:.6em 0}.cp .md .tex{font-family:var(--code,var(--mono));color:var(--soft)}
  .cp .md a,.cp .m .tx a{color:var(--link,var(--accent-text));text-underline-offset:3px}
  /* compare: the answers side by side, each on its own card */
  .cp .cmpg{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:12px;align-items:start}
  .cp .cmpg .m{background:var(--tone);border-radius:18px;padding:14px 16px 6px}
  .cp .cmpk{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-top:8px}
  .cp .cmpk label{display:inline-flex;gap:6px;align-items:center;padding:6px 12px;border-radius:999px;background:var(--tone2);font-size:13.5px;cursor:pointer}
  .cp .cmpk button{padding:6px 14px;border-radius:999px;border:0;background:var(--accent);color:var(--accent-contrast);font-size:13.5px;cursor:pointer}.cp .cmpk button+button{background:none;color:var(--soft)}
  /* the side panels: what was sent, and an artifact */
  .cp .ins{position:absolute;top:6px;right:6px;bottom:6px;width:min(580px,calc(100% - 12px));overflow:auto;background:var(--panel);border:1px solid var(--edge);border-radius:22px;box-shadow:var(--lift);padding:16px 20px;z-index:6;animation:cpside .22s var(--ez)}
  .cp .ins .ih{display:flex;justify-content:space-between;align-items:center;gap:10px;margin-bottom:6px}.cp .ins .ih b{font-size:16px;font-weight:600}
  .cp .ins .ih button{width:32px;height:32px;border:0;border-radius:10px;background:none;color:var(--soft);font-size:18px;cursor:pointer}.cp .ins .ih button:hover{background:var(--hov);color:var(--fg)}
  .cp .ins p{margin:.5em 0}.cp .ins .d{color:var(--soft)}
  .cp .ins pre{white-space:pre-wrap;word-break:break-word;font-size:12.5px;max-height:40vh;overflow:auto;background:var(--tone);border-radius:12px;padding:10px 12px}
  .cp .ins details{border-radius:12px}.cp .ins summary{cursor:pointer;margin:8px 0;font-weight:500}.cp .ins .insitems{margin:4px 0;padding-left:1.2em}.cp .ins .insitems li{margin:5px 0}
  .cp .ins .insitems button{border:0;background:var(--tone2);color:var(--fg);border-radius:999px;padding:2px 10px;font-size:12px;cursor:pointer}
  .cp.noart [data-art]{display:none}.cp .art .artb{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin:8px 0 12px}.cp .art pre{max-height:none}
  .cp .art .artb button,.cp .art .artb a{padding:6px 13px;border:0;border-radius:999px;background:var(--tone2);color:var(--fg);font-size:13px;text-decoration:none;cursor:pointer}.cp .art .artb button:disabled{opacity:.4}
  .cp .art .arte{width:100%;box-sizing:border-box;min-height:50vh;font-family:var(--code,var(--mono));font-size:13px;background:var(--tone);color:var(--fg);border:0;border-radius:12px;padding:10px 12px}
  .cp .art .artm{min-height:4em}
  .cp .art .artf{width:100%;height:70vh;border:0;border-radius:12px;background:#fff}
  @keyframes cpbreathe{0%,100%{opacity:.35;transform:scale(.85)}50%{opacity:1;transform:scale(1)}}
  @keyframes cpin{from{opacity:0;transform:translateY(-4px)}to{opacity:1;transform:none}}
  @keyframes cpside{from{opacity:0;transform:translateX(14px)}to{opacity:1;transform:none}}
  @media (prefers-reduced-motion:reduce){.cp *{animation:none!important;transition:none!important}}
  .cp.withov{grid-template-columns:minmax(220px,272px) minmax(0,1fr) minmax(270px,320px)}
  .cp .ov{overflow:auto;min-height:0;background:var(--tone);border-radius:20px;padding:10px 16px 18px}
  .cp .ov .oh{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:8px}.cp .ov .oh b{font-size:15.5px;font-weight:600}.cp .ov .oh .ib{font-size:18px}
  .cp .ovb{display:inline-flex;gap:8px;align-items:center;padding:6px 14px;border:0;border-radius:999px;background:var(--tone2);color:var(--fg);font-size:13px;cursor:pointer}.cp .ovb:hover{background:color-mix(in srgb,var(--fg) 12%,var(--bg))}
  .cp .ovb .un{background:var(--accent);color:var(--accent-contrast);border-radius:999px;padding:0 7px;font-size:11.5px;font-weight:700}
  .cp .ss .s.boss .nm{font-weight:650}.cp .ss .s.thr{padding-left:22px}.cp .ss .s.thr .tdot{margin-top:0}
  .cp .ins .to{display:block;width:100%;margin-top:8px;padding:12px 14px;border:0;border-radius:12px;background:var(--tone2);color:var(--fg);font-size:14.5px;text-align:left;cursor:pointer}.cp .ins .to:hover{background:color-mix(in srgb,var(--fg) 12%,var(--bg))}
  @media (max-width:1180px){.cp.withov{grid-template-columns:minmax(220px,272px) minmax(0,1fr)}.cp .ov{position:absolute;top:6px;right:6px;bottom:6px;width:min(340px,calc(100% - 12px));z-index:6;background:var(--panel);border:1px solid var(--edge);box-shadow:var(--lift)}}
  @media (max-width:760px){.cp,.cp.withov{grid-template-columns:1fr;height:auto;gap:10px;padding-bottom:72px}.cp .ss{max-height:32vh;border-radius:16px}.cp .log{max-height:62vh;padding:12px 4px 20px}.cp .in{padding:4px 0}.cp .m.you{max-width:90%}.cp .wt{margin:6px 0 0}.cp .pk{left:0;right:0}.cp .in .cbar select{font-size:12px;padding:5px 24px 5px 10px;max-width:34vw}.cp .hd b{font-size:15px}}`;

  // (0.10.1) the page's icons: drawn here in one stroke and weight, nothing fetched
  const ICONS = {
    plus: '<path d="M12 5v14M5 12h14"/>', up: '<path d="M12 19V5M5.5 11.5 12 5l6.5 6.5"/>',
    mic: '<rect x="9" y="3.5" width="6" height="11" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21"/>',
    stop: '<rect x="7" y="7" width="10" height="10" rx="2" fill="currentColor" stroke="none"/>',
    copy: '<rect x="9" y="9" width="12" height="12" rx="2.5"/><path d="M5 15H4.5A1.5 1.5 0 0 1 3 13.5v-9A1.5 1.5 0 0 1 4.5 3h9A1.5 1.5 0 0 1 15 4.5V5"/>',
    again: '<path d="M20 11a8 8 0 0 0-14.3-4.9L4 8M4 4v4h4M4 13a8 8 0 0 0 14.3 4.9L20 16M20 20v-4h-4"/>',
    edit: '<path d="M4 20h4L19 9a2.1 2.1 0 0 0-3-3L5 17zM14 8l2 2"/>',
    branch: '<circle cx="6" cy="6" r="2.2"/><circle cx="6" cy="18" r="2.2"/><circle cx="18" cy="8" r="2.2"/><path d="M6 8.2v7.6M18 10.2c0 4-6 3-10.3 6"/>',
    info: '<circle cx="12" cy="12" r="9"/><path d="M12 16.5v-5M12 7.8v.2"/>',
    reply: '<path d="M10 7 5 12l5 5M5 12h9a5 5 0 0 1 5 5v1"/>',
    compare: '<rect x="3.5" y="4.5" width="17" height="15" rx="2.5"/><path d="M12 4.5v15"/>',
    more: '<circle cx="5.5" cy="12" r="1.3" fill="currentColor"/><circle cx="12" cy="12" r="1.3" fill="currentColor"/><circle cx="18.5" cy="12" r="1.3" fill="currentColor"/>',
    search: '<circle cx="11" cy="11" r="6.5"/><path d="m20 20-4.2-4.2"/>',
    phone: '<path d="M6.5 3.5h3l1.5 4-2 1.3a11 11 0 0 0 6.2 6.2l1.3-2 4 1.5v3a2 2 0 0 1-2.2 2A16.5 16.5 0 0 1 4.5 5.7a2 2 0 0 1 2-2.2z"/>',
    term: '<rect x="3" y="4.5" width="18" height="15" rx="2.5"/><path d="m7.5 9.5 3 2.5-3 2.5M12.5 15h4"/>',
    down: '<path d="M12 4v11M7 10.5l5 5 5-5M5 20h14"/>',
    print: '<path d="M7 8V4h10v4M7 17H5a2 2 0 0 1-2-2v-4a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v4a2 2 0 0 1-2 2h-2"/><rect x="7" y="14" width="10" height="6" rx="1"/>',
    keep: '<path d="M7 3.5h10a1.5 1.5 0 0 1 1.5 1.5v15.5L12 16.5l-6.5 4V5A1.5 1.5 0 0 1 7 3.5z"/>',
    pin: '<path d="M9 4h6l-1 6 3 3H7l3-3zM12 13v7"/>', arch: '<rect x="3" y="4" width="18" height="4.5" rx="1.5"/><path d="M5 8.5v9A2.5 2.5 0 0 0 7.5 20h9a2.5 2.5 0 0 0 2.5-2.5v-9M10 12.5h4"/>',
    trash: '<path d="M4 7h16M9.5 7V4.5h5V7M6.5 7l1 12a2 2 0 0 0 2 1.8h5a2 2 0 0 0 2-1.8l1-12"/>',
    file: '<path d="M13.5 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8.5z"/><path d="M13.5 3v5.5H19"/>',
    open: '<path d="m15.5 17.5 5-5.5-5-5.5M8.5 6.5l-5 5.5 5 5.5"/>',
  };
  const promptsOn = () => !S.list || (S.list.tools || {}).prompts !== false;
  const icon = (n) => `<svg class="ic" viewBox="0 0 24 24" aria-hidden="true">${ICONS[n] || ""}</svg>`;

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
    if (!S.menuWatch) { // (0.10.1) a click anywhere else closes the header's menu
      S.menuWatch = true;
      document.addEventListener("click", (e) => { for (const m of document.querySelectorAll(".cp details.more[open]")) if (!m.contains(e.target)) m.open = false; });
    }
    body.onclick = click; body.onsubmit = submit; body.onchange = (e) => { if (e.target.dataset && e.target.dataset.tvSet) window.THREADS.change(e.target, tctx()); else if (!projectPicked(e)) picked(e); };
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
    if (thread) await openThread(S.sid, false); else await overview();
    render(); markRead();
  }
  // (0.13.0, threads.overview) the overview beside a project's main chat and its threads (threads.js; crew/view.py)
  const spaceOf = () => { const s = session(); return s && s.role ? s.project || "" : null; };
  async function overview() {
    const slug = spaceOf();
    if (slug === null || !window.THREADS) { S.page = null; return; }
    let r; try { r = await S.api("projects/threads", { act: "page", project: slug }); } catch { r = null; }
    if (spaceOf() === slug) S.page = (r && r.page) || null;
  }
  const ovOpen = () => { if (S.ov === undefined) { try { S.ov = localStorage.getItem("kurooto.chat.overview"); } catch { S.ov = null; } } return S.ov ? S.ov === "1" : window.innerWidth > 1180; };
  function setOv(on) { S.ov = on ? "1" : "0"; try { localStorage.setItem("kurooto.chat.overview", S.ov); } catch { /* fine */ } }
  const tctx = () => ({ api: S.api, slug: S.bring ? S.bring.slug : spaceOf() || "", open: (sid) => { if (window.innerWidth <= 1180) setOv(false); openThread(sid); }, got: (r) => { S.tnote = { note: r.note || "", bad: r.ok === false }; if (r.page) S.page = r.page; render(); soon(); } });
  function overviewHtml() {
    if (!S.page || !S.page.on || !S.page.overview || !ovOpen()) return "";
    return `<aside class="ov" aria-label="Threads"><div class="oh"><b>${S.page.slug ? esc(S.page.title) : "Agent"}</b><button class="ib" data-ov="0" title="Hide the overview" aria-label="Hide the overview">×</button></div>${window.THREADS.panel(S.page, { sid: S.sid, ...(S.tnote || {}) })}</aside>`;
  }
  // (0.16.11, dashboard.chat_history) a chat opens at its latest messages; the ones before come as you scroll up
  async function older() {
    if (!S.more || S.loading || !S.msgs.length) return;
    S.loading = true;
    const sid = S.sid, first = S.msgs[0].id;
    let r; try { r = await S.api(`chat/thread?session=${encodeURIComponent(sid)}&before=${encodeURIComponent(first)}`); } catch { r = null; }
    S.loading = false;
    if (!r || !r.ok || S.sid !== sid || !S.msgs.length || S.msgs[0].id !== first) return; // another chat meanwhile
    const have = new Set(S.msgs.map((m) => m.id));
    S.msgs = [...r.msgs.filter((m) => !have.has(m.id)), ...S.msgs];
    S.more = !!r.more;
    render();
  }
  async function openThread(sid, draw = true, around = "") {
    S.sid = sid; S.reply = null; S.inspect = null; S.art = null;
    try { localStorage.setItem("kurooto.chat.session", sid); } catch { /* fine */ }
    let r; try { r = await S.api(`chat/thread?session=${encodeURIComponent(sid)}${around ? `&around=${encodeURIComponent(around)}` : ""}`); } catch { r = null; }
    S.msgs = (r && r.msgs) || []; S.more = !!(r && r.more); S.tnote = null;
    await overview();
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
    const box = tl.search ? `<label class="fdw">${icon("search")}<input class="fd" type="search" data-find="1" placeholder="Search chats" aria-label="Search all chats" value="${esc(S.find)}"></label>` : "";
    if (tl.search && S.hits) {
      const hits = S.hits.length ? S.hits.map((h) => `<button class="s hit" data-hit="${esc(h.session)}" data-mid="${esc(h.id)}"><span class="top"><span class="nm">${esc(h.title || "Chat")}</span><span class="d">${esc(dayOf(h.at || 0))}</span></span><span class="ln">${h.from === "you" ? "you: " : ""}${esc(h.snip)}</span></button>`).join("") : '<p class="d">Nothing found.</p>';
      return `<nav class="ss" aria-label="chats">${box}${hits}</nav>`;
    }
    const archived = L.sessions.filter((r) => r.archived), shown = L.sessions.filter((r) => !r.archived || S.showArchived || r.id === S.sid);
    const more = tl.archive && archived.length ? `<button class="arch" data-showarch="1">${S.showArchived ? "Hide archived" : `Archived (${archived.length})`}</button>` : "";
    // (0.13.0) a project with threads is one group: its main chat, then its threads with a dot for how each stands
    // (done ones are in the overview); the Agent chat, for everything, comes first
    const one = (r, cls = "", name = "") => `<button class="s${cls}${r.id === S.sid ? " on" : ""}" data-s="${esc(r.id)}"><span class="top">${r.role === "thread" ? window.THREADS.dot(r.state) : ""}<span class="nm">${esc(name || r.title || "New chat")}</span>${r.role !== "thread" && working.has(r.id) ? '<span class="wk" title="working">working</span>' : ""}${r.unread ? `<span class="un" title="unread">${r.unread > 99 ? "99+" : r.unread}</span>` : ""}</span><span class="ln">${r.fresh ? "fresh · " : ""}${r.project_title && !r.role ? `${esc(r.project_title)} · ` : ""}${esc(String(r.last || "").replace(/^\[[^\]]{2,80}\]\s*/, ""))}</span></button>`;
    const groups = [], inGroup = new Set();
    if (tl.agent) {
      const boss = L.sessions.find((r) => r.role === "agent"), its = shown.filter((r) => r.role === "thread" && !r.project && r.state !== "done");
      for (const r of [boss, ...L.sessions.filter((x) => x.role === "thread" && !x.project)]) if (r) inGroup.add(r.id);
      groups.push((boss ? one(boss, " boss", "Agent") : '<button class="s boss" data-boss="" title="One chat for everything: it starts threads in any project and knows how they all stand"><span class="top"><span class="nm">Agent</span></span><span class="ln">one chat for all your projects</span></button>') + its.map((r) => one(r, " thr")).join(""));
    }
    for (const p of (L.projects || []).filter((x) => x.threads)) {
      const mine = L.sessions.filter((r) => r.project === p.slug && r.role), boss = mine.find((r) => r.role === "main");
      for (const r of mine) inGroup.add(r.id);
      const live = mine.filter((r) => r.role === "thread" && (r.state !== "done" || r.id === S.sid)), most = (S.allOf || {})[p.slug] ? live.length : 8;
      groups.push(`<div class="lbl">${esc(p.title)}</div>${boss ? one(boss, " boss", "Main chat") : `<button class="s boss" data-boss="${esc(p.slug)}"><span class="top"><span class="nm">Main chat</span></span></button>`}${live.slice(0, most).map((r) => one(r, " thr")).join("")}${live.length > most ? `<button class="arch" data-allof="${esc(p.slug)}">${live.length - most} more</button>` : ""}`);
    }
    const rows = shown.filter((r) => !inGroup.has(r.id)).map((r) => one(r)).join("");
    const canNew = L.switches && L.switches.chat_sessions !== false;
    const projs = L.projects || []; // (0.10.0) a new chat can start in a project
    const pick = canNew && projs.length ? `<select class="np" data-newproj="1" aria-label="Project for a new chat" title="Start the new chat in a project (its instructions, memory and files)"><option value="">New chats: no project</option>${projs.map((p) => `<option value="${esc(p.slug)}"${p.slug === S.newProject ? " selected" : ""}>${esc(p.title)}</option>`).join("")}</select>` : "";
    return `<nav class="ss" aria-label="chats">${canNew ? `<button class="newc" data-new="1">${icon("edit")}New chat</button>${L.fresh ? `<button class="newc fresh" data-new="fresh" title="The AI gets none of your notes, memory or profile, and nothing is learned from what you say there. It can search the web.">${icon("plus")}Fresh chat</button>` : ""}` : ""}${pick}${box}${groups.join("")}<div class="lbl">Chats</div>${rows}${more}</nav>`;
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
    return `<div class="wt" role="region" aria-label="waiting for you"><h4>Waiting for you</h4>${items.map(one).join("")}</div>`; // a div: style.css hides every <section>
  }
  // (0.10.1) an AI answer as the jobs write it: "[AI · effort] what you asked" first (jobs.header) and the run receipt
  // last (jobs.receipt). Here the first becomes a quiet label and the receipt a quiet line; the words are unchanged.
  const HEAD = /^\[([^\]\n]{2,80})\][^\n]*\n+/;
  function parts(t) {
    let label = "", text = t, receipt = "";
    const h = HEAD.exec(text);
    if (h) { label = h[1]; text = text.slice(h[0].length); }
    const cut = text.lastIndexOf("\n\n"), last = cut >= 0 ? text.slice(cut + 2).trim() : "";
    if (last && last.length < 200 && !last.includes("\n") && (last.match(/ · /g) || []).length >= 2 && /\b\d+(\.\d+)?\s?(s|min)\b/.test(last)) {
      receipt = last; text = text.slice(0, cut);
    }
    return { label, text, receipt };
  }
  function msgHtml(m) {
    const you = m.from === "you", gone = !!m.deleted;
    const ack = !you && /^(On it|Working on it|Noted)[.!]?$/i.test((m.text || "").trim());
    let h = `<div class="m${you ? " you" : ""}${gone ? " gone" : ""}${ack ? " ack" : ""}${S.flash && S.flash === m.id ? " flash" : ""}" data-id="${esc(m.id)}">`;
    if (m.quote && !gone) h += `<div class="q">${esc((m.quote.from === "you" ? "you: " : "") + (m.quote.text || ""))}</div>`;
    if (m.title && !gone) h += `<div class="tt">${esc(m.title)}</div>`;
    const { label, text, receipt } = you || gone ? { label: "", text: m.text || "", receipt: "" } : parts(m.text || "");
    if (label) h += `<div class="lab">${esc(label)}</div>`;
    h += gone ? `<div class="tx">deleted</div>` : !you && mdOn() ? `<div class="tx md">${md(text)}</div>` : `<div class="tx">${rich(text)}</div>`;
    if (receipt) h += `<div class="rc">${esc(receipt)}</div>`;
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
    if (S.cmpFor === m.id) { // (0.10.0) which AIs to compare: two to five of those set up here
      h += `<div class="cmpk">${(S.list.brains || []).map((b) => `<label><input type="checkbox" data-cmpb="${esc(b.id)}"${(S.cmpPick || []).includes(b.id) ? " checked" : ""}> ${esc(b.label)}</label>`).join("")}<button data-cmpgo="${esc(m.id)}">ask these</button><button data-cmpfor="">cancel</button></div>`;
    }
    const T = S.list.tools || {}, ib = (data, ic, label) => `<button class="ib" ${data} title="${esc(label)}" aria-label="${esc(label)}">${icon(ic)}</button>`;
    const acts = gone ? "" : [
      ib(`data-copymsg="${esc(m.id)}"`, "copy", "Copy"),
      ib(`data-reply="${esc(m.id)}"`, "reply", "Reply to this"),
      againable ? ib(`data-again="${esc(m.id)}"`, "again", you ? "Ask this once more" : "Ask again (with this chat's AI as set now)") : "",
      againable && you ? ib(`data-editagain="${esc(m.id)}"`, "edit", "Change this message and ask again") : "",
      againable && you && T.compare && (S.list.brains || []).length > 1 ? ib(`data-cmpfor="${esc(m.id)}"`, "compare", "Ask two to five AIs, side by side") : "",
      !you && m.re && T.inspect ? ib(`data-inspect="${esc(m.id)}"`, "info", "What the AI was sent, and which AI answered") : "",
      T.branch ? ib(`data-branch="${esc(m.id)}"`, "branch", "Branch: a new chat from here") : "",
    ].join("");
    h += `<div class="meta"><span class="tm">${marks.join(" · ")}</span>${acts}</div></div>`;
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
    if (h) return (S.more ? '<button type="button" class="older" data-older="1">Earlier messages</button>' : "") + h;
    // (0.10.1) nothing yet: a greeting, and a few of your prompts to start from (the / picker's library)
    if (S.prompts === undefined && promptsOn()) { S.prompts = null; S.api("chat/prompts").then((r) => { S.prompts = (r && r.ok && r.prompts) || []; if (!S.msgs.length) render(); }).catch(() => { S.prompts = []; }); }
    const sugg = (S.prompts || []).slice(0, 4).map((p) => `<button data-prompt="${esc(p.name)}" title="${esc(p.description || "")}">${esc(p.title || p.name)}</button>`).join("");
    return `<div class="empty"><h2>${S.sid === "main" ? `What can ${esc(S.list.name)} do for you?` : "What are we working on?"}</h2><p>${S.sid === "main" ? "Its own messages land here too, and this chat is the same one as on your phone." : "Ask anything, drop a file, or type / for your prompts."}</p>${sugg ? `<div class="sugg">${sugg}</div>` : ""}</div>`;
  }
  function render() {
    if (!S.body || !S.body.isConnected || !S.list) return;
    const old = S.body.querySelector(".cp .log"), atEnd = !old || S.drawnSid !== S.sid || old.scrollHeight - old.scrollTop - old.clientHeight < 40;
    // (0.10.4) scrolled up to read: remember the message at the top of the view and how far below the top it sits, so
    // the redraw (every streamed chunk, message and poll) puts you back there instead of at the oldest message
    let anchor = null;
    if (old && !atEnd) {
      const top = old.getBoundingClientRect().top;
      for (const el of old.querySelectorAll(".m[data-id]")) {
        const r = el.getBoundingClientRect();
        if (r.bottom > top) { anchor = { id: el.dataset.id, off: r.top - top }; break; }
      }
    }
    const keepTop = old ? old.scrollTop : 0;
    const tk = window.THREADS ? window.THREADS.keep(S.body) : null, ovEl = S.body.querySelector(".cp .ov"), ovTop = ovEl ? ovEl.scrollTop : 0, ssEl = S.body.querySelector(".cp .ss"), ssTop = ssEl ? ssEl.scrollTop : 0;
    const ta = S.body.querySelector(".cp textarea"), draft = ta ? ta.value : "", focused = ta && document.activeElement === ta;
    const ae = S.body.querySelector(".cp .art textarea.arte"); // (0.10.1) an artifact being edited survives a redraw
    const edit = ae && S.art ? { v: ae.value, a: ae.selectionStart, b: ae.selectionEnd, f: document.activeElement === ae, i: S.art.i, n: S.art.list.length } : null;
    const s = session() || { id: "main", title: S.list.name };
    const own = s.id !== "main" && S.list.switches && S.list.switches.chat_sessions !== false;
    const projs = (S.list.projects || []);
    const pj = own && projs.length ? `<select class="pj" data-proj="1" aria-label="This chat's project" title="Which project this chat works in">${["", ...projs.map((p) => p.slug)].map((v) => `<option value="${esc(v)}"${(s.project || "") === v ? " selected" : ""}>${v ? esc((projs.find((p) => p.slug === v) || {}).title) : "No project"}</option>`).join("")}</select>` : "";
    const brains = S.list.brains || [];
    const bp = own && brains.length ? `<select class="br" data-brain="1" aria-label="Which AI answers in this chat" title="Which AI answers here (or start a message with @claude, @gemini ...)">${["", ...brains.map((b) => b.id)].map((v) => `<option value="${esc(v)}"${(s.brain || "") === v ? " selected" : ""}>${v ? esc((brains.find((b) => b.id === v) || {}).label) : "Your main AI"}</option>`).join("")}</select><select class="br" data-effort="1" aria-label="How hard it thinks" title="How hard it thinks">${["", ...effortsOf(s, brains)].map((v) => `<option value="${v}"${(s.effort || "") === v ? " selected" : ""}>${v ? `Effort: ${v}` : "Effort: auto"}</option>`).join("")}</select>${modelPick(s, brains)}` : "";
    const tl = S.list.tools || {};
    const job = S.jobs[S.sid], busy = (S.list.working || []).includes(S.sid);
    // (0.10.1) the header: the chat's name and project; everything else in one menu
    const mi = (data, ic, label, cls = "") => `<button ${data}${cls ? ` class="${cls}"` : ""}>${icon(ic)}${esc(label)}</button>`;
    const items = [
      tl.call && own ? mi('data-callabout="1"', "phone", "Call me about this") : "",
      tl.handoff && S.opts.openTerm ? mi('data-handoff="1"', "term", "Continue in a terminal") : "",
      tl.export ? mi('data-export="1"', "down", "Export as Markdown") + mi('data-print="1"', "print", "Save as PDF") + mi('data-keep="1"', "keep", "Keep in my files") : "",
    ].join("");
    const own2 = own ? [
      mi('data-rename="1"', "edit", "Rename"), mi('data-pin="1"', "pin", s.pinned ? "Unpin" : "Pin"),
      tl.threads && !s.fresh && !["main", "agent"].includes(s.role) && projs.some((p) => p.threads && p.slug !== s.project) ? mi('data-bring="1"', "branch", "Copy into a project as a thread") : "",
      tl.archive ? mi('data-arch="1"', "arch", s.archived ? "Unarchive" : "Archive") : "",
      mi('data-del="1"', "trash", "Delete", "bad"),
    ].join("") : "";
    const menu = items || own2 ? `<details class="more"><summary class="ib" title="More" aria-label="More">${icon("more")}</summary><div class="menu" role="menu">${items}${items && own2 ? "<hr>" : ""}${own2}</div></details>` : "";
    const stop = busy && job; // Send turns into Stop while the AI works on this chat
    const re = S.reply ? S.msgs.find((m) => m.id === S.reply) : null;
    S.body.innerHTML = `<div class="cp${(S.list.tools || {}).artifacts ? "" : " noart"}${overviewHtml() ? " withov" : ""}">${sessionsHtml()}<div class="th"><div class="hd" title="The same chat as in the phone app"><b>${esc(s.role === "agent" ? "Agent" : s.role === "main" ? `${s.project_title}: main chat` : s.title || "New chat")}</b>${s.role === "main" || s.role === "agent" ? "" : s.fresh ? '<span class="chip" title="The AI here has none of your notes, memory or profile, and nothing is learned from this chat.">fresh: knows nothing about you</span>' : pj || (s.project_title ? `<span class="chip">${esc(s.project_title)}</span>` : "")}<span class="sp"></span>${S.page && S.page.on && S.page.overview && !ovOpen() ? `<button class="ovb" data-ov="1">Threads${S.page.groups[0].threads.length ? ` <span class="un">${S.page.groups[0].threads.length}</span>` : ""}</button>` : ""}${menu}</div>${waitingHtml()}
      <div class="log" aria-live="polite">${threadHtml()}</div>
      <div class="in">${re ? `<div class="re">${icon("reply")}<span>Replying to: ${esc((re.text || "").slice(0, 120))}</span><button data-noreply="1">cancel</button></div>` : ""}
      <div class="pk" role="listbox" aria-label="Prompts" hidden></div>
      <form class="cmp">${trayHtml()}<textarea rows="1" aria-label="Write to ${esc(S.list.name)}" placeholder="Message ${esc(S.list.name)}"></textarea>
      <div class="cbar">${attachOn() ? `<button type="button" class="clip" data-clip="1" title="Attach pictures or files (or paste a picture, or drop files here)" aria-label="Attach pictures or files">${icon("plus")}</button>` : ""}${bp}<span class="sp"></span>${(S.list.tools || {}).voice ? `<button type="button" class="clip mic${S.rec ? " on" : ""}" data-mic="1" title="${S.rec ? "Stop and send" : "Say it (click, talk, click again)"}" aria-label="${S.rec ? "Stop and send what you said" : "Say a message"}">${icon(S.rec ? "stop" : "mic")}</button>` : ""}${stop ? `<button type="button" class="go stop" data-stopjob="${esc(job)}" title="Stop" aria-label="Stop the AI working on this chat">${icon("stop")}</button>` : `<button class="go" type="submit" title="Send (Enter)" aria-label="Send">${icon("up")}</button>`}</div></form>${attachOn() ? '<input type="file" class="pick" multiple hidden>' : ""}<div class="say"></div></div></div>${overviewHtml()}${inspectHtml()}${artHtml()}</div>`;
    if (tk) window.THREADS.restore(S.body, tk);
    for (const [sel, y] of [[".cp .ov", ovTop], [".cp .ss", ssTop]]) { const el = y && S.body.querySelector(sel); if (el) el.scrollTop = y; }
    const log = S.body.querySelector(".cp .log");
    S.drawnSid = S.sid;
    log.addEventListener("scroll", () => { if (log.scrollTop < 200) older(); }, { passive: true });
    if (S.pin) { S.pin.disconnect(); S.pin = null; }
    if (atEnd || !old) {
      log.scrollTop = log.scrollHeight;
      // maths, diagrams and pictures finish after this and grow the thread: stay at the end until you scroll away
      if (window.ResizeObserver && log.firstElementChild) {
        let pinned = true;
        log.addEventListener("scroll", () => { if (log.scrollHeight - log.scrollTop - log.clientHeight > 40) pinned = false; }, { passive: true });
        S.pin = new ResizeObserver(() => { if (pinned) log.scrollTop = log.scrollHeight; });
        for (const c of log.children) S.pin.observe(c);
      }
    } else {
      const el = anchor && [...log.querySelectorAll(".m[data-id]")].find((x) => x.dataset.id === anchor.id);
      log.scrollTop = el ? el.getBoundingClientRect().top - log.getBoundingClientRect().top + log.scrollTop - anchor.off : keepTop;
    }
    const nta = S.body.querySelector(".cp textarea");
    nta.value = draft; if (focused || re) nta.focus({ preventScroll: true });
    nta.addEventListener("keydown", keys);
    nta.addEventListener("input", promptPick);
    nta.addEventListener("input", grow); grow(); // (0.10.1) the box grows with what you write; Send waits for words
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
  // (0.10.4) the levels the chat's AI offers (Claude Code: xhigh and max too; the main AI when the chat has none)
  function effortsOf(s, brains) {
    const b = brains.find((x) => x.id === (s.brain || "")) || brains.find((x) => x.main);
    const got = (b && b.efforts) || ["low", "medium", "high"];
    return s.effort && !got.includes(s.effort) ? [...got, s.effort] : got;
  }
  function modelPick(s, brains) {
    const b = brains.find((x) => x.id === (s.brain || "")); if (!b) return "";
    const list = [...new Set([...(b.models || []), ...(s.model ? [s.model] : [])])];
    return `<select class="br" data-model="1" aria-label="Which model of that AI" title="Which model of ${esc(b.label)} (default: the one its effort picks)"><option value="">Model: by effort</option>${list.map((m) => `<option value="${esc(m)}"${s.model === m ? " selected" : ""}>${esc(m)}</option>`).join("")}<option value="\u0000other">Other model…</option></select>`;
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
  function bringHtml() { // (0.13.0) which project gets a copy of this chat as a thread
    if (!S.bring) return "";
    const s = session() || {}, to = (S.list.projects || []).filter((p) => p.threads && p.slug !== s.project);
    return `<div class="ins" role="dialog" aria-label="Copy into a project"><div class="ih"><b>Copy into which project?</b><button data-bringto="-" aria-label="Close">×</button></div><p class="d">The copy works as a thread there, with that project's instructions and files. This chat stays as it is.</p>${to.map((p) => `<button class="to" data-bringto="${esc(p.slug)}">${esc(p.title)}</button>`).join("")}</div>`;
  }
  function inspectHtml() {
    if (S.bring) return bringHtml();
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
  function grow() {
    const ta = S.body && S.body.querySelector(".cp .in textarea"); if (!ta) return;
    ta.style.height = "auto"; ta.style.height = `${Math.min(ta.scrollHeight, window.innerHeight * 0.38)}px`;
    const go = S.body.querySelector(".cp .in .go:not(.stop)");
    if (go) go.disabled = !ta.value.trim() && !S.files.length;
  }
  async function promptPick() {
    const ta = S.body.querySelector(".cp textarea"), box = S.body.querySelector(".cp .pk");
    if (!ta || !box) return;
    const m = /^\/([\w-]*)$/.exec(ta.value);
    if (!m) { box.hidden = true; S.pk = null; return; }
    if (S.prompts === undefined) {
      S.prompts = null;
      try { const r = await S.api("chat/prompts"); S.prompts = (r && r.ok && r.prompts) || []; } catch { S.prompts = []; }
    }
    if (S.cmds === undefined) { // (0.12.1, dashboard.chat_commands) every command, as the phone app's "/" list has them
      S.cmds = null;
      try { const r = await S.api("chat/commands"); S.cmds = ((r && r.ok && r.commands) || []).map((c) => ({ name: c.name, title: "", description: c.help, cmd: true })); } catch { S.cmds = []; }
    }
    const now = S.body.querySelector(".cp textarea"); if (!now || now.value !== ta.value) return;
    const want = m[1].toLowerCase(), cmd = (S.cmds || []).filter((c) => c.name.includes(want));
    cmd.sort((a, b) => b.name.startsWith(want) - a.name.startsWith(want));
    const rows = [...cmd, ...(S.prompts || []).filter((p) => p.name.includes(want) || p.title.toLowerCase().includes(want))];
    if (!rows.length) { box.hidden = true; S.pk = null; return; }
    S.pk = { rows, i: 0 };
    drawPick();
  }
  function drawPick() {
    const box = S.body.querySelector(".cp .pk"); if (!box || !S.pk) return;
    box.innerHTML = S.pk.rows.map((p, i) => `<button type="button" role="option" aria-selected="${i === S.pk.i}" class="${i === S.pk.i ? "on" : ""}" data-prompt="${esc(p.name)}"><b>/${esc(p.name)}</b> <span class="d">${esc(p.description)}</span></button>`).join("");
    box.hidden = false;
    const on = box.querySelector(".on"); if (on) on.scrollIntoView({ block: "nearest" });
  }
  async function usePrompt(name) {
    const ta = S.body.querySelector(".cp textarea"), box = S.body.querySelector(".cp .pk");
    if (S.pk && ta && (S.pk.rows.find((p) => p.name === name) || {}).cmd) { // a command: in the box, for its words or Enter
      ta.value = `/${name} `; ta.focus(); if (box) box.hidden = true; S.pk = null; grow(); return;
    }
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
      else if (e.key === "Enter" && S.pk.rows.some((p) => p.cmd && `/${p.name}` === e.target.value)) { S.body.querySelector(".cp .pk").hidden = true; S.pk = null; e.target.form.requestSubmit(); } // typed whole
      else usePrompt(S.pk.rows[S.pk.i].name);
      return;
    }
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); e.target.form.requestSubmit(); }
    else if (e.key === "Escape" && S.reply) { e.preventDefault(); S.reply = null; render(); }
  }
  async function submit(e) {
    e.preventDefault();
    if (e.target.dataset.tvForm) { await window.THREADS.submit(e.target, tctx()); return; }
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
  // (0.10.3, dashboard.chat_voice) push-to-talk: the microphone only between your two clicks, recorded here as 16 kHz
  // WAV (Web Audio, nothing fetched), sent as a voice note (Voice notes hears it: "Heard: …"), and with
  // dashboard.chat_speak the answer read aloud by one of the browser's on-device voices (never an online one)
  const TALK_MAX_S = 120;
  async function startTalk() {
    if (S.busy || S.rec) return;
    let stream;
    try { stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } }); }
    catch { say("The browser didn't let this page use the microphone.", true); return; }
    const ctx = new AudioContext(), src = ctx.createMediaStreamSource(stream), node = ctx.createScriptProcessor(4096, 1, 1);
    const rec = { stream, ctx, src, node, chunks: [], rate: ctx.sampleRate, t0: Date.now() };
    node.onaudioprocess = (e) => { rec.chunks.push(new Float32Array(e.inputBuffer.getChannelData(0))); if (Date.now() - rec.t0 > TALK_MAX_S * 1000) stopTalk(); };
    src.connect(node); node.connect(ctx.destination);
    S.rec = rec; say("Listening… click again to send."); render();
  }
  function wav(chunks, rate) { // mono float -> 16 kHz 16-bit WAV
    const n = chunks.reduce((a, c) => a + c.length, 0), all = new Float32Array(n);
    let o = 0; for (const c of chunks) { all.set(c, o); o += c.length; }
    const k = rate / 16000, m = Math.floor(n / k), buf = new ArrayBuffer(44 + m * 2), v = new DataView(buf);
    const str = (at, t) => { for (let i = 0; i < t.length; i++) v.setUint8(at + i, t.charCodeAt(i)); };
    str(0, "RIFF"); v.setUint32(4, 36 + m * 2, true); str(8, "WAVEfmt "); v.setUint32(16, 16, true); v.setUint16(20, 1, true);
    v.setUint16(22, 1, true); v.setUint32(24, 16000, true); v.setUint32(28, 32000, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true);
    str(36, "data"); v.setUint32(40, m * 2, true);
    for (let i = 0; i < m; i++) { const x = Math.max(-1, Math.min(1, all[Math.floor(i * k)])); v.setInt16(44 + i * 2, x < 0 ? x * 0x8000 : x * 0x7fff, true); }
    return new Blob([buf], { type: "audio/wav" });
  }
  async function stopTalk() {
    const rec = S.rec; if (!rec) return;
    S.rec = null;
    try { rec.node.disconnect(); rec.src.disconnect(); } catch { /* gone */ }
    for (const t of rec.stream.getTracks()) t.stop();
    try { await rec.ctx.close(); } catch { /* gone */ }
    const secs = (Date.now() - rec.t0) / 1000;
    if (secs < 0.6) { say("That was too short to hear."); render(); return; }
    const blob = wav(rec.chunks, rec.rate), f = { file: blob, name: `talk-${Date.now()}.wav`, size: blob.size, thumb: "", id: "" };
    S.busy = true; say("Sending what you said…"); render();
    let r;
    try {
      const id = await upload(f, 1, 1);
      r = await S.api("chat/send", { session: S.sid, text: "", voice: true, files: [id] });
    } catch (err) { r = { ok: false, note: (err && err.refused) || "This page lost Kurooto. Is it running?" }; }
    S.busy = false;
    if (!r.ok) { say(r.note || "That didn't go.", true); render(); return; }
    S.spoke = r.id; S.note = "";
    for (const m of r.said || []) upsert(m);
    render();
  }
  function speak(text) { // only a voice on this computer: the answer's words never go to an online voice
    const synth = window.speechSynthesis; if (!synth) return;
    const voices = synth.getVoices().filter((v) => v.localService);
    if (!voices.length) { say("This browser has no on-device voice to read it aloud."); return; }
    const div = document.createElement("div"); div.innerHTML = mdOn() ? md(text) : rich(text);
    const u = new SpeechSynthesisUtterance((div.textContent || "").slice(0, 3000));
    const lang = (navigator.language || "en").slice(0, 2);
    u.voice = voices.find((v) => v.default) || voices.find((v) => v.lang.startsWith(lang)) || voices[0];
    synth.cancel(); synth.speak(u);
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
      const hd = t.closest(".cp"), brain = hd.querySelector("select[data-brain]").value, effort = hd.querySelector("select[data-effort]").value;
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
  function upsert(m, update) {
    if (!m || !m.id || (m.session || "main") !== S.sid) return false;
    const i = S.msgs.findIndex((x) => x.id === m.id);
    if (i < 0 && update && S.more) return false; // a change to one further up, not loaded here
    if (i >= 0) S.msgs[i] = m; else S.msgs.push(m);
    return true;
  }
  async function click(e) {
    const t = e.target.closest("button, a[data-page]"); if (!t || !S.body.contains(t)) return;
    const d = t.dataset;
    const menu = t.closest("details.more"); if (menu && t.tagName === "BUTTON") menu.open = false; // a choice closes the menu
    if (window.THREADS && (d.tv || d.tvGo)) { await window.THREADS.click(t, tctx()); return; }
    if (d.ov) { setOv(d.ov === "1"); render(); return; }
    if (d.allof) { S.allOf = { ...S.allOf, [d.allof]: 1 }; render(); return; }
    if (d.boss !== undefined) { // a project's main chat, or the Agent chat, the first time it's opened
      const r = await S.api("projects/threads", { act: "main", project: d.boss });
      if (!r.ok || !r.session) { say(r.note || "It can't be opened right now.", true); return; }
      await load(false); await openThread(r.session); return;
    }
    if (d.bring) { S.bring = { sid: S.sid }; render(); return; }
    if (d.bringto) {
      const sid = S.bring && S.bring.sid; S.bring = null; if (d.bringto === "-" || !sid) { render(); return; }
      const r = await S.api("projects/threads", { act: "bring_in", project: d.bringto, session: sid });
      if (!r.ok || !r.session) { render(); say(r.note || "It couldn't be copied.", true); return; }
      await load(false); await openThread(r.session); say(r.note || ""); return;
    }
    if (d.copymsg) { // (0.10.1) a message's words, copied
      const m = S.msgs.find((x) => x.id === d.copymsg);
      try { await navigator.clipboard.writeText((m && m.text) || ""); say("Copied."); } catch { say("Couldn't copy: the browser refused the clipboard.", true); }
      return;
    }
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
      if (picked.length < 2 || picked.length > 5) { say("Pick two to five AIs.", true); return; }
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
      await openThread(d.hit, true, S.flash);
      const el = S.body.querySelector(`.cp .m[data-id="${window.CSS.escape(S.flash)}"]`); if (el) el.scrollIntoView({ block: "center" });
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
    if (d.older) { older(); return; }
    if (d.print) { // (0.10.1) a print view, formatted as here (maths too), for the browser's Print or Save as PDF
      const w = window.open("", "_blank"); // before any waiting, or the browser blocks it
      while (S.more) { const n = S.msgs.length; await older(); if (S.msgs.length === n) break; } // the whole chat
      const s = session(), title = (s && s.title) || "Chat";
      const body = S.msgs.filter((m) => !m.deleted).map((m) => {
        const you = m.from === "you", who = you ? "You" : S.list.name;
        const text = !you && mdOn() ? md(m.text || "") : rich(m.text || "");
        return `<section class="${you ? "y" : "k"}"><h4>${esc(who)} <small>${esc(dayOf(m.at || 0))} ${esc(hhmm(m.at || 0))}</small></h4><div class="tx">${text}</div></section>`;
      }).join("");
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
    if (d.mic) { if (S.rec) await stopTalk(); else await startTalk(); return; }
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
      const sid = newId(), r = await S.api("chat/op", { op: "session.new", session: sid, ...(d.new === "fresh" ? { fresh: true } : S.newProject ? { project: S.newProject } : {}) });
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
      // (0.10.3, dashboard.chat_speak) the answer to what you just said, read aloud (not the "Heard: …" line)
      if (S.spoke && m.msg.from !== "you" && m.msg.re === S.spoke && !/^Heard:/.test(m.msg.text || "") && (S.list.tools || {}).speak && !m.msg.edited) { speak(m.msg.text || ""); S.spoke = null; }
      if (upsert(m.msg, m.update)) { render(); markRead(); }
      soon();
    } else if (m.kind === "status" && S.list) {
      const w = new Set(S.list.working || []);
      if (m.state === "working") { w.add(m.session); if (m.job) S.jobs[m.session] = m.job; } else { w.delete(m.session); delete S.jobs[m.session]; delete S.streams[m.session]; }
      S.list.working = [...w]; render(); if ((S.list.tools || {}).threads) soon(); // how its thread stands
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

  window.CHATPAGE = { mount, live, md };
})();
