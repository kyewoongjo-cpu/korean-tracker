'use strict';

var IDX = null;
var PCACHE = {};
var SCACHE = {};

var SPORT_NAME = { soccer: '⚽ 축구', baseball: '⚾ 야구', basketball: '🏀 농구' };
var SPORT_GROUPS = {
  soccer: [['eu', '유럽'], ['us', '미국']],
  baseball: [['mlb', '메이저리그 (MLB)'], ['milb', '마이너리그 (MiLB)']],
  basketball: [['nba', 'NBA'], ['gl', 'G리그']]
};
var COUNTRY_KO = {
  England: '잉글랜드', Spain: '스페인', Germany: '독일', Italy: '이탈리아', France: '프랑스',
  Portugal: '포르투갈', Belgium: '벨기에', Netherlands: '네덜란드', Scotland: '스코틀랜드',
  Turkey: '튀르키예', Austria: '오스트리아', Switzerland: '스위스', Denmark: '덴마크',
  Norway: '노르웨이', Sweden: '스웨덴', Greece: '그리스', 'Czech Republic': '체코',
  'Czech-Republic': '체코', Croatia: '크로아티아', Poland: '폴란드', USA: '미국'
};

function esc(s) {
  return String(s == null ? '' : s)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}
function safeUrl(u) {
  if (!u || typeof u !== 'string') return null;
  var t = u.trim();
  return /^https?:\/\//i.test(t) ? t : null;
}
function val(x, suf) {
  if (x === null || x === undefined || x === '') return '-';
  return esc(String(x)) + (suf || '');
}
function pct(x) {
  if (x === null || x === undefined || x === '') return '-';
  var n = Number(x);
  if (isNaN(n)) return '-';
  return (n <= 1 ? (n * 100).toFixed(1) : n.toFixed(1)) + '%';
}
function fmtDate(iso) {
  if (!iso) return '';
  var d = new Date(iso);
  if (isNaN(d.getTime())) return String(iso).slice(0, 10);
  var y = d.getFullYear(), m = String(d.getMonth() + 1).padStart(2, '0'), day = String(d.getDate()).padStart(2, '0');
  return y + '.' + m + '.' + day;
}
function fmtKST(iso) {
  if (!iso) return '-';
  var d = new Date(iso);
  if (isNaN(d.getTime())) return esc(iso);
  var t = d.toLocaleString('ko-KR', { timeZone: 'Asia/Seoul', month: '2-digit', day: '2-digit', weekday: 'short', hour: '2-digit', minute: '2-digit', hour12: false });
  var days = Math.ceil((d.getTime() - Date.now()) / 86400000);
  return t + ' (한국)' + (days > 0 && days < 60 ? ' · D-' + days : '');
}
function fmtHeight(h) {
  if (h === null || h === undefined || h === '') return null;
  if (typeof h === 'number' && isFinite(h)) {
    return (h < 3 ? Math.round(h * 100) : Math.round(h)) + 'cm';
  }
  var s = String(h).trim();
  if (/cm$/i.test(s)) return s;
  var m = s.match(/^(\d+)\s*['\-]\s*(\d+)\s*"?$/);
  if (m) return Math.round(((+m[1]) * 12 + (+m[2])) * 2.54) + 'cm';
  var num = Number(s);
  if (isFinite(num) && num > 0) return (num < 3 ? Math.round(num * 100) : Math.round(num)) + 'cm';
  return s;
}
function avatarHtml(p, big) {
  var u = p && safeUrl(p.photo);
  var ch = esc(String((p && (p.name || p.nameEn)) || '?').trim().charAt(0));
  var cls = big ? 'avatar' : 'thumb-av';
  var icls = big ? 'av-init lg' : 'av-init';
  if (u) {
    return '<img class="' + cls + '" src="' + esc(u) + '" alt="" onerror="var s=document.createElement(\'span\');s.className=\'' + icls + '\';s.textContent=\'' + ch + '\';this.replaceWith(s)">';
  }
  return '<span class="' + icls + '">' + ch + '</span>';
}
function fmtDateTime(iso) {
  if (!iso) return '-';
  var d = new Date(iso);
  if (isNaN(d.getTime())) return esc(iso);
  return d.toLocaleString('ko-KR', { timeZone: 'Asia/Seoul', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false }) + ' (한국)';
}
function badge(x) {
  if (x === null || x === undefined || isNaN(Number(x))) return '';
  var n = Number(x);
  var c = n >= 7 ? 'g' : n >= 6.5 ? 'y' : 'o';
  return '<span class="rt ' + c + '">' + n.toFixed(2).replace(/\.00$/, '.0') + '</span>';
}
function isPitcher(info) {
  var p = String((info && (info.positionName || info.pos)) || '').toLowerCase();
  return p.indexOf('pitch') >= 0 || p === 'p' || p === 'rp' || p === 'sp' || p === '투수';
}
function leagueLabel(key, fallback) {
  if (IDX && IDX.leagues) {
    var f = IDX.leagues.filter(function(l) { return l.key === key; })[0];
    if (f) return f.name;
  }
  return fallback || key || '-';
}
function countryKo(c) { return COUNTRY_KO[c] || c || '-'; }
function players() { return (IDX && IDX.players) || []; }
function playerSum(id) { return players().filter(function(p) { return p.id === id; })[0] || null; }

function loadJson(url) {
  return fetch(url + '?t=' + Math.floor(Date.now() / 60000), { cache: 'no-store' })
    .then(function(r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); });
}
function ensurePlayer(id) {
  if (PCACHE[id]) return Promise.resolve(PCACHE[id]);
  return loadJson('./data/players/' + encodeURIComponent(id) + '.json')
    .then(function(d) { PCACHE[id] = d; return d; })
    .catch(function() { PCACHE[id] = { _err: true }; return PCACHE[id]; });
}
function ensureStandings(lgKey) {
  if (!lgKey) return Promise.resolve(null);
  if (SCACHE[lgKey]) return Promise.resolve(SCACHE[lgKey]);
  return loadJson('./data/standings/' + encodeURIComponent(lgKey) + '.json')
    .then(function(d) { SCACHE[lgKey] = d; return d; })
    .catch(function() { SCACHE[lgKey] = { _err: true }; return SCACHE[lgKey]; });
}

var S0 = { sp: null, grp: null, country: null, stLg: null, stMode: 'default', pl: null, tab: 0, m: null, nw: 0, ms: 'done', ct: 'club', sv: null, sc: 'all', mt: 'stat', cf: 'all', mc: 'all', view: null, trSp: null, trSe: null, trCat: 'all', liveSp: 'all', favSp: 'all', d: 0 };
var S = JSON.parse(JSON.stringify(S0));
var LASTKEY = '';

function copyState() { return JSON.parse(JSON.stringify(S)); }
function resetSub() { S.tab = 0; S.nw = 0; S.ms = 'done'; S.ct = 'club'; S.sv = null; S.sc = 'all'; S.mt = 'stat'; S.cf = 'all'; S.mc = 'all'; }
function goHome() {
  var next = JSON.parse(JSON.stringify(S0));
  next.d = (S.d || 0) + 1;
  S = next;
  try { history.pushState(copyState(), ''); } catch (e) { /* 무시 */ }
  refresh();
}

/* 화면 이동(깊이가 늘어남): 폰의 뒤로가기 버튼으로 한 단계씩 돌아올 수 있게 브라우저 기록에 쌓아요 */
function go(o) {
  var newPl = o.pl !== undefined && o.pl !== S.pl;
  for (var k in o) S[k] = o[k];
  if (newPl) { resetSub(); if (o.tab !== undefined) S.tab = o.tab; if (o.nw !== undefined) S.nw = o.nw; }
  if (o.m !== undefined && o.m !== null) { S.mt = 'stat'; S.cf = 'all'; }
  S.d = (S.d || 0) + 1;
  try { history.pushState(copyState(), ''); } catch (e) { /* 무시 */ }
  refresh();
}
function set(o) { go(o); }
/* 같은 화면 안에서 탭·필터만 바꿀 때(기록을 쌓지 않음) */
function upd(o) {
  for (var k in o) S[k] = o[k];
  if (o.sv !== undefined && o.sc === undefined) S.sc = 'all';
  if (o.mt !== undefined && o.cf === undefined) S.cf = 'all';
  try { history.replaceState(copyState(), ''); } catch (e) { /* 무시 */ }
  refresh();
}
function back() {
  if (S.d > 0) { history.back(); return; }
  if (S.m !== null) S.m = null;
  else if (S.stLg) S.stLg = null;
  else if (S.pl) { S.pl = null; resetSub(); }
  else if (S.country) S.country = null;
  else if (S.grp) S.grp = null;
  else if (S.sp) S.sp = null;
  else if (S.view) S.view = null;
  try { history.replaceState(copyState(), ''); } catch (e) { /* 무시 */ }
  refresh();
}
window.addEventListener('popstate', function(e) {
  S = (e.state && typeof e.state === 'object') ? e.state : JSON.parse(JSON.stringify(S0));
  refresh();
});
function act(o) { return 'onclick="upd(' + esc(JSON.stringify(o)) + ')"'; }

function refresh() {
  if (!IDX) return;
  var p = S.pl ? playerSum(S.pl) : null;
  var missing = (S.pl && (!PCACHE[S.pl] || (p && p.leagueKey && !SCACHE[p.leagueKey]))) || (S.stLg && !SCACHE[S.stLg]);
  if (missing) {
    render('<div class="hd"><button class="bk" onclick="back()">‹ 뒤로</button><h1>불러오는 중…</h1></div><div class="loading">데이터를 불러오는 중…</div>');
    var tasks = [];
    if (S.pl && (!PCACHE[S.pl] || (p && p.leagueKey && !SCACHE[p.leagueKey]))) tasks.push(ensurePlayer(S.pl));
    if (S.pl && p && p.leagueKey && !SCACHE[p.leagueKey]) tasks.push(ensureStandings(p.leagueKey));
    if (S.stLg && !SCACHE[S.stLg]) tasks.push(ensureStandings(S.stLg));
    Promise.all(tasks).then(draw);
  } else draw();
}

function head(title, sub, opts) {
  opts = opts || {};
  var h = '<div class="hd"><div class="hd-top"><div class="hd-top-l"><button class="bk" onclick="back()">‹ 뒤로</button><button class="bk" onclick="goHome()">🏠 처음</button></div><span id="hd-r"></span></div>';
  if (opts.photo !== undefined) {
    h += '<div class="hd-row">' + avatarHtml(opts, true) + '<div><h1>' + esc(title) + '</h1><p style="margin:2px 0 0">' + sub + '</p></div></div>';
  } else {
    h += '<h1>' + esc(title) + '</h1><p>' + sub + '</p>';
  }
  if (opts.tabs) {
    var hasLive = false;
    if (S.pl && typeof liveItemsForPlayer === 'function') {
      hasLive = liveItemsForPlayer(playerSum(S.pl) || {}, PCACHE[S.pl]).some(function (x) { return x.live; });
    }
    h += '<div class="tabs">';
    ['상세정보', '경기', '커리어', '시즌', '매체', '라이브'].forEach(function(x, i) {
      var extra = (i === 5 && hasLive) ? '<span class="dot-live"></span>' : '';
      h += '<button class="tb ' + (S.tab === i ? 'on' : '') + '" ' + act({ tab: i }) + '>' + x + extra + '</button>';
    });
    h += '</div>';
  }
  return h + '</div>';
}

function render(html) { document.getElementById('app').innerHTML = html; Photos.fill(); }

function draw() {
  if (!IDX) return;
  var key = [S.sp, S.grp, S.country, S.stLg, S.pl, S.m, S.tab, S.mt, S.view, S.trSp, S.trSe, S.trCat, S.liveSp, S.favSp].join('|');
  if (key !== LASTKEY) { window.scrollTo(0, 0); LASTKEY = key; }
  var h;
  if (S.m !== null) h = viewMatch();
  else if (S.stLg) h = viewStandings();
  else if (S.pl) h = viewPlayer();
  else if (S.view === 'transfers') h = viewTransfers();
  else if (S.sp) {
    h = viewSport();
    if (!S.grp && !S.country) {
      h = h.replace('<div class="pad">', '<div class="pad">' + transferEntryCard(S.sp));
      var lastDiv = h.lastIndexOf('</div>');
      if (lastDiv >= 0) h = h.slice(0, lastDiv) + standingsList(S.sp) + h.slice(lastDiv);
    }
  }
  else if (S.view === 'live' && typeof viewLive === 'function') h = viewLive();
  else if (S.view === 'fav' && typeof viewFav === 'function') h = viewFav();
  else h = viewHome();
  render(h);
}

function sportStatusBanner(sp) {
  var st = (IDX && IDX.status && IDX.status[sp]) || null;
  if (!st || st.ok) return '';
  var msg = st.error ? String(st.error) : '일시적인 오류가 있었어요.';
  if (msg.toLowerCase().indexOf('suspended') >= 0) {
    return '<div class="warn">⚠ 축구 데이터 수집이 멈췄어요: API-Football 계정이 정지된 상태예요. (대시보드·이메일 확인 필요)' + (st.lastOk ? '<br>마지막 성공: ' + fmtDateTime(st.lastOk) : '') + '</div>';
  }
  if (msg.indexOf('2022 to 2024') >= 0) {
    return '<div class="warn">⚠ API-Football 무료 플랜은 2022~2024 시즌만 조회할 수 있어 2026/27 실시간 축구 데이터는 아직 비어 있어요. (유료 전환 시 자동 수집됩니다)</div>';
  }
  return '<div class="warn">⚠ 최근 수집 실패: ' + esc(msg.slice(0, 120)) + (st.lastOk ? '<br>마지막 성공: ' + fmtDateTime(st.lastOk) : '') + '</div>';
}

function viewHome() {
  var list = players();
  var h = '<div class="pad"><h2 style="margin:18px 0 4px;font-size:24px">해외파 코리안</h2>';
  h += '<p class="note">마지막 갱신: ' + fmtDateTime(IDX.updated) + '</p>';
  ['soccer', 'baseball', 'basketball'].forEach(function(sp) {
    var cnt = list.filter(function(p) { return p.sport === sp; }).length;
    var st = (IDX.status && IDX.status[sp]) || {};
    var sub = cnt + '명';
    if (cnt === 0 && st.ok === false) sub = '수집 제한/오류';
    h += '<button class="card big" onclick="set({sp:\'' + sp + '\',grp:null,country:null})"><span>' + SPORT_NAME[sp] + '</span><span style="font-size:15px;font-weight:500;color:var(--sub)">' + sub + ' ›</span></button>';
  });
  var failed = ['soccer', 'baseball', 'basketball'].filter(function(sp) {
    return IDX.status && IDX.status[sp] && IDX.status[sp].ok === false;
  });
  if (failed.length) {
    failed.forEach(function(sp) { h += sportStatusBanner(sp); });
  }
  h += '<p class="foot">데이터가 없는 항목은 "-"로 표시하며 가짜 수치를 만들지 않습니다.</p></div>';
  return h;
}

var LG_ORDER = { mlb: 0, 'milb-11': 1, 'milb-12': 2, 'milb-13': 3, 'milb-14': 4, 'milb-16': 5, nba: 0, gl: 1 };
var LEVEL_ORDER = { 'MLB': 0, '트리플A': 1, '더블A': 2, '하이A': 3, '싱글A': 4, '루키': 5 };
function soccerTier(key, name) {
  if (IDX && IDX.leagues) {
    var f = IDX.leagues.filter(function (l) { return l.key === key; })[0];
    if (f && f.tier) return f.tier;
  }
  var k = String(key || '').toLowerCase(), n = String(name || '').toLowerCase();
  if (/^(fd-(pl|pd|bl1|sa|fl1|ded|ppl))$/.test(k)) return 1;
  if (k === 'fd-elc' || /championship|segunda|2\. bundesliga|serie b|ligue 2|eerste|challenger|1\. lig|liga portugal 2|usl championship|division 1/.test(n)) return 2;
  if (/league one|3\. liga|national 1|serie c|primera rfef|usl league one/.test(n)) return 3;
  if (/regionalliga|oberliga|league two/.test(n)) return 4;
  if (/premier league|la liga|bundesliga|serie a|ligue 1|eredivisie|primeira liga|pro league|superliga|premiership|süper lig|major league soccer|mls|eliteserien|allsvenskan|ekstraklasa|hnl|czech liga|super league/.test(n)) return 1;
  return 9;
}
function lgRank(k, name) {
  if (LG_ORDER[k] !== undefined) return LG_ORDER[k];
  return soccerTier(k, name);
}
function lvRank(lv) { return LEVEL_ORDER[lv] !== undefined ? LEVEL_ORDER[lv] : 99; }

function viewSport() {
  var sp = S.sp;
  var list = players().filter(function(p) { return p.sport === sp; });
  if (!S.grp) {
    var h = head(SPORT_NAME[sp], '지역 · 리그 선택') + '<div class="pad">';
    h += sportStatusBanner(sp);
    (SPORT_GROUPS[sp] || []).forEach(function(g) {
      var cnt = list.filter(function(p) { return p.group === g[0]; }).length;
      h += '<button class="card" onclick="set({grp:\'' + g[0] + '\',country:null})"><span><b>' + esc(g[1]) + '</b></span><span style="color:var(--sub)">' + cnt + '명 ›</span></button>';
    });
    return h + '</div>';
  }

  var grpList = list.filter(function(p) { return p.group === S.grp; });
  var grpName = (SPORT_GROUPS[sp].filter(function(g) { return g[0] === S.grp; })[0] || [S.grp, S.grp])[1];

  if (sp === 'soccer' && S.grp === 'eu' && !S.country) {
    var h = head('유럽 축구', '나라별 한국 선수') + '<div class="pad">';
    h += sportStatusBanner(sp);
    var cMap = {};
    grpList.forEach(function(p) { cMap[p.country] = (cMap[p.country] || 0) + 1; });
    var countries = Object.keys(cMap).sort(function(a, b) { return cMap[b] - cMap[a]; });
    if (!countries.length) {
      h += '<div class="empty">현재 수집된 유럽 한국 선수가 없어요.</div>';
    } else {
      countries.forEach(function(c) {
        h += '<button class="card" onclick="set({country:\'' + esc(c) + '\'})"><span><b>' + esc(countryKo(c)) + '</b></span><span style="color:var(--sub)">' + cMap[c] + '명 ›</span></button>';
      });
    }
    return h + '</div>';
  }

  var filtered = S.country ? grpList.filter(function(p) { return p.country === S.country; }) : grpList;
  var title = S.country ? countryKo(S.country) : grpName;
  var h = head(title, '한국 선수 ' + filtered.length + '명') + '<div class="pad">';
  h += sportStatusBanner(sp);

  // 축구 나라 화면 맨 위: 이 나라의 한국 선수가 속한 리그 순위표 바로가기
  if (sp === 'soccer' && S.country) {
    var cStKeys = {};
    filtered.forEach(function(p) { if (p.leagueKey) cStKeys[p.leagueKey] = p.leagueName || leagueLabel(p.leagueKey); });
    var available = (IDX.standingsList || []).filter(function(x) { return x.sport === 'soccer' && cStKeys[x.key]; });
    available.sort(function(a, b) { return lgRank(a.key, a.name) - lgRank(b.key, b.name); });
    if (available.length) {
      h += '<div class="lg"><span>리그 순위표</span></div>';
      available.forEach(function(x) {
        h += '<button class="card" onclick="set({stLg:\'' + esc(x.key) + '\',stMode:\'default\'})"><span><b>' + esc(x.name) + ' 순위표</b></span><span style="color:var(--sub)">›</span></button>';
      });
    }
  }

  if (!filtered.length) {
    var emptyMsg = '현재 확인된 한국 선수가 없어요.';
    if (sp === 'basketball' && S.grp === 'nba') {
      emptyMsg = '현재 NBA 로스터에 확인된 한국 선수가 없어요.<br>이현중 선수는 G리그에서 뛰고 있어요.';
    }
    h += '<div class="empty">' + emptyMsg + '</div>';
    if (S.grp === 'nba' || S.grp === 'gl' || S.grp === 'mlb') {
      h += '<button class="card" onclick="set({stLg:\'' + esc(S.grp) + '\',stMode:\'default\'})"><span>' + esc(grpName) + ' 전체 순위표 보기</span><span>›</span></button>';
    }
    return h + '</div>';
  }

  // Group by leagueKey (상위리그부터 정렬)
  var byLg = {}, order = [];
  filtered.forEach(function(p) {
    var k = p.leagueKey || 'etc';
    if (!byLg[k]) { byLg[k] = { name: p.leagueName || leagueLabel(k), items: [] }; order.push(k); }
    byLg[k].items.push(p);
  });
  order.sort(function(a, b) { return lgRank(a, byLg[a].name) - lgRank(b, byLg[b].name); });
  order.forEach(function(lk) {
    var g = byLg[lk];
    h += '<div class="lg"><span>' + esc(g.name) + '</span>';
    if (lk !== 'etc') h += '<button class="lg-btn" onclick="set({stLg:\'' + esc(lk) + '\',stMode:\'default\'})">순위표 ›</button>';
    h += '</div>';
    g.items.forEach(function(p) {
      var rankTxt = p.teamRank && p.teamCount ? ' · ' + p.teamRank + '/' + p.teamCount + '위' : '';
      var meta = [p.team, p.pos, p.number ? '#' + p.number : null].filter(Boolean).join(' · ') + rankTxt;
      var av = avatarHtml(p, false);
      h += '<button class="card" onclick="set({pl:\'' + esc(p.id) + '\',tab:0,nw:0})"><div class="card-l">' + av + '<span><b>' + esc(p.name) + '</b><small>' + esc(meta) + '</small></span></div><span style="color:var(--sub)">›</span></button>';
    });
  });
  return h + '</div>';
}

function koreansIn(st, teamId) {
  var key = st.league && st.league.key;
  return (IDX.players || []).filter(function(p) { return p.teamId === teamId && p.leagueKey === key; }).map(function(p) {
    return '<br><button class="lnk kr" onclick="go({pl:&quot;' + esc(p.id) + '&quot;,stLg:null,m:null})">🇰🇷 ' + esc(p.name) + '</button>';
  }).join('');
}
function standingsList(sp) {
  var list = (IDX.standingsList || []).filter(function(x) { return x.sport === sp; });
  // 축구는 한국 선수가 실제로 뛰고 있는 리그만 표시
  if (sp === 'soccer') {
    var active = {};
    (IDX.players || []).forEach(function(p) { if (p.sport === 'soccer' && p.leagueKey) active[p.leagueKey] = 1; });
    list = list.filter(function(x) { return active[x.key]; });
  }
  list.sort(function(a, b) {
    var dr = lgRank(a.key, a.name) - lgRank(b.key, b.name);
    if (dr !== 0) return dr;
    return String(a.country || '').localeCompare(String(b.country || '')) || String(a.name || '').localeCompare(String(b.name || ''));
  });
  if (!list.length) return '';
  var h = '<details class="sg"><summary><span><b>리그 순위표</b><small>' + list.length + '개 리그</small></span><span>▾</span></summary><div style="padding:10px">';
  list.forEach(function(x) { h += '<button class="chip" style="margin:0 6px 6px 0" onclick="go({stLg:&quot;' + esc(x.key) + '&quot;,stMode:&quot;default&quot;})">' + esc((x.country ? countryKo(x.country) + ' · ' : '') + x.name) + '</button>'; });
  return h + '</div></details>';
}
var NBA_DIV_KO = {
  Atlantic: '동부 · 애틀랜틱', Central: '동부 · 센트럴', Southeast: '동부 · 사우스이스트',
  Northwest: '서부 · 노스웨스트', Pacific: '서부 · 퍼시픽', Southwest: '서부 · 사우스웨스트'
};
function standingsTableHtml(st, myTeamId, limitAround, groupMode) {
  if (!st || st._err || !st.rows || !st.rows.length) {
    return '<div class="empty">순위표 데이터가 아직 없어요.</div>';
  }
  var rows = st.rows;
  var hasDraw = rows.some(function(r) { return r.draw !== undefined && r.draw !== null; });
  var hasPts = rows.some(function(r) { return r.points !== undefined && r.points !== null; });
  var hasGb = rows.some(function(r) { return r.gb !== undefined && r.gb !== null && r.gb !== ''; });
  var useDiv = groupMode === 'div' && rows.some(function(r) { return r.division; });

  function gOf(r) {
    if (useDiv) return NBA_DIV_KO[r.division] || r.division || r.group || '전체';
    return r.group || '전체';
  }
  function rankOf(r) {
    if (!useDiv && r.leagueRank != null) return Number(r.leagueRank);
    return Number(r.rank) || 999;
  }

  var groups = {}, gOrder = [];
  rows.forEach(function(r) {
    var g = gOf(r);
    if (!groups[g]) { groups[g] = []; gOrder.push(g); }
    groups[g].push(r);
  });
  var divOrder = ['아메리칸 동부', '아메리칸 중부', '아메리칸 서부', '내셔널 동부', '내셔널 중부', '내셔널 서부',
                  '동부 · 애틀랜틱', '동부 · 센트럴', '동부 · 사우스이스트', '서부 · 노스웨스트', '서부 · 퍼시픽', '서부 · 사우스웨스트'];
  gOrder.sort(function(a, b) {
    var ia = divOrder.indexOf(a), ib = divOrder.indexOf(b);
    if (ia >= 0 && ib >= 0) return ia - ib;
    return String(a).localeCompare(String(b));
  });

  if (limitAround && myTeamId) {
    var myRow = rows.filter(function(r) { return r.teamId === myTeamId; })[0];
    if (myRow) {
      var mg = gOf(myRow);
      gOrder = [mg];
      var mlist = groups[mg].slice().sort(function(a, b) { return rankOf(a) - rankOf(b) || (Number(b.pct) || 0) - (Number(a.pct) || 0); });
      var idx = mlist.findIndex(function(r) { return r.teamId === myTeamId; });
      if (idx >= 0) {
        groups[mg] = mlist.slice(Math.max(0, idx - 2), Math.min(mlist.length, idx + 3));
      }
    }
  }

  var h = '';
  gOrder.forEach(function(g) {
    var list = groups[g].slice().sort(function(a, b) {
      if (useDiv) return (Number(b.pct) || 0) - (Number(a.pct) || 0) || (rankOf(a) - rankOf(b));
      return rankOf(a) - rankOf(b);
    });
    if (gOrder.length > 1 || (g && g !== '전체' && !limitAround)) {
      h += '<div class="lg">' + esc(g) + '</div>';
    }
    h += '<div class="tbl-wrap"><table><tr><th>순위</th><th class="tl">팀</th><th>경기</th><th>승</th>';
    if (hasDraw) h += '<th>무</th>';
    h += '<th>패</th><th>' + (hasPts ? '승점' : '승률') + '</th>';
    if (hasGb && !hasPts) h += '<th>차이</th>';
    h += '</tr>';
    list.forEach(function(r, ri) {
      var me = myTeamId && r.teamId === myTeamId;
      var rk = useDiv ? (r.divisionRank || (ri + 1)) : (r.leagueRank != null ? r.leagueRank : r.rank);
      h += '<tr class="' + (me ? 'me' : '') + '"><td>' + val(rk) + '</td><td class="tl">' + esc(r.team) + koreansIn(st, r.teamId) + '</td><td>' + val(r.played) + '</td><td>' + val(r.win) + '</td>';
      if (hasDraw) h += '<td>' + val(r.draw) + '</td>';
      h += '<td>' + val(r.lose) + '</td><td><b>' + (hasPts ? val(r.points) : (r.pct != null ? esc(String(r.pct)) : '-')) + '</b></td>';
      if (hasGb && !hasPts) h += '<td>' + val(r.gb) + '</td>';
      h += '</tr>';
    });
    h += '</table></div>';
  });
  return h;
}

function viewStandings() {
  var st = SCACHE[S.stLg];
  var title = (st && st.league && st.league.name) || leagueLabel(S.stLg);
  var sub = st && st.updated ? '갱신: ' + fmtDateTime(st.updated) : '리그 전체 순위표';
  var h = head(title, sub) + '<div class="pad">';
  var hasDiv = st && st.rows && st.rows.some(function(r) { return r.division; });
  var mode = S.stMode || 'default';
  if (hasDiv) {
    var defIsDiv = S.stLg === 'mlb';
    if (mode === 'default') mode = defIsDiv ? 'div' : 'league';
    var l1 = S.stLg === 'nba' ? '컨퍼런스 (동부/서부)' : '리그별 (AL/NL)';
    var l2 = S.stLg === 'nba' ? '디비전 (6개 지구)' : '지구별 (동부/중부/서부)';
    h += chipRow([['div', l2], ['league', l1]], mode, 'stMode');
  }
  var p = S.pl ? playerSum(S.pl) : null;
  h += standingsTableHtml(st, p && p.leagueKey === S.stLg ? p.teamId : null, false, mode === 'div' ? 'div' : 'league');
  return h + '</div>';
}

function clubNorm(s) {
  return String(s || '').toLowerCase()
    .replace(/\b(fc|cf|afc|sc|ac|as|sv|vfl|tsg|jk|de|la|club|clube|fsv)\b/g, '')
    .replace(/[^a-z0-9가-힣]/g, '');
}
function wlBadge(m, info) {
  if (m.win === true || m.result === 'W') return '<span class="tag w">승</span>';
  if (m.win === false || m.result === 'L') return '<span class="tag l">패</span>';
  if (m.result === 'D') return '<span class="tag d">무</span>';
  var sc = m.score;
  if (!sc || sc[0] == null || sc[1] == null) return '';
  var h = Number(sc[0]), a = Number(sc[1]);
  if (isNaN(h) || isNaN(a)) return '';
  if (h === a) return '<span class="tag d">무</span>';
  var cands = [info && info.team, info && info.statsTeam].map(clubNorm).filter(Boolean);
  var hn = clubNorm(m.home), an = clubNorm(m.away);
  var isHome = cands.some(function (c) { return hn && (hn === c || hn.indexOf(c) >= 0 || c.indexOf(hn) >= 0); });
  var isAway = cands.some(function (c) { return an && (an === c || an.indexOf(c) >= 0 || c.indexOf(an) >= 0); });
  if (isHome && !isAway) return h > a ? '<span class="tag w">승</span>' : '<span class="tag l">패</span>';
  if (isAway && !isHome) return a > h ? '<span class="tag w">승</span>' : '<span class="tag l">패</span>';
  return '';
}
function scoreWlHtml(m, info, big) {
  var scHtml = (m.score && m.score[0] !== null && m.score[0] !== undefined)
    ? '<b' + (big ? ' style="font-size:20px"' : '') + '>' + esc(m.score[0]) + '<br>' + esc(m.score[1]) + '</b>' : '';
  var wlHtml = wlBadge(m, info);
  if (scHtml && wlHtml) return '<span style="display:flex;align-items:center;gap:6px">' + scHtml + wlHtml + '</span>';
  return scHtml || wlHtml;
}

/* ===== 공통 도구 ===== */
var FIN = ['FT', 'AET', 'PEN', 'Final'];
function isDone(m) {
  if (m.upcoming === true) return false;
  if (m.status) return FIN.indexOf(m.status) >= 0;
  return m.win === true || m.win === false || !!m.stats;
}
function seasonNum(s) {
  var m = String(s || '').match(/(\d{4})/);
  if (m) return +m[1];
  m = String(s || '').match(/(\d{2})\/(\d{2})/);
  return m ? 2000 + (+m[1]) : 0;
}
function isNational(c) {
  if (c.national !== undefined) return !!c.national;
  var t = String(c.team || '');
  return /^(south korea|korea republic|korea)$/i.test(t) || /korea.*\bu\d\d\b/i.test(t) || /대한민국/.test(t);
}
function uniq(a) { var o = [], s = {}; a.forEach(function(x) { if (x != null && !s[x]) { s[x] = 1; o.push(x); } }); return o; }
function sel(id, opts, cur, key) {
  var h = '<select class="sel" onchange="upd({' + key + ':this.value})">';
  opts.forEach(function(o) { h += '<option value="' + esc(o[0]) + '"' + (String(o[0]) === String(cur) ? ' selected' : '') + '>' + esc(o[1]) + '</option>'; });
  return h + '</select>';
}
function chipRow(items, cur, key) {
  var h = '<div class="chips">';
  items.forEach(function(it) { var o = {}; o[key] = it[0]; h += '<button class="chip ' + (cur === it[0] ? 'on' : '') + '" ' + act(o) + '>' + it[1] + '</button>'; });
  return h + '</div>';
}
function chartBox(svg, emptyMsg) {
  return svg ? '<div class="chart">' + svg + '</div>' : '<div class="empty">' + emptyMsg + '</div>';
}
function legend(items) {
  var h = '<div class="legend">';
  items.forEach(function(x) { h += '<span><i style="background:' + x[0] + '"></i>' + x[1] + '</span>'; });
  return h + '</div>';
}
var NOCHART_SOCCER = '이 데이터는 무료 축구 데이터에서 제공되지 않아요.<br>(위치 좌표가 있는 유료 데이터를 연결하면 자동으로 그려져요)';
var DRIB_MAP = { dribble_ok: { c: '#16a34a', l: '드리블 성공' }, dribble_fail: { c: '#dc2626', l: '드리블 실패' }, carry: { c: '#2563eb', l: '캐리' } };
var DEF_MAP = { tackle: { c: '#2563eb', l: '태클' }, interception: { c: '#7c3aed', l: '인터셉트' }, clearance: { c: '#0891b2', l: '클리어' }, recovery: { c: '#16a34a', l: '볼 회수' } };

/* 종목별 차트 탭 하나를 그림. ch: charts 객체, sp: 종목, tab: 선택된 탭 */
function chartPanel(ch, sp, tab, info) {
  ch = ch || {};
  var cf = S.cf, h = '';
  if (sp === 'soccer') {
    if (tab === 'heat') return chartBox(Charts.heat(ch.heat), NOCHART_SOCCER);
    if (tab === 'shot') {
      h += chipRow([['all', '전체'], ['goal', '골'], ['on', '유효'], ['off', '빗나감'], ['block', '막힘']], cf, 'cf');
      return h + chartBox(Charts.shots(ch.shots, cf), NOCHART_SOCCER) + (ch.shots && ch.shots.length ? legend([['#16a34a', '골'], ['#2563eb', '유효슈팅'], ['#ef4444', '빗나감'], ['#9ca3af', '막힘']]) : '');
    }
    if (tab === 'pass') {
      h += chipRow([['all', '전체'], ['ok', '성공'], ['fail', '실패'], ['key', '키패스'], ['long', '롱패스']], cf, 'cf');
      return h + chartBox(Charts.passes(ch.passes, cf), NOCHART_SOCCER);
    }
    if (tab === 'drib' || tab === 'def') {
      var map = tab === 'drib' ? DRIB_MAP : DEF_MAP, items = [['all', '전체']];
      for (var k in map) items.push([k, map[k].l]);
      h += chipRow(items, cf, 'cf');
      return h + chartBox(Charts.dots(tab === 'drib' ? ch.dribbles : ch.defense, map, cf), NOCHART_SOCCER);
    }
  } else if (sp === 'baseball') {
    var bp = isPitcher(info);
    if (tab === 'spray') {
      h += '<p class="note">' + (bp ? '내가 던진 공을 상대 타자가 친 <b>피타구 위치</b>예요.' : '내가 친 타구가 떨어진 위치예요.') + '</p>';
      h += chipRow([['all', '전체'], ['hr', '홈런'], ['hit', '안타'], ['out', '아웃'], ['dp', '병살/기타']], cf, 'cf');
      return h + chartBox(Charts.spray(ch.spray, cf), '타구 좌표가 없어요. (마이너리그 일부 경기는 좌표를 제공하지 않아요)') + legend([['#dc2626', '홈런'], ['#16a34a', '안타'], ['#9ca3af', '아웃'], ['#2563eb', '병살/삼중살']]);
    }
    if (tab === 'zone') {
      h += '<p class="note">' + (bp ? '내가 던진 공의 스트라이크 존 위치예요.' : '내 타석에서 상대 투수가 던진 공의 위치예요.') + '</p>';
      var ps = ch.pitches || [], cnt = { all: ps.length, ball: 0, called: 0, swing: 0, foul: 0, inplay: 0 };
      ps.forEach(function (p) { var pk = Charts.pitchKind(p.c); if (cnt[pk] !== undefined) cnt[pk] += 1; });
      h += chipRow([['all', '전체 (' + cnt.all + ')'], ['ball', '볼 (' + cnt.ball + ')'], ['called', '스트라이크 (' + cnt.called + ')'], ['swing', '헛스윙 (' + cnt.swing + ')'], ['foul', '파울 (' + cnt.foul + ')'], ['inplay', '인플레이 (' + cnt.inplay + ')']], cf, 'cf');
      return h + chartBox(Charts.zone(ps, ch.zone, cf), '투구 위치 데이터가 없어요. (마이너리그 일부 경기장은 투구 좌표를 제공하지 않아요)') + legend([['#2563eb', '볼'], ['#dc2626', '스트라이크(콜)'], ['#7f1d1d', '헛스윙'], ['#ca8a04', '파울'], ['#16a34a', '인플레이']]);
    }
  } else {
    h += chipRow([['all', '전체'], ['made', '성공'], ['miss', '실패'], ['2', '2점'], ['3', '3점']], cf, 'cf');
    return h + chartBox(Charts.court(ch.shots, cf), '슛 위치 데이터가 아직 없어요.') + legend([['#16a34a', '성공'], ['#dc2626', '실패']]);
  }
  return '';
}
function chartTabs(sp, info) {
  if (sp === 'soccer') return [['stat', '기록'], ['heat', '히트맵'], ['shot', '슈팅'], ['pass', '패스'], ['drib', '드리블'], ['def', '수비']];
  if (sp === 'baseball') return isPitcher(info)
    ? [['stat', '기록'], ['zone', '투구 존 (내 투구)'], ['spray', '피타구 분포 (맞은 타구)']]
    : [['stat', '기록'], ['spray', '타구 분포 (내 타구)'], ['zone', '투구 존 (상대 투구)']];
  return [['stat', '기록'], ['shot', '샷차트']];
}
function mergeBaseballCharts(matches, level) {
  var spray = [], pitches = [], zone = null, n = 0;
  (matches || []).forEach(function(m) {
    if (level && level !== 'all' && m.competition !== level) return;
    var c = m.charts;
    if (!c) return;
    n += 1;
    if (c.spray) spray = spray.concat(c.spray);
    if (c.pitches) pitches = pitches.concat(c.pitches);
    if (!zone && c.zone) zone = c.zone;
  });
  return { spray: spray, pitches: pitches.slice(-600), zone: zone, games: n };
}
function tabNorm(sp, t) {
  if (sp === 'basketball' && t === 'shot') return 'shot';
  return t;
}

/* ===== 이적시장 현황 ===== */
function placeCell(p) {
  p = p || {};
  var sub = [p.league, countryKo(p.country)].filter(function(x) { return x && x !== '-'; }).join(' / ');
  return esc(p.team || '-') + (sub ? '<small>' + esc(sub) + '</small>' : '');
}
function transferRows(list) {
  var h = '<div class="tbl-wrap"><table class="mv"><tr><th class="tl">선수</th><th class="tl">이전팀</th><th class="tl">이적팀</th></tr>';
  list.forEach(function(e) {
    var nm = esc(e.name || '-');
    if (e.id && playerSum(e.id)) nm = '<button class="lnk" onclick="go({pl:&quot;' + esc(e.id) + '&quot;})">' + nm + '</button>';
    h += '<tr><td class="tl">' + nm + (e.loan ? ' <span class="tag loan">*임대</span>' : '') + '<small>' + esc(fmtDate(e.date)) + '</small></td><td class="tl">' + placeCell(e.from) + '</td><td class="tl">' + placeCell(e.to) + '</td></tr>';
  });
  return h + '</table></div>';
}
function transferSeason(e) {
  var sp = e.sport, d = String(e.date || ''), y = +d.slice(0, 4), m = +d.slice(5, 7);
  if (!y) return '기타';
  if (sp === 'soccer') {
    var sy = m >= 6 ? y : y - 1;
    return String(sy).slice(2) + '-' + String(sy + 1).slice(2) + ' 시즌';
  }
  return (m >= 11 ? y + 1 : y) + ' 시즌';
}
function transferCat(e) {
  if (e.category) return e.category;
  var sp = e.sport, d = String(e.date || ''), m = +d.slice(5, 7), txt = String(e.desc || e.type || '').toLowerCase();
  if (sp === 'soccer') return (m >= 6 && m <= 10) ? 'summer' : 'winter';
  if (sp === 'baseball') {
    if (/trade|트레이드/.test(txt)) return 'trade';
    if (/free agent|fa|sign|계약/.test(txt)) return 'fa';
    return 'stove';
  }
  if (/10-day|10일/.test(txt)) return '10day';
  if (/two-way|투웨이/.test(txt)) return 'twoway';
  if (/trade|트레이드/.test(txt)) return 'trade';
  return 'stove';
}
var TR_CATS = {
  soccer: [['all', '전체'], ['summer', '여름 이적시장'], ['winter', '겨울 이적시장']],
  baseball: [['all', '전체'], ['stove', '스토브리그'], ['trade', '트레이드'], ['fa', 'FA · 계약']],
  basketball: [['all', '전체'], ['stove', '스토브리그'], ['10day', '10일 계약'], ['twoway', '투웨이 계약'], ['trade', '트레이드']]
};
function transferEntryCard(sp) {
  var cnt = (IDX.transfers || []).filter(function(e) { return e.sport === sp; }).length;
  return '<button class="card" onclick="go({view:&quot;transfers&quot;,trSp:&quot;' + sp + '&quot;,trSe:null,trCat:&quot;all&quot;})"><span><b>⇄ 이적시장 현황</b><small>시즌 · 구분별 이적/계약 모아보기</small></span><span style="color:var(--sub)">' + cnt + '건 ›</span></button>';
}
function viewTransfers() {
  var sp = S.trSp || 'soccer';
  var spLabel = { soccer: '⚽ 축구', baseball: '⚾ 야구', basketball: '🏀 농구' }[sp] || sp;
  var all = (IDX.transfers || []).filter(function(e) { return e.sport === sp; });
  var seasons = uniq(all.map(transferSeason)).sort().reverse();
  if (!seasons.length) {
    seasons = [sp === 'soccer' ? '26-27 시즌' : '2027 시즌'];
  }
  var curSe = S.trSe && seasons.indexOf(S.trSe) >= 0 ? S.trSe : seasons[0];
  var curCat = S.trCat || 'all';
  var notice = (IDX.notices || {})[sp];
  var h = head(spLabel + ' 이적시장', '시즌 · 구분별 현황') + '<div class="pad">';
  if (notice) h += '<p class="note">' + esc(notice) + '</p>';
  if (seasons.length > 1) {
    h += '<div class="selrow">' + sel('trSe', seasons.map(function(s) { return [s, s]; }), curSe, 'trSe') + '</div>';
  } else {
    h += '<div class="lg"><span>' + esc(curSe) + '</span></div>';
  }
  var cats = TR_CATS[sp] || [['all', '전체']];
  h += chipRow(cats, curCat, 'trCat');
  var shown = all.filter(function(e) {
    if (transferSeason(e) !== curSe) return false;
    return curCat === 'all' || transferCat(e) === curCat;
  });
  if (!shown.length) return h + '<div class="empty">이 기간/구분에 확인된 이적·계약 기록이 아직 없어요.</div></div>';
  return h + transferRows(shown) + '</div>';
}

/* ===== 선수 화면 ===== */
function loanText(info) {
  var l = info.loan;
  if (!l) return '';
  return l.status === 'in' ? '임대 영입 (원 소속 ' + esc(l.parent || '-') + ')' : '임대 중 → ' + esc(l.to || '-') + ' (원 소속 ' + esc(l.parent || info.team || '-') + ')';
}

function viewPlayer() {
  var sum = playerSum(S.pl);
  var d = PCACHE[S.pl];
  if (!d || d._err) {
    return head(sum ? sum.name : '선수 정보', '') + '<div class="pad"><div class="empty">선수 상세 데이터를 불러오지 못했어요.</div></div>';
  }
  var info = d.info || sum || {};
  var sp = info.sport;
  var sub = esc([info.team, info.leagueName].filter(Boolean).join(' · '));
  if (info.seasonYear) sub += ' (' + esc(info.seasonYear) + ' 시즌)';
  if (info.loan) sub += ' <span class="tag loan">임대</span>';
  var h = head(info.name || info.nameEn, sub, { tabs: true, photo: info.photo || '', name: info.name, nameEn: info.nameEn }) + '<div class="pad">';
  var t = S.tab;
  if (t === 0) h += tabInfo(d, info, sp);
  else if (t === 1) h += tabMatches(d, info, sp);
  else if (t === 2) h += tabCareer(d, info, sp);
  else if (t === 3) h += tabSeason(d, info, sp);
  else if (t === 4) h += tabMedia(d, info, sp);
  else h += tabLivePlayer(d, info, sp);
  return h + '</div>';
}

function tabLivePlayer(d, info, sp) {
  var items = typeof liveItemsForPlayer === 'function' ? liveItemsForPlayer(info, d) : [];
  var h = '<div class="lg"><span>● 라이브 · 24시간 내 경기</span></div>';
  if (!items.length) {
    return h + '<div class="empty">지금 진행 중이거나 24시간 안에 예정된 경기가 없어요.<br>경기가 잡히면 여기에서 공식 중계처를 바로 열 수 있어요.</div>';
  }
  items.forEach(function (x) {
    h += '<div class="card"><span><small>' + (x.live ? '🔴 경기 중(일정 기준 추정) · ' : '') + fmtKST(x.m.date) + '</small><b>' + esc(x.m.home || '-') + ' vs ' + esc(x.m.away || '-') + '</b></span></div>';
  });
  if (typeof liveScreenHtml === 'function') h += liveScreenHtml(info);
  return h;
}

function fmtMove(m) {
  var t = String(m.type || ''), desc = String(m.desc || ''), low = desc.toLowerCase();
  var label = t, ko = desc;
  if (/placed .* on the (\d+)-day injured list/i.test(desc)) {
    var d = RegExp.$1;
    label = '부상자 명단 등재';
    var reason = desc.split('.').slice(1).join('.').trim();
    var rMap = { 'groin contusion': '사타구니 타박상', 'mid-back strain': '등 중부 염좌', 'hamstring strain': '햄스트링 염좌', 'shoulder inflammation': '어깨 염증', 'elbow inflammation': '팔꿈치 염증', 'knee sprain': '무릎 염좌', 'oblique strain': '옆구리 염좌', 'concussion': '뇌진탕', 'wrist sprain': '손목 염좌', 'forearm tightness': '전완부 뻐근함' };
    var rk = reason ? (rMap[reason.toLowerCase().replace(/\.$/, '')] || reason) : '';
    ko = d + '일 부상자 명단(IL) 등재' + (rk ? ' · ' + rk : '');
  } else if (/activated .* from the (\d+)-day injured list/i.test(desc)) {
    label = '부상 복귀'; ko = RegExp.$1 + '일 부상자 명단(IL) 복귀';
  } else if (/optioned/i.test(low)) {
    label = '마이너 강등'; ko = '마이너리그로 내려감';
  } else if (/recalled/i.test(low)) {
    label = '메이저 콜업'; ko = '메이저리그로 승격';
  } else if (/selected the contract/i.test(low)) {
    label = '메이저 계약'; ko = '메이저리그 로스터 합류';
  } else if (/designated for assignment/i.test(low)) {
    label = 'DFA(지명할당)'; ko = '40인 로스터 제외';
  } else if (/traded/i.test(low)) {
    label = '트레이드'; ko = desc;
  } else if (/signed/i.test(low)) {
    label = '계약'; ko = desc;
  } else if (/released/i.test(low)) {
    label = '방출'; ko = desc;
  } else if (t === 'Status Change') {
    label = '명단 변동';
  } else if (t === 'Signed as Free Agent') {
    label = 'FA 계약';
  } else if (t === 'Trade') {
    label = '트레이드';
  }
  return { label: label, ko: ko.slice(0, 90) };
}

function tabInfo(d, info, sp) {
  var h = '<div class="box"><div class="row"><span>영문 이름</span><b>' + val(info.nameEn) + '</b></div>';
  h += '<div class="row"><span>현재 소속팀</span><b>' + val(info.team) + '</b></div>';
  if (info.loan) h += '<div class="row"><span>임대 정보</span><b>' + loanText(info) + (info.loan.since ? ' · ' + esc(String(info.loan.since).slice(0, 10)) + '~' : '') + '</b></div>';
  if (info.parent) h += '<div class="row"><span>소속 구단</span><b>' + val(info.parent) + '</b></div>';
  h += '<div class="row"><span>리그</span><b>' + val(info.leagueName) + '</b></div></div>';
  if (info.source) h += '<p class="note">소속팀 출처: ' + esc(info.source) + (info.statsTeam ? ' · 아래 기록 일부는 이전 팀(' + esc(info.statsTeam) + ') 시절 자료예요.' : '') + '</p>';
  var cells = [['포지션', info.pos], ['등번호', info.number],
    ['나이', info.age ? Math.round(Number(info.age)) + '세' : null],
    ['신장', fmtHeight(info.height)]];
  if (sp === 'baseball') cells.push(['타석', info.bats], ['투구', info.throws]);
  else if (sp === 'soccer') cells.push(['주발', info.foot]);
  h += '<div class="grid">';
  cells.forEach(function(c) { h += '<div class="cell"><span>' + c[0] + '</span><b>' + val(c[1]) + '</b></div>'; });
  h += '</div>';
  if (sp === 'baseball' && (d.moves || []).length) {
    h += '<div class="lg"><span>콜업 · 강등 · 이동 기록</span></div><div class="box">';
    d.moves.slice(0, 12).forEach(function(m) {
      var fm = fmtMove(m);
      h += '<div class="row"><span>' + esc(fmtDate(m.date)) + '</span><b><span class="tag">' + esc(fm.label) + '</span><small style="display:block;font-weight:400;color:var(--sub);margin-top:3px">' + esc(fm.ko) + '</small></b></div>';
    });
    h += '</div>';
  }
  var st = SCACHE[info.leagueKey];
  var rankStr = info.teamRank && info.teamCount ? info.teamRank + '위 / ' + info.teamCount + '팀' + (info.teamGroup ? ' (' + esc(info.teamGroup) + ')' : '') : '-';
  h += '<div class="lg"><span>팀 순위</span>';
  if (info.leagueKey) h += '<button class="lg-btn" onclick="go({stLg:\'' + esc(info.leagueKey) + '\',stMode:\'default\'})">전체 순위표 ›</button>';
  h += '</div><div class="box"><div class="row"><span>' + val(info.team) + '</span><b>' + rankStr + '</b></div></div>';
  if (st && st.rows && st.rows.length) h += standingsTableHtml(st, info.teamId, true, info.leagueKey === 'mlb' ? 'div' : 'league');
  return h;
}

function tabMatches(d, info, sp) {
  var ms = d.matches || [], up = [], done = [];
  ms.forEach(function(m, i) { (isDone(m) ? done : up).push({ m: m, i: i }); });
  up.sort(function(a, b) { return String(a.m.date).localeCompare(String(b.m.date)); });
  done.sort(function(a, b) { return String(b.m.date).localeCompare(String(a.m.date)); });
  var h = chipRow([['up', '예정 경기 (' + up.length + ')'], ['done', '종료된 경기 (' + done.length + ')']], S.ms, 'ms');
  var list = S.ms === 'up' ? up : done;
  var comps = uniq(list.map(function(x) { return x.m.competition; }));
  if (comps.length > 1) {
    var mc = comps.indexOf(S.mc) >= 0 ? S.mc : 'all';
    h += '<div class="selrow">' + sel('mc', [['all', '모든 대회']].concat(comps.map(function(c) { return [c, c]; })), mc, 'mc') + '</div>';
    if (mc !== 'all') list = list.filter(function(x) { return x.m.competition === mc; });
  }
  if (!list.length) {
    return h + '<div class="empty">' + (S.ms === 'up' ? '확인된 예정 경기가 없어요.<br>(시즌이 끝났거나, 일정 데이터를 아직 받지 못했어요)' : '종료된 경기 기록이 없어요.') + '</div>';
  }
  // 월별로 묶어서 표시 (첫 달은 기본으로 열어둠)
  var byMo = {}, moOrder = [];
  list.forEach(function(x) {
    var ds = String(x.m.date || '');
    var mo = /^\d{4}-\d{2}/.test(ds) ? ds.slice(0, 4) + '년 ' + (+ds.slice(5, 7)) + '월' : '날짜 미정';
    if (!byMo[mo]) { byMo[mo] = []; moOrder.push(mo); }
    byMo[mo].push(x);
  });
  moOrder.forEach(function(mo, mi) {
    var items = byMo[mo];
    h += '<details class="sg"' + (mi === 0 ? ' open' : '') + '><summary><span><b>' + esc(mo) + '</b></span><span class="sgn">' + items.length + '경기 ▾</span></summary><div style="padding:8px 8px 0">';
    items.forEach(function(x) {
      var m = x.m, titleTxt = m.matchup ? esc(m.matchup) : (esc(m.home || '-') + '<br>' + esc(m.away || '-'));
      var dateTxt = S.ms === 'up' ? fmtKST(m.date) : fmtDate(m.date);
      var right = '', rt = '';
      if (S.ms === 'done') {
        right = scoreWlHtml(m, info, false);
        if (sp === 'soccer' && m.stats) rt = badge(m.stats.rating);
      }
      var click = S.ms === 'done';
      h += '<button class="card" style="margin-bottom:8px' + (click ? '' : ';cursor:default') + '" ' + (click ? 'onclick="go({m:' + x.i + '})"' : '') + '><span><small>' + dateTxt + (m.competition ? ' · ' + esc(m.competition) : '') + '</small>' + titleTxt + '</span><span style="display:flex;align-items:center;gap:8px"><span style="text-align:right">' + right + '</span>' + rt + (click ? '<span style="color:var(--sub)">›</span>' : '') + '</span></button>';
    });
    h += '</div></details>';
  });
  if (S.ms === 'done') h += '<p class="note">경기를 누르면 경기별 기록과 그림(히트맵·슈팅·타구 등)을 볼 수 있어요.</p>';
  return h;
}

/* ----- 커리어: 같은 시즌은 하나로 묶고, 대회별 내역은 펼쳐서 확인 ----- */
function sumRows(rows) {
  var t = { games: 0, minutes: 0, goals: 0, assists: 0, rw: 0, rs: 0 };
  rows.forEach(function(c) {
    t.games += Number(c.games) || 0; t.minutes += Number(c.minutes) || 0;
    t.goals += Number(c.goals) || 0; t.assists += Number(c.assists) || 0;
    if (c.rating != null && c.games) { t.rs += c.rating * c.games; t.rw += c.games; }
  });
  t.rating = t.rw ? t.rs / t.rw : null;
  return t;
}
function groupBySeason(rows) {
  var m = {}, order = [];
  rows.forEach(function(c) { var k = c.season || '-'; if (!m[k]) { m[k] = []; order.push(k); } m[k].push(c); });
  order.sort(function(a, b) { return seasonNum(b) - seasonNum(a); });
  return order.map(function(k) { return { season: k, rows: m[k] }; });
}
function tabCareer(d, info, sp) {
  var car = d.career || [];
  if (!car.length) return '<div class="empty">커리어 시즌 기록이 없어요.</div>';
  var h = '';
  if (sp === 'soccer') {
    var nat = car.filter(isNational), club = car.filter(function(c) { return !isNational(c); });
    h += chipRow([['club', '클럽 (' + club.length + ')'], ['nat', '국가대표 (' + nat.length + ')']], S.ct, 'ct');
    var rows = S.ct === 'nat' ? nat : club;
    if (!rows.length) return h + '<div class="empty">이 구분의 기록이 없어요.</div>';
    h += '<p class="note">같은 시즌·같은 팀이 여러 줄이면 <b>대회가 다른 기록</b>이에요(리그·컵·유럽대항전 등). 시즌을 눌러 대회별로 펼쳐보세요.</p>';
    var all = sumRows(rows);
    h += '<div class="box"><div class="row"><b>합계 (받아온 시즌)</b>' + (all.rating ? badge(all.rating) : '') + '</div></div><div class="grid">';
    [['경기', all.games], ['골', all.goals], ['도움', all.assists]].forEach(function(c) { h += '<div class="cell"><span>' + c[0] + '</span><b>' + c[1] + '</b></div>'; });
    h += '</div>';
    groupBySeason(rows).forEach(function(g) {
      var t = sumRows(g.rows), teams = uniq(g.rows.map(function(c) { return c.team; }));
      h += '<details class="sg"><summary><span><b>' + esc(g.season) + '</b><small>' + esc(teams.join(', ')) + '</small></span><span class="sgn">' + (t.rating ? badge(t.rating) : '') + ' <b>' + t.games + '</b>경기 · <b>' + t.goals + '</b>골 · <b>' + t.assists + '</b>도움</span></summary>';
      h += '<div class="tbl-wrap"><table><tr><th class="tl">대회</th><th class="tl">팀</th><th>평점</th><th>경기</th><th>골</th><th>도움</th><th>분</th></tr>';
      g.rows.forEach(function(c) {
        h += '<tr><td class="tl">' + val(c.competition) + '</td><td class="tl">' + val(c.team) + '</td><td>' + (c.rating != null ? badge(c.rating) : '-') + '</td><td>' + val(c.games) + '</td><td>' + val(c.goals) + '</td><td>' + val(c.assists) + '</td><td>' + val(c.minutes) + '</td></tr>';
      });
      h += '</table></div></details>';
    });
  } else if (sp === 'baseball') {
    var pit = isPitcher(info);
    h += '<p class="note">시즌 중 메이저↔마이너를 오갔다면 <b>레벨별로 나눠서</b> 보여줘요.</p>';
    groupBySeason(car).forEach(function(g) {
      g.rows.sort(function(a, b) { return lvRank(a.level) - lvRank(b.level); });
      var lv = uniq(g.rows.map(function(c) { return c.level; })), games = 0, hr = 0, rbi = 0, so = 0;
      g.rows.forEach(function(c) { games += Number(c.gamesPlayed) || 0; hr += Number(c.homeRuns) || 0; rbi += Number(c.rbi) || 0; so += Number(c.strikeOuts) || 0; });
      h += '<details class="sg"' + (g.rows.length > 1 ? ' open' : '') + '><summary><span><b>' + esc(g.season) + '</b><small>' + esc(lv.join(' · ')) + '</small></span><span class="sgn"><b>' + games + '</b>경기 · ' + (pit ? '<b>' + so + '</b>삼진' : '<b>' + hr + '</b>홈런 · <b>' + rbi + '</b>타점') + '</span></summary>';
      h += '<div class="tbl-wrap"><table><tr><th>레벨</th><th class="tl">팀</th><th>경기</th>' + (pit ? '<th>이닝</th><th>ERA</th><th>탈삼진</th><th>WHIP</th>' : '<th>타율</th><th>안타</th><th>홈런</th><th>타점</th><th>OPS</th><th>wRC+</th>') + '</tr>';
      g.rows.forEach(function(c) {
        h += '<tr><td>' + val(c.level) + '</td><td class="tl">' + val(c.team) + '</td><td>' + val(c.gamesPlayed) + '</td>' + (pit
          ? '<td>' + val(c.inningsPitched) + '</td><td>' + val(c.era) + '</td><td>' + val(c.strikeOuts) + '</td><td>' + val(c.whip) + '</td>'
          : '<td>' + val(c.avg) + '</td><td>' + val(c.hits) + '</td><td>' + val(c.homeRuns) + '</td><td>' + val(c.rbi) + '</td><td>' + val(c.ops) + '</td><td>-</td>') + '</tr>';
      });
      h += '</table></div></details>';
    });
    if (!pit) h += '<p class="note">※ wRC+는 무료 MLB 공식 데이터에서 제공되지 않아 "-"로 표시돼요.</p>';
  } else {
    groupBySeason(car).forEach(function(g) {
      h += '<details class="sg" open><summary><span><b>' + esc(g.season) + '</b><small>' + esc(uniq(g.rows.map(function(c) { return c.team; })).join(', ')) + '</small></span><span class="sgn"><b>' + g.rows.reduce(function(a, c) { return a + (Number(c.games) || 0); }, 0) + '</b>경기</span></summary>';
      h += '<div class="tbl-wrap"><table><tr><th>팀</th><th>경기</th><th>분</th><th>득점</th><th>리바</th><th>어시</th><th>3점% (성공/시도)</th></tr>';
      g.rows.forEach(function(c) {
        var tp = pct(c.fg3Pct) + ((c.fg3m != null && c.fg3a != null) ? ' (' + c.fg3m + '/' + c.fg3a + ')' : '');
        h += '<tr><td>' + val(c.team) + '</td><td>' + val(c.games) + '</td><td>' + val(c.minutes) + '</td><td>' + val(c.pts) + '</td><td>' + val(c.reb) + '</td><td>' + val(c.ast) + '</td><td>' + val(c.fg3Pct != null ? tp : null) + '</td></tr>';
      });
      h += '</table></div></details>';
    });
  }
  return h;
}

function per90Table(title, rows, minutes) {
  var h = '<div class="lg"><span>' + title + '</span></div><div class="tbl-wrap"><table><tr><th class="tl">항목</th><th>합계</th><th>90분당</th></tr>';
  rows.forEach(function(x) {
    var no90 = x[0].indexOf('출전') === 0 || !minutes || typeof x[1] !== 'number';
    h += '<tr><td class="tl">' + x[0] + '</td><td><b>' + val(x[1]) + '</b></td><td>' + (no90 ? '-' : (x[1] * 90 / minutes).toFixed(2)) + '</td></tr>';
  });
  return h + '</table></div>';
}
/* 이번 경기를 시즌 경기당 평균과 비교하는 막대 (실제 수치만 사용) */
function compareBars(st, total) {
  if (!total || !total.games) return '';
  var items = [['슈팅', 'shots'], ['패스', 'passes'], ['키패스', 'keyPasses'], ['드리블 성공', 'dribblesWon'], ['태클', 'tackles'], ['인터셉트', 'interceptions']];
  var h = '';
  items.forEach(function(it) {
    if (st[it[1]] == null || total[it[1]] == null) return;
    var avg = total[it[1]] / total.games, diff = st[it[1]] - avg;
    var w = Math.min(50, Math.abs(diff) / Math.max(1, avg) * 25);
    h += '<div class="bar"><span>' + it[0] + '</span><div class="trk"><i class="mid"></i><div class="fill" style="' + (diff >= 0 ? 'left:50%;background:#16a34a' : 'right:50%;background:#ea580c') + ';width:' + w.toFixed(1) + '%"></div></div><em>' + st[it[1]] + ' <small>(평균 ' + avg.toFixed(1) + ')</small></em></div>';
  });
  return h ? '<div class="lg"><span>시즌 경기당 평균과 비교</span></div><div class="box">' + h + '</div>' : '';
}
function passText(st) {
  var a = Number(st.passAccuracy), p = Number(st.passes);
  if (st.passAccuracy == null || !isFinite(a)) return null;
  if (p > 0 && a <= p) return a + '/' + p + ' (' + Math.round(a / p * 100) + '%)';  // 경기 기록은 '성공 개수'
  return a + '%';
}

/* ----- 시즌: 시즌·대회를 고르고, 그 시즌의 수치와 그림을 봄 ----- */
function kvBox(title, rows) {
  var h = '<div class="lg"><span>' + title + '</span></div><div class="box">';
  rows.forEach(function(x) { h += '<div class="row"><span>' + x[0] + '</span><b>' + val(x[1]) + '</b></div>'; });
  return h + '</div>';
}
function tabSeason(d, info, sp) {
  var h = '', ch = d.charts || {};
  if (sp === 'soccer') {
    var cur = info.seasonYear || null, car = d.career || [];
    var seasons = uniq((cur ? [cur] : []).concat(car.map(function(c) { return c.season; })));
    seasons.sort(function(a, b) { return seasonNum(b) - seasonNum(a); });
    if (!seasons.length) return '<div class="empty">이번 시즌 기록이 아직 없어요.</div>';
    var sv = S.sv && seasons.indexOf(S.sv) >= 0 ? S.sv : seasons[0];
    var isCur = sv === cur, se = d.season || {};
    var rows = isCur ? (se.competitions || []) : car.filter(function(c) { return c.season === sv; });
    var comps = uniq(rows.map(function(c) { return c.competition; }));
    var sc = comps.indexOf(S.sc) >= 0 ? S.sc : 'all';
    var shown = sc === 'all' ? rows : rows.filter(function(c) { return c.competition === sc; });
    h += '<div class="selrow">' + sel('sv', seasons.map(function(s) { return [s, s + ' 시즌']; }), sv, 'sv') +
      sel('sc', [['all', '모든 대회']].concat(comps.map(function(c) { return [c, c]; })), sc, 'sc') + '</div>';
    if (!shown.length) return h + '<div class="empty">이 시즌·대회 기록이 없어요.</div>';
    var t = sumRows(shown);
    var full = shown.some(function(c) { return c.shots !== undefined; });
    if (t.rating != null) h += '<div class="box"><div class="row"><b>평균 평점</b>' + badge(t.rating) + '</div></div>';
    var T = { shots: 0, shotsOn: 0, passes: 0, keyPasses: 0, tackles: 0, interceptions: 0, dribblesWon: 0, fouls: 0, yellow: 0, red: 0 };
    shown.forEach(function(c) { for (var k in T) T[k] += Number(c[k]) || 0; });
    var r = [['출전 경기', t.games], ['출전시간(분)', t.minutes], ['득점', t.goals], ['도움', t.assists]];
    if (full) r = r.concat([['슈팅', T.shots], ['유효슈팅', T.shotsOn], ['패스', T.passes], ['키패스', T.keyPasses], ['태클', T.tackles], ['인터셉트', T.interceptions], ['드리블 성공', T.dribblesWon], ['파울', T.fouls], ['경고', T.yellow], ['퇴장', T.red]]);
    h += per90Table('시즌 기록' + (sc === 'all' ? ' (전체 대회)' : ' (' + esc(sc) + ')'), r, t.minutes);
    if (!full) h += '<p class="note">지난 시즌은 경기 수·골·도움·출전시간·평점만 제공돼요. 슈팅·패스 같은 세부 수치는 이번 시즌 데이터에만 있어요.</p>';
    if (shown.length > 1) {
      h += '<div class="lg"><span>대회별</span></div><div class="tbl-wrap"><table><tr><th class="tl">대회</th><th>경기</th><th>골</th><th>도움</th><th>평점</th></tr>';
      shown.forEach(function(c) { h += '<tr><td class="tl">' + val(c.competition) + '</td><td>' + val(c.games) + '</td><td>' + val(c.goals) + '</td><td>' + val(c.assists) + '</td><td>' + (c.rating != null ? badge(c.rating) : '-') + '</td></tr>'; });
      h += '</table></div>';
    }
    if (isCur) {
      var tabs = chartTabs(sp, info).slice(1), mt = tabs.map(function(x) { return x[0]; }).indexOf(S.mt) >= 0 ? S.mt : 'heat';
      h += '<div class="lg"><span>시즌 그림</span></div>' + chipRow(tabs, mt, 'mt') + chartPanel(ch, sp, mt, info) + Photos.slot([info.id, 'season', sv, mt]);
    }
    return h;
  }

  if (sp === 'baseball') {
    var pit = isPitcher(info), cr = d.career || [];
    var ss = uniq(cr.map(function(c) { return c.season; })).sort(function(a, b) { return seasonNum(b) - seasonNum(a); });
    if (!ss.length && !d.season) return '<div class="empty">이번 시즌 기록이 아직 없어요.</div>';
    var sv2 = S.sv && ss.indexOf(S.sv) >= 0 ? S.sv : (ss[0] || null);
    var rows2 = cr.filter(function(c) { return c.season === sv2; });
    var lvs = uniq(rows2.map(function(c) { return c.level; })).sort(function(a, b) { return lvRank(a) - lvRank(b); });
    var sc2 = lvs.indexOf(S.sc) >= 0 ? S.sc : 'all';
    var sh2 = sc2 === 'all' ? rows2.slice().sort(function(a, b) { return lvRank(a.level) - lvRank(b.level); }) : rows2.filter(function(c) { return c.level === sc2; });
    h += '<div class="selrow">' + sel('sv', ss.map(function(s) { return [s, s + ' 시즌']; }), sv2, 'sv') + sel('sc', [['all', '모든 레벨']].concat(lvs.map(function(c) { return [c, c]; })), sc2, 'sc') + '</div>';
    var isCurS = sv2 && ss[0] === sv2;
    var hasSe = d.season && Object.keys(d.season).length;
    var list;
    if (isCurS && sc2 === 'all' && lvs.length <= 1 && hasSe) {
      list = [{ level: (info.leagueName || '올 시즌') + ' · ' + (info.team || ''), s: d.season }];
    } else {
      list = sh2.map(function(c) {
        var useFull = isCurS && hasSe && c.level === info.leagueName && (!c.team || c.team === info.team);
        return { level: (c.level || '') + ' · ' + (c.team || ''), s: useFull ? d.season : c };
      });
    }
    if (!list.length) h += '<div class="empty">이 시즌 기록이 없어요.</div>';
    list.forEach(function(x) {
      var se = x.s;
      var rr = pit
        ? [['경기', se.gamesPlayed], ['이닝', se.inningsPitched], ['평균자책(ERA)', se.era], ['WHIP', se.whip], ['승', se.wins], ['패', se.losses], ['세이브', se.saves], ['홀드', se.holds], ['탈삼진', se.strikeOuts], ['볼넷', se.baseOnBalls], ['피안타', se.hits], ['자책점', se.earnedRuns]]
        : [['경기', se.gamesPlayed], ['타율(AVG)', se.avg], ['출루율(OBP)', se.obp], ['장타율(SLG)', se.slg], ['OPS', se.ops], ['wRC+', '-'], ['타수', se.atBats], ['안타', se.hits], ['홈런', se.homeRuns], ['타점', se.rbi], ['득점', se.runs], ['도루', se.stolenBases], ['볼넷', se.baseOnBalls], ['삼진', se.strikeOuts]];
      h += kvBox(esc(x.level), rr);
    });
    if (!pit) h += '<p class="note">※ wRC+는 무료 MLB 공식 데이터에서 제공되지 않아 "-"로 표시돼요.</p>';
    if (isCurS) {
      var lvCh = sc2 === 'all' ? ch : mergeBaseballCharts(d.matches, sc2);
      var tb = chartTabs(sp, info).slice(1);
      var defMt = pit && lvCh.pitches && lvCh.pitches.length ? 'zone' : (pit ? 'spray' : 'spray');
      var mt2 = tb.map(function(x) { return x[0]; }).indexOf(S.mt) >= 0 ? S.mt : defMt;
      var chLbl = (sc2 === 'all' ? (lvs.length > 1 ? '올 시즌 전체 레벨 그림' : '올 시즌 그림') : esc(sc2) + ' 그림') + (lvCh.games ? ' (좌표 있는 ' + lvCh.games + '경기)' : '');
      h += '<div class="lg"><span>' + chLbl + '</span></div>' + chipRow(tb, mt2, 'mt') + chartPanel(lvCh, sp, mt2, info);
    }
    return h;
  }

  /* 농구 */
  var cb = d.career || [], se3 = d.season || {}, sbt = d.seasonByType || {}, cbt = d.chartsByType || {};
  var ss3 = uniq(cb.map(function(c) { return c.season; })).sort(function(a, b) {
    var df = seasonNum(b) - seasonNum(a);
    if (df) return df;
    var rA = a.indexOf('쇼케이스') >= 0 ? 1 : 0, rB = b.indexOf('쇼케이스') >= 0 ? 1 : 0;
    return rA - rB;
  });
  var sv3 = S.sv && ss3.indexOf(S.sv) >= 0 ? S.sv : (ss3[0] || null);
  if (ss3.length) h += '<div class="selrow">' + sel('sv', ss3.map(function(s) { return [s, s.indexOf('(') >= 0 ? s : s + ' 시즌']; }), sv3, 'sv') + '</div>';
  if (!Object.keys(se3).length && !cb.length) return '<div class="empty">이번 시즌 기록이 아직 없어요.</div>';
  var pickedSe = (sv3 && sbt[sv3]) || (!Object.keys(sbt).length && sv3 === ss3[0] ? se3 : null);
  if (pickedSe) {
    var pickedCh = cbt[sv3] || ch;
    var stTitle = sv3 ? esc(sv3) + ' 평균 기록' : '시즌 평균 기록';
    function pctMA(p, m, a) {
      if (p == null && m == null) return '-';
      return pct(p) + ((m != null && a != null) ? ' (' + m + '/' + a + ')' : '');
    }
    h += kvBox(stTitle, [['출전 경기', pickedSe.GP], ['출전시간(분)', pickedSe.MIN], ['득점', pickedSe.PTS], ['리바운드', pickedSe.REB], ['어시스트', pickedSe.AST], ['스틸', pickedSe.STL], ['블록', pickedSe.BLK], ['턴오버', pickedSe.TOV], ['야투 성공률(FG%)', pctMA(pickedSe.FG_PCT, pickedSe.FGM, pickedSe.FGA)], ['3점 성공률(3P%)', pctMA(pickedSe.FG3_PCT, pickedSe.FG3M, pickedSe.FG3A)], ['자유투 성공률(FT%)', pctMA(pickedSe.FT_PCT, pickedSe.FTM, pickedSe.FTA)]]);
    h += '<div class="lg"><span>' + (sv3 ? esc(sv3) + ' 샷차트' : '시즌 샷차트') + '</span></div>' + chartPanel(pickedCh, sp, 'shot', info);
  } else {
    cb.filter(function(c) { return c.season === sv3; }).forEach(function(c) {
      h += kvBox(esc(c.team || ''), [['출전 경기', c.games], ['출전시간(분)', c.minutes], ['득점', c.pts], ['리바운드', c.reb], ['어시스트', c.ast]]);
    });
    h += '<p class="note">지난 시즌은 평균 득점·리바운드·어시스트만 제공돼요.</p>';
  }
  return h;
}

/* ----- 매체: 한국 뉴스 / 현지 뉴스 / 공식 하이라이트 ----- */
function tabMedia(d, info, sp) {
  var h = '', liveUrl = IDX.liveLinks && safeUrl(IDX.liveLinks[info.leagueKey]);
  if (liveUrl) h += '<div class="live"><b>● 중계 보기</b><span>' + esc(info.leagueName || '') + ' 공식 중계처로 이동합니다.</span><a class="live-btn" href="' + esc(liveUrl) + '" target="_blank" rel="noopener noreferrer">공식 중계처에서 보기 ›</a></div>';
  var nw = d.news || {}, kr = nw.kr || [], loc = nw.local || [];
  var vids = (d.videos || []).slice();
  h += chipRow([[0, '한국 뉴스 (' + kr.length + ')'], [1, '현지 뉴스 (' + loc.length + ')'], [2, '하이라이트 (' + vids.length + ')']], S.nw, 'nw');
  if (S.nw === 2) {
    if (!vids.length) h += '<div class="empty">하이라이트 영상이 아직 없어요.<br>공식 채널과 정확도가 검증된 하이라이트만 모아서 보여줘요.</div>';
    vids.forEach(function(v) {
      if (!v.videoId || !/^[A-Za-z0-9_-]{6,20}$/.test(v.videoId)) return;
      var offTag = v.official ? '<span class="tag off">공식</span>' : '';
      h += '<div class="vid-box"><div class="vid-frame"><iframe loading="lazy" src="https://www.youtube.com/embed/' + esc(v.videoId) + '" allowfullscreen referrerpolicy="strict-origin-when-cross-origin" title="' + esc(v.title) + '"></iframe></div>';
      h += '<div class="vid-meta"><b>' + esc(v.title) + '</b>' + offTag + '<small>' + esc([v.channel, fmtDate(v.date)].filter(Boolean).join(' · ')) + '</small></div></div>';
    });
    h += '<a class="card" href="https://www.youtube.com/results?search_query=' + encodeURIComponent((info.nameEn || '') + ' highlights') + '" target="_blank" rel="noopener noreferrer"><span>유튜브에서 직접 검색<small>팬 편집 영상이 섞여 있을 수 있어요</small></span><span style="color:var(--sub)">↗</span></a>';
    return h;
  }
  var nlist = S.nw === 0 ? kr : loc;
  if (!nlist.length) return h + '<div class="empty">수집된 뉴스가 아직 없어요.</div>';
  nlist.forEach(function(x) {
    var titleTxt = (S.nw === 1 && x.titleKo) ? x.titleKo : x.title, u = safeUrl(x.url), meta = [x.source, fmtDate(x.date)].filter(Boolean).join(' · ');
    h += u ? '<a class="card" href="' + esc(u) + '" target="_blank" rel="noopener noreferrer"><span>' + esc(titleTxt) + '<small>' + esc(meta) + '</small></span><span style="color:var(--sub)">↗</span></a>'
           : '<div class="card"><span>' + esc(titleTxt) + '<small>' + esc(meta) + '</small></span></div>';
  });
  return h;
}

/* ===== 경기 화면 ===== */
function viewMatch() {
  var d = PCACHE[S.pl];
  if (!d) return '';
  var info = d.info || {}, m = (d.matches || [])[S.m], sp = info.sport;
  if (!m) return head(info.name, '') + '<div class="pad"><div class="empty">경기 정보가 없어요.</div></div>';
  var st = m.stats || {}, sub = esc([fmtDate(m.date), m.competition].filter(Boolean).join(' · '));
  var h = head(info.name || info.nameEn, sub, { photo: info.photo || '', name: info.name, nameEn: info.nameEn }) + '<div class="pad">';
  var titleTxt = m.matchup ? esc(m.matchup) : (esc(m.home || '-') + '<br>' + esc(m.away || '-'));
  var right = scoreWlHtml(m, info, true);
  h += '<div class="card"><span>' + titleTxt + '</span><span style="display:flex;align-items:center;gap:8px">' + right + (sp === 'soccer' ? badge(st.rating) : '') + '</span></div>';
  var tabs = chartTabs(sp, info), keys = tabs.map(function(x) { return x[0]; });
  var mt = keys.indexOf(S.mt) >= 0 ? S.mt : 'stat';
  h += '<div class="seg">';
  tabs.forEach(function(x) { h += '<button class="' + (mt === x[0] ? 'on' : '') + '" ' + act({ mt: x[0] }) + '>' + x[1] + '</button>'; });
  h += '</div>';
  if (mt !== 'stat') return h + chartPanel(m.charts || {}, sp, mt, info) + (sp === 'soccer' ? Photos.slot([info.id, m.date, mt]) : '') + '</div>';

  var rows = [];
  if (sp === 'soccer') {
    rows = [['출전시간(분)', st.minutes], ['평점', st.rating], ['포지션', st.position], ['득점', st.goals], ['도움', st.assists], ['슈팅', st.shots], ['유효슈팅', st.shotsOn],
      ['패스', st.passes], ['키패스', st.keyPasses], ['패스 성공', passText(st)], ['태클', st.tackles], ['인터셉트', st.interceptions],
      ['경합 승리', st.duelsWon], ['드리블 성공', st.dribblesWon], ['파울', st.foulsCommitted], ['경고', st.yellow], ['퇴장', st.red]];
  } else if (sp === 'baseball') {
    rows = isPitcher(info)
      ? [['이닝', st.inningsPitched], ['자책점', st.earnedRuns], ['피안타', st.hits], ['볼넷', st.baseOnBalls], ['탈삼진', st.strikeOuts], ['ERA', st.era], ['WHIP', st.whip]]
      : [['타수', st.atBats], ['안타', st.hits], ['홈런', st.homeRuns], ['타점', st.rbi], ['득점', st.runs], ['도루', st.stolenBases], ['볼넷', st.baseOnBalls], ['삼진', st.strikeOuts], ['타율', st.avg]];
  } else {
    rows = [['출전시간(분)', st.MIN != null ? Math.round(st.MIN * 10) / 10 : null], ['득점', st.PTS], ['리바운드', st.REB], ['어시스트', st.AST], ['스틸', st.STL], ['블록', st.BLK], ['턴오버', st.TOV],
      ['야투(FGM/FGA)', (st.FGM != null && st.FGA != null) ? st.FGM + '/' + st.FGA : null], ['3점(FG3M/FG3A)', (st.FG3M != null && st.FG3A != null) ? st.FG3M + '/' + st.FG3A : null], ['득실마진(+/-)', st.PLUS_MINUS]];
  }
  if (!m.stats) return h + '<div class="empty">이 경기의 선수 개인 세부 기록은 아직 없어요.<br>' + (sp === 'soccer' ? '무료 데이터(football-data.org)에서는 경기 스코어만 제공돼요.' : '데이터가 업데이트되면 표시돼요.') + '</div></div>';
  h += '<div class="box">';
  rows.forEach(function(x) { h += '<div class="row"><span>' + x[0] + '</span><b>' + val(x[1]) + '</b></div>'; });
  h += '</div>';
  if (sp === 'soccer') h += compareBars(st, (d.season || {}).total);
  return h + '</div>';
}

/* ===== 시작 ===== */
loadJson('./data/index.json')
  .then(function(data) {
    IDX = data;
    if (history.state && typeof history.state === 'object' && history.state.d !== undefined) S = history.state;
    try { history.replaceState(copyState(), ''); } catch (e) { /* 무시 */ }
    refresh();
  })
  .catch(function() {
    render('<div class="pad"><h2 style="margin-top:24px">해외파 코리안</h2><div class="empty">아직 수집된 데이터(data/index.json)가 없어요.<br>수집 프로그램이 실행되면 자동으로 표시됩니다.</div></div>');
  });
