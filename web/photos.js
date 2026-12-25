'use strict';
/* 내가 직접 캡처한 그림을 '이 폰(브라우저)에만' 저장. 서버·GitHub 로 올리지 않아요. */
var Photos = (function () {
  var MAX = 1400;
  function db() {
    return new Promise(function (res, rej) {
      var r = indexedDB.open('kt-photos', 1);
      r.onupgradeneeded = function () { r.result.createObjectStore('p'); };
      r.onsuccess = function () { res(r.result); };
      r.onerror = function () { rej(r.error); };
    });
  }
  function run(mode, fn) {
    return db().then(function (d) {
      return new Promise(function (res, rej) {
        var tx = d.transaction('p', mode), req = fn(tx.objectStore('p'));
        tx.oncomplete = function () { d.close(); res(req.result); };
        tx.onerror = tx.onabort = function () { d.close(); rej(tx.error); };
      });
    });
  }
  function shrink(file) {
    return new Promise(function (res, rej) {
      var url = URL.createObjectURL(file), img = new Image();
      img.onload = function () {
        var k = Math.min(1, MAX / Math.max(img.width, img.height)), c = document.createElement('canvas');
        c.width = Math.round(img.width * k); c.height = Math.round(img.height * k);
        c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
        URL.revokeObjectURL(url);
        res(c.toDataURL('image/jpeg', 0.85));
      };
      img.onerror = function () { URL.revokeObjectURL(url); rej(new Error('image')); };
      img.src = url;
    });
  }
  function paint(slot) {
    var key = slot.getAttribute('data-key');
    run('readonly', function (s) { return s.get(key); }).then(function (data) {
      slot.textContent = '';
      if (data) {
        var img = document.createElement('img');
        img.src = data; img.alt = '내가 저장한 캡처';
        slot.appendChild(img);
        var del = document.createElement('button');
        del.className = 'chip'; del.textContent = '사진 삭제';
        del.onclick = function () {
          if (del.getAttribute('data-sure')) run('readwrite', function (s) { return s.delete(key); }).then(function () { paint(slot); });
          else { del.setAttribute('data-sure', '1'); del.textContent = '한 번 더 누르면 삭제'; }
        };
        slot.appendChild(del);
      }
      var label = document.createElement('label');
      label.className = 'chip'; label.textContent = data ? '사진 바꾸기' : '＋ 내 캡처 사진 추가';
      var input = document.createElement('input');
      input.type = 'file'; input.accept = 'image/*'; input.hidden = true;
      input.onchange = function () {
        if (!input.files[0]) return;
        shrink(input.files[0])
          .then(function (d) { return run('readwrite', function (s) { return s.put(d, key); }); })
          .then(function () { paint(slot); })
          .catch(function () { msg.textContent = '저장하지 못했어요. 다른 사진으로 다시 해보세요.'; });
      };
      label.appendChild(input);
      slot.appendChild(label);
      var msg = document.createElement('p');
      msg.className = 'note'; msg.textContent = '이 폰에만 저장돼요. 본인만 보는 용도로 쓰세요.';
      slot.appendChild(msg);
    }).catch(function () { slot.textContent = '이 브라우저에서는 사진을 저장할 수 없어요.'; });
  }
  function fill() {
    if (typeof indexedDB === 'undefined' || !document.querySelectorAll) return;
    Array.prototype.forEach.call(document.querySelectorAll('.photo-slot'), paint);
  }
  function slot(parts) {
    var key = parts.join('|').replace(/[&<>"']/g, '');
    return '<div class="photo-slot" data-key="' + key + '"></div>';
  }
  return { slot: slot, fill: fill };
})();
