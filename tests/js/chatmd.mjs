// The Chat page's formatter (static/chat.js md(), 0.10.0 dashboard.chat_markdown), for tests/unit/test_chat_page.py:
// node chatmd.mjs reads a JSON list of texts on stdin and prints the HTML md() makes of each (with the vendored KaTeX).
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const statics = path.join(here, '../../src/kurooto/web/static');
const src = fs.readFileSync(path.join(statics, 'chat.js'), 'utf8');
const a = src.indexOf('  function md(text) {'), b = src.indexOf('  let mathAsked = false;');
if (a < 0 || b < a) throw new Error('md() not found in chat.js');
globalThis.window = { katex: createRequire(import.meta.url)(path.join(statics, 'vendor/katex/katex.min.js')) };
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const mathWanted = () => {};
const md = (0, eval)(`(function (esc, mathWanted) { return ${src.slice(a, b).trim()}; })`)(esc, mathWanted);
const texts = JSON.parse(fs.readFileSync(0, 'utf8'));
console.log(JSON.stringify(texts.map((t) => md(t))));
