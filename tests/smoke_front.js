// 화면 코드가 실제 데이터로 에러 없이 그려지는지 확인 (브라우저 없이 가짜 DOM 사용)
const h = require('./harness')(process.argv[2] || require('path').join(__dirname, '..', 'web', 'data'));
const { ctx, out } = h;
const sleep = (ms) => new Promise(r => setTimeout(r, ms));
(async () => {
  await sleep(100);
  const idx = ctx.__idx(); let n = 0, bad = 0;
  const check = (label) => { n++; if (/\bundefined\b|\bNaN\b|\[object/.test(out.html)) { bad++; console.log('  ⚠', label, '→ 이상한 글자 발견:', (out.html.match(/.{20}(\bundefined\b|\bNaN\b|\[object).{20}/) || [''])[0]); } };
  ctx.__go({ sp: 'soccer' }); await sleep(10); check('soccer'); ctx.__go({ grp: 'eu' }); await sleep(10); check('eu');
  for (const p of idx.players) {
    ctx.__go({ pl: p.id, tab: 0 }); await sleep(30);
    for (let t = 0; t < 5; t++) { ctx.__upd({ tab: t }); await sleep(5); check(p.id + ' tab' + t);
      if (t === 1) { for (const ms of ['up', 'done']) { ctx.__upd({ ms }); check(p.id + ' matches ' + ms); } }
      if (t === 2) { ctx.__upd({ ct: 'nat' }); check(p.id + ' career nat'); ctx.__upd({ ct: 'club' }); }
      if (t === 3) { const P = ctx.__P[p.id]; const seasons = []; ctx.__upd({ sv: '1900' }); check(p.id + ' season bad sv'); ctx.__upd({ sv: null }); }
      if (t === 4) { for (const nw of [0, 1, 2]) { ctx.__upd({ nw }); check(p.id + ' media ' + nw); } }
    }
    const d = ctx.__P[p.id]; const ms = (d && d.matches) || [];
    for (let i = 0; i < Math.min(ms.length, 3); i++) { ctx.__go({ m: i }); await sleep(2); for (const k of ['stat', 'heat', 'shot', 'pass', 'drib', 'def', 'spray', 'zone']) { ctx.__upd({ mt: k }); check(p.id + ' match ' + i + ' ' + k); } ctx.__S().m = null; }
    ctx.__S().m = null;
  }
  console.log(`화면 ${n}개 그려봄, 문제 ${bad}개`); process.exit(bad ? 1 : 0);
})();
