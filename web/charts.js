'use strict';
/* 경기장 그림(SVG) 그리기. 데이터가 없으면 null 을 돌려줘서 화면에서 안내 문구를 보여줘요.
   좌표 약속
   - 축구: x, y 모두 0~100 (x: 공격 방향이 오른쪽, y: 위→아래)
   - 야구: MLB 좌표(타구 coordX/coordY, 투구 pX/pZ 피트)
   - 농구: NBA 좌표(LOC_X -250~250, LOC_Y -52~420, 골대가 (0,0)) */
var Charts = (function () {
  function r1(n) { return Math.round(n * 10) / 10; }
  function num(v) { return typeof v === 'number' && isFinite(v); }
  var NS = 'xmlns="http://www.w3.org/2000/svg"';

  // ---------- 축구 ----------
  function pitchLines() {
    return '<g fill="none" stroke="#8a9a90" stroke-width=".4"><rect x=".2" y=".2" width="104.6" height="67.6"/>' +
      '<path d="M52.5 .2V67.8"/><circle cx="52.5" cy="34" r="9.15"/>' +
      '<rect x=".2" y="13.85" width="16.5" height="40.3"/><rect x=".2" y="24.85" width="5.5" height="18.3"/>' +
      '<rect x="88.3" y="13.85" width="16.5" height="40.3"/><rect x="99.3" y="24.85" width="5.5" height="18.3"/></g>';
  }
  function pitch(inner, half, defs) {
    return '<svg class="cv" ' + NS + ' viewBox="' + (half ? '52 0 53 68' : '0 0 105 68') + '">' + (defs || '') +
      '<rect x="0" y="0" width="105" height="68" fill="#c9e7be"/>' + pitchLines() + inner + '</svg>';
  }
  function xy(p) { return Array.isArray(p) ? [p[0], p[1]] : [p.x, p.y]; }
  function X(x) { return r1(x * 1.05); }
  function Y(y) { return r1(y * 0.68); }

  function heat(points) {
    var pts = (points || []).filter(function (p) { var a = xy(p); return num(a[0]) && num(a[1]); });
    if (!pts.length) return null;
    var W = 21, H = 14, g = [], i, cx, cy;
    for (i = 0; i < W * H; i++) g.push(0);
    pts.forEach(function (p) {
      var a = xy(p);
      cx = Math.min(W - 1, Math.max(0, Math.floor(a[0] / 100 * W)));
      cy = Math.min(H - 1, Math.max(0, Math.floor(a[1] / 100 * H)));
      g[cy * W + cx] += 1;
    });
    var b = g.slice(), dx, dy;
    for (cy = 0; cy < H; cy++) for (cx = 0; cx < W; cx++) {
      var s = 0;
      for (dy = -1; dy <= 1; dy++) for (dx = -1; dx <= 1; dx++) {
        var nx = cx + dx, ny = cy + dy;
        if (nx >= 0 && nx < W && ny >= 0 && ny < H) s += g[ny * W + nx] * (dx === 0 && dy === 0 ? 2 : 1);
      }
      b[cy * W + cx] = s;
    }
    var max = Math.max.apply(null, b) || 1, out = '';
    for (cy = 0; cy < H; cy++) for (cx = 0; cx < W; cx++) {
      var v = b[cy * W + cx] / max;
      if (v < 0.06) continue;
      var col = v < 0.4 ? '#fde047' : v < 0.7 ? '#fb923c' : '#ef4444';
      out += '<rect x="' + r1(cx * 105 / W) + '" y="' + r1(cy * 68 / H) + '" width="' + r1(105 / W + .2) + '" height="' + r1(68 / H + .2) +
        '" fill="' + col + '" opacity="' + r1(0.25 + 0.65 * v) + '"/>';
    }
    var defs = '<defs><filter id="hb"><feGaussianBlur stdDeviation="2.4"/></filter></defs>';
    return pitch('<g filter="url(#hb)">' + out + '</g>', false, defs);
  }

  var SHOT_COL = { goal: '#16a34a', on: '#2563eb', off: '#ef4444', block: '#9ca3af' };
  function shots(list, filter) {
    var a = (list || []).filter(function (s) { return num(s.x) && num(s.y); });
    if (!a.length) return null;
    var out = '';
    a.forEach(function (s) {
      if (filter && filter !== 'all' && s.r !== filter) return;
      var rad = r1(1.1 + Math.min(0.6, (s.xg || 0.05)) * 5);
      out += '<circle cx="' + X(s.x) + '" cy="' + Y(s.y) + '" r="' + rad + '" fill="' + (SHOT_COL[s.r] || '#9ca3af') +
        '" fill-opacity=".55" stroke="' + (s.r === 'goal' ? '#064e3b' : '#fff') + '" stroke-width="' + (s.r === 'goal' ? .6 : .3) + '"/>';
    });
    return pitch(out, true);
  }

  function passes(list, filter) {
    var a = (list || []).filter(function (p) { return num(p.x) && num(p.y) && num(p.ex) && num(p.ey); });
    if (!a.length) return null;
    var defs = '<defs><marker id="ar" markerWidth="4" markerHeight="4" refX="3" refY="2" orient="auto"><path d="M0 0L4 2L0 4Z" fill="context-stroke"/></marker></defs>';
    var out = '';
    a.forEach(function (p) {
      var kind = p.k ? 'key' : (p.ok ? 'ok' : 'fail');
      if (filter && filter !== 'all') {
        if (filter === 'long' ? !p.l : (filter !== kind)) return;
      }
      var col = kind === 'key' ? '#2563eb' : kind === 'ok' ? '#16a34a' : '#dc2626';
      out += '<line x1="' + X(p.x) + '" y1="' + Y(p.y) + '" x2="' + X(p.ex) + '" y2="' + Y(p.ey) + '" stroke="' + col +
        '" stroke-width="' + (kind === 'key' ? .8 : .5) + '" marker-end="url(#ar)" opacity=".85"/>';
    });
    return pitch(out, false, defs);
  }

  // 드리블/수비처럼 점으로 찍는 종류. cmap: {종류:{c:색, l:이름}}
  function dots(list, cmap, filter) {
    var a = (list || []).filter(function (p) { return num(p.x) && num(p.y); });
    if (!a.length) return null;
    var out = '';
    a.forEach(function (p) {
      if (filter && filter !== 'all' && p.t !== filter) return;
      var c = (cmap[p.t] && cmap[p.t].c) || '#6b7280';
      out += '<circle cx="' + X(p.x) + '" cy="' + Y(p.y) + '" r="1.5" fill="' + c + '" stroke="#fff" stroke-width=".4"/>';
    });
    return pitch(out, false);
  }

  // ---------- 야구 ----------
  function sprayKind(e) {
    e = String(e || '');
    if (/home run/i.test(e)) return 'hr';
    if (/^(single|double|triple)$/i.test(e)) return 'hit';
    if (/\bDP\b|triple play/i.test(e)) return 'dp';
    if (/out|double play|forceout|fielder|sac|error/i.test(e)) return 'out';
    return 'dp';
  }
  var HIT_COL = function (e) {
    var k = sprayKind(e);
    if (k === 'hr') return '#dc2626';
    if (k === 'hit') return '#16a34a';
    if (k === 'out') return '#9ca3af';
    return '#2563eb'; // 병살타(Grounded Into DP) / 삼중살(Triple Play) 등
  };
  function spray(list, filter) {
    var a = (list || []).filter(function (h) { return num(h.x) && num(h.y); });
    if (!a.length) return null;
    var out = '<svg class="cv" ' + NS + ' viewBox="0 10 250 205"><rect x="0" y="10" width="250" height="205" fill="#e8f1e4"/>' +
      '<path d="M125.4 199 L19.4 93 A150 150 0 0 1 231.4 93 Z" fill="#c9e7be" stroke="#8a9a90" stroke-width="1"/>' +
      '<circle cx="125.4" cy="174.8" r="38" fill="#e7d3a8" opacity=".6"/>' +
      '<path d="M125.4 199 L150.9 173.5 L125.4 148.1 L99.9 173.5 Z" fill="none" stroke="#fff" stroke-width="1.5"/>';
    a.forEach(function (h) {
      var e = h.e || '';
      if (filter && filter !== 'all') {
        if (sprayKind(e) !== filter) return;
      }
      out += '<circle cx="' + r1(h.x) + '" cy="' + r1(h.y) + '" r="4.2" fill="' + HIT_COL(e) + '" fill-opacity=".8" stroke="#fff" stroke-width=".8"/>';
    });
    return out + '</svg>';
  }

  function pitchKind(code) {
    if (code === 'B' || code === '*B') return 'ball';
    if (code === 'C') return 'called';
    if (code === 'S' || code === 'W' || code === 'M' || code === 'T' || code === 'L') return 'swing';
    if (code === 'F') return 'foul';
    if (code === 'X' || code === 'D' || code === 'E') return 'inplay';
    return 'other';
  }
  var PITCH_COL = { B: '#2563eb', C: '#dc2626', S: '#7f1d1d', F: '#ca8a04', X: '#16a34a', D: '#16a34a', E: '#16a34a' };
  function zone(list, z, filter) {
    var a = (list || []).filter(function (p) { return num(p.x) && num(p.z); });
    if (!a.length) return null;
    var top = (z && num(z.top)) ? z.top : 3.5, bot = (z && num(z.bot)) ? z.bot : 1.5, hw = 0.83;
    var h = top - bot, out = '<svg class="cv sq" ' + NS + ' viewBox="-2 0 4 4.6"><rect x="-2" y="0" width="4" height="4.6" fill="#f3f4f6"/>';
    function Yz(zz) { return r1(4.2 - (zz - 0.3)); }
    out += '<rect x="' + (-hw) + '" y="' + Yz(top) + '" width="' + (2 * hw) + '" height="' + r1(h) + '" fill="#fff" stroke="#6b7280" stroke-width=".04"/>';
    [1, 2].forEach(function (i) {
      out += '<line x1="' + r1(-hw + 2 * hw * i / 3) + '" y1="' + Yz(top) + '" x2="' + r1(-hw + 2 * hw * i / 3) + '" y2="' + Yz(bot) + '" stroke="#d1d5db" stroke-width=".02"/>' +
        '<line x1="' + (-hw) + '" y1="' + r1(Yz(top) + h * i / 3) + '" x2="' + hw + '" y2="' + r1(Yz(top) + h * i / 3) + '" stroke="#d1d5db" stroke-width=".02"/>';
    });
    a.forEach(function (p) {
      if (filter && filter !== 'all' && pitchKind(p.c) !== filter) return;
      out += '<circle cx="' + r1(p.x) + '" cy="' + Yz(p.z) + '" r=".1" fill="' + (PITCH_COL[p.c] || '#6b7280') + '" fill-opacity=".8" stroke="#fff" stroke-width=".02"/>';
    });
    return out + '</svg>';
  }

  // ---------- 농구 ----------
  function court(list, filter) {
    var a = (list || []).filter(function (s) { return num(s.x) && num(s.y); });
    if (!a.length) return null;
    var out = '<svg class="cv sq" ' + NS + ' viewBox="-250 -52 500 478"><rect x="-250" y="-52" width="500" height="478" fill="#f1e3c6"/>' +
      '<g fill="none" stroke="#7c6a4a" stroke-width="2"><rect x="-250" y="-47.5" width="500" height="470"/><rect x="-80" y="-47.5" width="160" height="190"/>' +
      '<circle cx="0" cy="142.5" r="60"/><path d="M-40 0 A40 40 0 0 0 40 0"/><circle cx="0" cy="0" r="7.5"/><path d="M-30 -7.5 H30"/>' +
      '<path d="M-220 -47.5 V92.5 A237.5 237.5 0 0 0 220 92.5 V-47.5"/></g>';
    a.forEach(function (s) {
      if (filter && filter !== 'all') {
        if (filter === 'made' ? !s.m : filter === 'miss' ? s.m : (filter === '3' ? s.t !== 3 : s.t !== 2)) return;
      }
      if (s.m) out += '<circle cx="' + r1(s.x) + '" cy="' + r1(s.y) + '" r="7" fill="#16a34a" fill-opacity=".75" stroke="#fff" stroke-width="1"/>';
      else out += '<path d="M' + r1(s.x - 5) + ' ' + r1(s.y - 5) + 'l10 10m0 -10l-10 10" stroke="#dc2626" stroke-width="2.4" opacity=".8"/>';
    });
    return out + '</svg>';
  }

  return { heat: heat, shots: shots, passes: passes, dots: dots, spray: spray, zone: zone, court: court, pitchKind: pitchKind };
})();
if (typeof module !== 'undefined') module.exports = Charts;
