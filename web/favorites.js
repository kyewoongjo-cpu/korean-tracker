'use strict';
/* 즐겨찾기(이 폰에만 저장)와 선수 추가 안내. app.js 의 화면 함수를 감싸서 동작해요. */
(function () {
  var ORDER = ['soccer', 'baseball', 'basketball'];
  var LABEL = { soccer: '⚽ 축구', baseball: '⚾ 야구', basketball: '🏀 농구' };
  function favs() { try { return JSON.parse(localStorage.getItem('kt-fav') || '[]'); } catch (e) { return []; } }
  window.toggleFav = function (id) {
    var f = favs(), i = f.indexOf(id);
    if (i >= 0) f.splice(i, 1); else f.push(id);
    try { localStorage.setItem('kt-fav', JSON.stringify(f)); } catch (e) { /* 저장 불가 */ }
    draw();
  };
  window.openFav = function () {
    go({ sp: null, grp: null, country: null, stLg: null, pl: null, m: null, view: 'fav', favSp: 'all' });
  };
  var _head = head;
  head = function (title, sub, opts) {
    var h = _head(title, sub, opts);
    if (S.pl && opts && opts.tabs) {
      var on = favs().indexOf(S.pl) >= 0;
      var btn = '<button class="bk" onclick="toggleFav(&quot;' + esc(S.pl) + '&quot;)">' + (on ? '★ 즐겨찾기 해제' : '☆ 즐겨찾기') + '</button>';
      if (h.indexOf('<span id="hd-r"></span>') >= 0) h = h.replace('<span id="hd-r"></span>', btn);
      else h = h.replace('‹ 뒤로</button>', '‹ 뒤로</button>' + btn);
    }
    return h;
  };
  function favCard(p) {
    var av = safeUrl(p.photo) ? '<img class="thumb-av" src="' + esc(safeUrl(p.photo)) + '" alt="" onerror="this.style.display=\'none\'">' : '';
    var sub = [p.team || '-', p.leagueName || ''].filter(Boolean).join(' · ');
    return '<div class="card" style="padding:10px 12px">' +
      '<button type="button" class="card-l" style="background:none;border:0;padding:4px 0;color:inherit;text-align:left;font-size:15px" onclick="go({sp:&quot;' + esc(p.sport) + '&quot;,pl:&quot;' + esc(p.id) + '&quot;})">' +
      av + '<span><b>' + esc(p.name) + '</b><small>' + esc(sub) + '</small></span></button>' +
      '<button type="button" class="lg-btn" aria-label="즐겨찾기 해제" onclick="toggleFav(&quot;' + esc(p.id) + '&quot;)">★</button>' +
      '</div>';
  }
  function addPlayerCard() {
    var repo = IDX.repo && /^[\w.-]+\/[\w.-]+$/.test(IDX.repo) ? IDX.repo : null;
    if (!repo) return '';
    return '<div class="lg" style="margin-top:18px"><span>선수 관리</span></div>' +
      '<a class="card" target="_blank" rel="noopener" href="https://github.com/' + repo + '/actions/workflows/add-player.yml"><span>＋ 원하는 선수 추가<small>GitHub 에서 Run workflow → 종목·이름 입력</small></span><span>↗</span></a>';
  }
  window.viewFav = function () {
    var sp = S.favSp || 'all';
    var list = favs().map(function (id) { return playerSum(id); }).filter(Boolean);
    var h = head('★ 즐겨찾기', '이 기기에 저장된 관심 선수 ' + list.length + '명') + '<div class="pad">';
    h += '<div class="chips">';
    h += '<button class="chip ' + (sp === 'all' ? 'on' : '') + '" ' + act({ favSp: 'all' }) + '>전체 (' + list.length + ')</button>';
    ORDER.forEach(function (k) {
      var cnt = list.filter(function (p) { return p.sport === k; }).length;
      h += '<button class="chip ' + (sp === k ? 'on' : '') + '" ' + act({ favSp: k }) + '>' + LABEL[k] + ' (' + cnt + ')</button>';
    });
    h += '</div>';
    if (!list.length) {
      return h + '<div class="empty">아직 즐겨찾기한 선수가 없어요.<br>선수 화면 오른쪽 위의 ☆를 누르면 여기에 모여요.</div>' + addPlayerCard() + '</div>';
    }
    var targets = sp === 'all' ? ORDER : [sp];
    var shown = 0;
    targets.forEach(function (k) {
      var subList = list.filter(function (p) { return p.sport === k; });
      if (!subList.length) return;
      shown += subList.length;
      h += '<div class="lg"><span>' + LABEL[k] + ' (' + subList.length + '명)</span></div>';
      subList.forEach(function (p) { h += favCard(p); });
    });
    if (!shown) {
      h += '<div class="empty">' + LABEL[sp] + '에 즐겨찾기한 선수가 없어요.</div>';
    }
    return h + addPlayerCard() + '</div>';
  };
  function box() {
    var list = favs().map(function (id) { return playerSum(id); }).filter(Boolean);
    return '<button class="card" style="margin-top:14px" onclick="openFav()"><span><b>★ 즐겨찾기</b><small>축구 · 야구 · 농구별로 모아보기</small></span><span style="color:var(--sub)">' + list.length + '명 ›</span></button>';
  }
  var _home = viewHome;
  viewHome = function () {
    var h = _home(), marker = '<p class="foot">';
    var i = h.indexOf(marker);
    if (i >= 0) return h.slice(0, i) + box() + h.slice(i);
    var j = h.lastIndexOf('</div>');
    return j >= 0 ? h.slice(0, j) + box() + h.slice(j) : h + box();
  };
})();
