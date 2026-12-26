'use strict';
/* 즐겨찾기(이 폰에만 저장)와 선수 추가 안내. app.js 의 화면 함수를 감싸서 동작해요. */
(function () {
  function favs() { try { return JSON.parse(localStorage.getItem('kt-fav') || '[]'); } catch (e) { return []; } }
  window.toggleFav = function (id) {
    var f = favs(), i = f.indexOf(id);
    if (i >= 0) f.splice(i, 1); else f.push(id);
    try { localStorage.setItem('kt-fav', JSON.stringify(f)); } catch (e) { /* 저장 불가 */ }
    draw();
  };
  var _head = head;
  head = function (title, sub, opts) {
    var h = _head(title, sub, opts);
    if (S.pl && opts && opts.tabs) {
      var on = favs().indexOf(S.pl) >= 0;
      h = h.replace('‹ 뒤로</button>', '‹ 뒤로</button><button class="bk" style="float:right" onclick="toggleFav(&quot;' + esc(S.pl) + '&quot;)">' + (on ? '★ 즐겨찾기 해제' : '☆ 즐겨찾기') + '</button>');
    }
    return h;
  };
  function box() {
    var list = favs().map(function (id) { return playerSum(id); }).filter(Boolean);
    var h = '<div class="lg"><span>★ 즐겨찾기</span></div>';
    if (!list.length) h += '<p class="note">선수 화면 오른쪽 위의 ☆를 누르면 여기에 모여요.</p>';
    list.forEach(function (p) {
      h += '<button class="card" onclick="go({sp:&quot;' + esc(p.sport) + '&quot;,pl:&quot;' + esc(p.id) + '&quot;})"><span>' + esc(p.name) + '<small>' + esc(p.team || '-') + '</small></span><span>›</span></button>';
    });
    var repo = IDX.repo && /^[\w.-]+\/[\w.-]+$/.test(IDX.repo) ? IDX.repo : null;
    if (repo) h += '<a class="card" target="_blank" rel="noopener" href="https://github.com/' + repo + '/actions/workflows/add-player.yml"><span>＋ 원하는 선수 추가<small>GitHub 에서 Run workflow → 종목·이름 입력</small></span><span>↗</span></a>';
    return h;
  }
  var _home = viewHome;
  viewHome = function () {
    var h = _home(), i = h.indexOf('<div class="pad">');
    return i < 0 ? h + box() : h.slice(0, i + 17) + box() + h.slice(i + 17);
  };
})();
