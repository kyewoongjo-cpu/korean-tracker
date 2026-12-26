'use strict';
/* 라이브 탭: 저장된 경기 일정 기준으로 '지금 경기 중(추정)'과 24시간 안의 경기를 보여주고, 공식 중계처로만 연결. */
(function () {
  var HOURS = { soccer: 2.25, baseball: 3.5, basketball: 2.75 };
  var DEFAULT_LINKS = { mlb: 'https://www.mlb.com/tv', nba: 'https://www.nba.com/watch' };
  var items = null, loading = false, open = false, videos = {}, watching = null;
  var CP = ['쿠팡플레이', 'https://www.coupangplay.com'], SP = ['SPOTV NOW', 'https://www.spotvnow.co.kr'], AP = ['Apple TV', 'https://tv.apple.com'];
  var WHERE = { epl: [CP], ch: [CP], la: [CP], bun: [CP], l1fr: [CP], sa: [SP], mls: [AP, CP],
    'fd-PL': [CP], 'fd-ELC': [CP], 'fd-PD': [CP], 'fd-BL1': [CP], 'fd-FL1': [CP], 'fd-SA': [SP],
    mlb: [['MLB.TV', DEFAULT_LINKS.mlb]], nba: [['NBA 공식', DEFAULT_LINKS.nba]] };
  window.toggleWatch = function (id) { watching = watching === id ? null : id; draw(); };
  function screen(p) {
    var v = videos[p.id], h = '<div class="chart">';
    if (v && /^[A-Za-z0-9_-]{6,20}$/.test(v.videoId)) {
      h += '<div class="vid-frame"><iframe src="https://www.youtube.com/embed/' + v.videoId + '?autoplay=1" allow="autoplay; encrypted-media; fullscreen" allowfullscreen referrerpolicy="strict-origin-when-cross-origin" title="' + esc(v.title) + '"></iframe></div><p class="note">' + esc(v.channel) + ' 공식 생중계</p>';
    } else {
      h += '<p class="note">앱 안에서 틀 수 있는 공식 무료 생중계가 없어요. 아래 공식 중계처에서 볼 수 있어요(이용권이 필요할 수 있어요).</p>';
    }
    var links = (WHERE[p.leagueKey] || []).slice(), own = safeUrl((IDX.liveLinks || {})[p.leagueKey]);
    if (own) links.unshift(['등록한 중계처', own]);
    links.forEach(function (l) { h += '<a class="chip" style="display:inline-block;margin:4px" href="' + esc(l[1]) + '" target="_blank" rel="noopener noreferrer">' + esc(l[0]) + ' ↗</a>'; });
    if (!links.length) h += '<p class="note">확인된 중계처가 아직 없어요.</p>';
    return h + '</div>';
  }

  function load() {
    loading = true;
    fetch('./data/live.json?t=' + Date.now()).then(function (r) { return r.ok ? r.json() : {}; }).then(function (j) { videos = j.videos || {}; if (open) draw(); }).catch(function () { videos = {}; });
    Promise.all((IDX.players || []).map(function (p) {
      return ensurePlayer(p.id).then(function () { return p; });
    })).then(function (ps) {
      var now = Date.now(), out = [];
      ps.forEach(function (p) {
        ((PCACHE[p.id] || {}).matches || []).forEach(function (m) {
          var t = Date.parse(m.date);
          if (!m.upcoming || !/T\d/.test(String(m.date)) || isNaN(t)) return;
          if (t + (HOURS[p.sport] || 3) * 3600000 < now || t > now + 86400000) return;
          out.push({ p: p, m: m, t: t, live: t <= now });
        });
      });
      items = out.sort(function (a, b) { return a.t - b.t; });
      loading = false; draw();
    }).catch(function () { loading = false; items = []; draw(); });
  }
  window.toggleLive = function () { open = !open; if (open) { items = null; load(); } draw(); };

  function box() {
    var h = '<button class="card" onclick="toggleLive()"><span><b>● 라이브 · 오늘 경기</b><small>공식 중계처로만 연결해요</small></span><span>' + (open ? '▴' : '▾') + '</span></button>';
    if (!open) return h;
    if (loading || !items) return h + '<div class="loading">일정을 확인하는 중…</div>';
    if (!items.length) return h + '<div class="empty">지금 진행 중이거나 24시간 안에 예정된 경기가 없어요.</div>';
    items.forEach(function (x) {
      h += '<div class="card"><span><small>' + (x.live ? '🔴 경기 중(일정 기준 추정) · ' : '') + fmtKST(x.m.date) + '</small>' + esc(x.p.name) + '<br>' + esc(x.m.home || '-') + ' vs ' + esc(x.m.away || '-') + '</span>' +
        '<button class="chip" onclick="toggleWatch(&quot;' + esc(x.p.id) + '&quot;)">' + (watching === x.p.id ? '닫기' : '중계 화면') + '</button></div>';
      if (watching === x.p.id) h += screen(x.p);
    });
    return h;
  }
  var _home = viewHome;
  viewHome = function () {
    var h = _home(), i = h.indexOf('<div class="pad">');
    return i < 0 ? h + box() : h.slice(0, i + 17) + box() + h.slice(i + 17);
  };
})();
