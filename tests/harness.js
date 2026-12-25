// 브라우저 없이 화면 코드를 돌리는 가짜 DOM 도구
const fs = require('fs'), path = require('path'), vm = require('vm');
const root = path.resolve(__dirname, '..');
module.exports = function (dataDir) {
const out = { html: '' };
const hist = [];
const ctx = {
  console, Promise, setTimeout, Date, JSON, Math, encodeURIComponent, isNaN, Number, String, Object, Array, RegExp,
  window: { scrollTo() {}, addEventListener() {} },
  document: { getElementById: () => ({ set innerHTML(v) { out.html = v; }, get innerHTML() { return out.html; } }) },
  history: { state: null, pushState(s) { hist.push(s); this.state = s; }, replaceState(s) { this.state = s; }, back() {} },
  fetch: (u) => { const f = path.join(dataDir, u.split('?')[0].replace('./data/', '')); return fs.existsSync(f) ? Promise.resolve({ ok: true, json: () => Promise.resolve(JSON.parse(fs.readFileSync(f, 'utf8'))) }) : Promise.resolve({ ok: false, status: 404 }); },
};
ctx.self = ctx; vm.createContext(ctx);
for (const f of ['charts.js', 'photos.js', 'app.js']) vm.runInContext(fs.readFileSync(path.join(root, 'web', f), 'utf8').replace(/^'use strict';/, ''), ctx, { filename: f });
vm.runInContext('globalThis.__go=go;globalThis.__upd=upd;globalThis.__S=()=>S;globalThis.__idx=()=>IDX;globalThis.__P=PCACHE;', ctx);

return { ctx, out, sleep: (ms) => new Promise(r => setTimeout(r, ms)) };
};
