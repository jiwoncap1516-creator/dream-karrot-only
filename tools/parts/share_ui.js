  /* ── 2면 목록 — 검색 · 선택 · 전체 다운/카톡 공유 ── */
  function shareQuery(x) {
    var q = String(state.shQ || '').trim().toLowerCase();
    if (!q) return true;
    var m = shareItem(x) || {};
    var hay = [x.no, noLabel(x.no), x.name, x.note, x.desc, shareSizeOf(x), sharePriceOf(x) ? String(sharePriceOf(x)) : '',
      m.collect, m.name].filter(Boolean).join(' ').toLowerCase();
    if (hay.indexOf(q) >= 0) return true;
    var q2 = q.replace(/[,\s원]/g, '');
    return !!q2 && hay.replace(/[,\s원]/g, '').indexOf(q2) >= 0;
  }
  function shareRowsVisible() {
    return share.items.filter(function (x) { return shareQuery(x); });
  }
  function shareSelPaint() {
    var n = Object.keys(sharePick).length;
    var all = shareRowsVisible();
    var allOn = all.length > 0 && all.every(function (x) { return !!sharePick[x.id]; });
    var b = $('shSelAll');
    if (b) {
      b.classList.toggle('on', allOn);
      b.setAttribute('aria-pressed', allOn ? 'true' : 'false');
      b.title = allOn ? T('전체 해제') : T('전체 선택');
      var t = b.querySelector('.selb-t');
      if (t) t.textContent = allOn ? T('전체 해제') : T('전체 선택');
    }
    var cnt = $('shCount');
    if (cnt) {
      cnt.textContent = share.items.length
        ? T('전체 {n}개 · 선택 {m}개 → 선택이 없으면 전체에 적용돼요', { n: share.items.length, m: n || all.length })
        : '';
    }
  }
  function shareSelToggle(id) {
    if (sharePick[id]) delete sharePick[id]; else sharePick[id] = 1;
    share.sig = '';
    renderShare(true);
  }
  function shareSelAll() {
    var all = shareRowsVisible();
    var allOn = all.length > 0 && all.every(function (x) { return !!sharePick[x.id]; });
    if (allOn) all.forEach(function (x) { delete sharePick[x.id]; });
    else all.forEach(function (x) { sharePick[x.id] = 1; });
    share.sig = '';
    renderShare(true);
  }
  function sharePicked() {
    return share.items.filter(function (x) { return !!sharePick[x.id]; });
  }
  function shareBulkTargets() {
    var p = sharePicked();
    return p.length ? p : shareRowsVisible();
  }
  function shareSigCalc() {
    var rows = shareRowsVisible();
    return JSON.stringify([curLang, share.mode, share.items.length, Object.keys(sharePick), rows.map(function (x) {
      return [x.id, x.no, x.price, x.note, x.name, x.desc, x.chest, x.len, x.size || '', x.ts, x.n, (x.ths || []).length];
    })]);
  }
  function renderShare(force) {
    var box = $('shList');
    if (!box) return;
    paintShareUndo();
    var rows = shareRowsVisible();
    var sig = shareSigCalc();
    if (!force && sig === share.sig) { shareSelPaint(); return; }
    share.sig = sig;

    box.textContent = '';
    if (share.mode !== 'live') {
      var nc = h('div', 'empty');
      nc.innerHTML = T('<b>공용 저장소에 연결되지 않았어요</b><span>인터넷이 연결되면 여기에 상품이 보여요.</span>');
      var rc = h('button', 'linkbtn', '🔄 다시 연결');
      rc.type = 'button';
      rc.addEventListener('click', function () { startSync(); });
      nc.appendChild(rc);
      box.appendChild(nc);
      shareSelPaint();
      return;
    }
    if (!rows.length) {
      var emp = h('div', 'empty');
      emp.innerHTML = share.items.length
        ? T('<b>조건에 맞는 상품이 없어요</b><span>검색어를 바꿔 보세요.</span>')
        : T('<b>아직 올린 상품이 없어요</b><span>1번 <i>촬영·분할</i>에서 사진을 분할해 올리면<br>여기서 확인·복사·다운할 수 있어요.</span>');
      box.appendChild(emp);
      shareSelPaint();
      return;
    }
    rows.forEach(function (x) { box.appendChild(shareCard(x)); });
    sharePreloadList(rows);
    shareSelPaint();
  }

  /* 카드에 보여줄 사진 — 분할컷만 (원본은 카드에 보이지 않게) */
  function shareShowRows(x) {
    var rows = share.rows[x.id];
    if (!rows || !rows.length) return null;
    var keep = rows.filter(function (r) { return r.kind !== 'orig'; });
    return keep.length ? keep : rows;
  }
  function shareStripData(x) {
    var rows = shareShowRows(x);
    if (rows) return rows.map(function (r) { return r.d; });
    return (x.ths || []).slice(0, SHARE_THUMBS);
  }
  function shareBuildStrip(x) {
    var strip = h('div', 'sstrip');
    var ths = shareStripData(x);
    if (!ths.length) {
      var ph0 = h('div', 'sth');
      ph0.textContent = '📷';
      strip.appendChild(ph0);
    }
    ths.forEach(function (src, i) {
      var b = h('button', 'sth');
      b.type = 'button';
      b.setAttribute('aria-label', T('{no} 사진 {i} 크게 보기', { no: x.no || '', i: i + 1 }));
      var im = document.createElement('img');
      im.alt = '';
      im.loading = 'lazy';
      im.decoding = 'async';
      im.src = src;
      b.appendChild(im);
      b.addEventListener('click', function () { shareZoom(x, i); });
      strip.appendChild(b);
    });
    if ((x.n || 0) > ths.length) {
      var mb = h('button', 'sth');
      mb.type = 'button';
      mb.setAttribute('aria-label', T('{n}장 더 보기', { n: x.n - ths.length }));
      mb.appendChild(h('span', 'more', '+' + (x.n - ths.length)));
      mb.addEventListener('click', function () { shareZoom(x, ths.length); });
      strip.appendChild(mb);
    }
    return strip;
  }
  function sharePaintStrip(x) {
    var card = document.querySelector('#shList .scard[data-id="' + x.id + '"]');
    if (!card) return;
    var old = card.querySelector('.sstrip');
    if (old) { old.parentNode.replaceChild(shareBuildStrip(x), old); }
  }

  /* 📋 복사 — 품번 · 상품명 · 가단/총장/사이즈만 짧게 */
  function shareCopyItem(x) {
    var lines = [];
    var no = noLabel(x.no) || '';
    if (no) lines.push(no);
    var name = shareNameOf(x);
    if (name) lines.push(name);
    var chest = shareChestOf(x), len = shareLenOf(x);
    if (numOk(chest)) lines.push(T('가단') + ' ' + fmtCm(chest) + 'cm (' + toInch(chest) + '")');
    if (numOk(len)) lines.push(T('총장') + ' ' + fmtCm(len) + 'cm (' + toInch(len) + '")');
    var size = shareSizeOf(x);
    if (size) lines.push(T('사이즈') + ' ' + size);
    var txt = lines.join('\n');
    if (!txt) { toast('복사할 내용이 없어요'); return; }
    copyText(txt, T('{no} 복사됨 ✓', { no: no }));
  }

  /* ── 📥 전체 한 번에 다운 · 💬 카톡 공유 (선택이 있으면 선택한 상품, 없으면 전체) ── */
  function shareNeedRows(list) {
    var jobs = list.map(function (x) { return shareRows(x).catch(function () { return null; }); });
    return Promise.all(jobs);
  }
  function shareBulkTargetsInfo() {
    var targets = shareBulkTargets();
    var picks = [], names = [];
    targets.forEach(function (x) {
      var pick = shareScopeRows(share.rows[x.id] || []);
      var ns = shareNamesFor(x.no, pick);
      pick.forEach(function (r, i) { picks.push(r); names.push(ns[i]); });
    });
    return { targets: targets, picks: picks, names: names };
  }
  function shareBulkDownload(btn) {
    var targets = shareBulkTargets();
    if (!targets.length) { toast('저장할 사진이 없어요 · 사진을 먼저 확인해 주세요'); return; }
    if (btn) btn.disabled = true;
    toast('사진 불러오는 중…');
    shareNeedRows(targets).then(function () {
      if (btn) btn.disabled = false;
      var info = shareBulkTargetsInfo();
      if (!info.picks.length) { toast('저장할 사진이 없어요 · 사진을 먼저 확인해 주세요'); return; }
      var list = info.picks.map(function (r) { return r.d; });
      shareDownloadAll(list, info.names);
    });
  }
  function shareBulkShare() {
    var targets = shareBulkTargets();
    if (!targets.length) { toast('사진이 없어요'); return; }
    var missing = targets.filter(function (x) { return !share.rows[x.id]; });
    if (missing.length) {
      missing.forEach(sharePreloadOne);
      toast('사진 준비 중… 1초 후 다시 눌러 주세요');
      return;
    }
    var info = shareBulkTargetsInfo();
    var picks = info.picks, names = info.names;
    if (!picks.length) { toast('사진이 없어요'); return; }
    var max = Math.min(picks.length, SHARE_SEND_MAX);
    var sent = null;
    for (var n = max; n >= 1; n--) {
      var files = shareFilesFrom(picks, names, n);
      if (files && files.length === n && shareCanSend(files)) { sent = files; break; }
    }
    if (!sent) { toast('이 폰에서는 공유 창이 안 열려요 · ⬇️ 다운을 눌러 주세요'); return; }
    try {
      var p = navigator.share({ files: sent });
      if (picks.length > sent.length) toast('{n}장까지 함께 보냈어요 · 나머지는 ⬇️ 다운으로', { n: sent.length });
      else toast('{n}장 공유 창을 열었어요 · 카톡에서 사진 저장', { n: sent.length });
      if (p && p.then) p.then(null, function (e) {
        if (e && e.name === 'AbortError') return;
        toast('공유 창이 안 열렸어요 · ⬇️ 다운을 눌러 주세요');
      });
    } catch (e) {
      if (e && e.name === 'AbortError') return;
      toast('공유 창이 안 열렸어요 · ⬇️ 다운을 눌러 주세요');
    }
  }

  function shareCard(x) {
    var el = h('article', 'scard compact' + (sharePick[x.id] ? ' picked' : ''));
    el.dataset.id = x.id;

    /* 위 — 체크 · 품번 · 시간 · 삭제 */
    var top = h('div', 'stop');
    var onPick = !!sharePick[x.id];
    var ck = h('button', 'ckc' + (onPick ? ' on' : ''), onPick ? '✓' : '');
    ck.type = 'button';
    ck.setAttribute('aria-pressed', onPick ? 'true' : 'false');
    ck.setAttribute('aria-label', T('{no} 고르기', { no: noLabel(x.no) || '' }));
    ck.addEventListener('click', function () { shareSelToggle(x.id); });
    top.appendChild(ck);
    top.appendChild(h('b', 'sno', x.no ? noLabel(x.no) : T('품번 없음')));
    top.appendChild(h('span', 'stm', shareTime(x.ts) + (x.n ? ' · ' + T('{n}장', { n: x.n }) : '')));
    var eb = h('button', 'mini', '✏️');
    eb.type = 'button';
    eb.title = T('✏️ 수정');
    eb.setAttribute('aria-label', T('✏️ 수정'));
    eb.style.marginLeft = 'auto';
    eb.addEventListener('click', function () { shareEditOpen(x); });
    top.appendChild(eb);
    var db = h('button', 'mini', '🗑');
    db.type = 'button';
    db.title = T('삭제');
    db.setAttribute('aria-label', T('삭제'));
    db.addEventListener('click', function () { shareDeleteUndo(x); });
    top.appendChild(db);
    el.appendChild(top);

    /* 한 줄 상품명 (AI가 쓴 이름 · 길면 …) */
    var nm = shareNameOf(x);
    if (nm) el.appendChild(h('p', 'sname', nm));

    /* 작은 썸네일 스트립 — 분할된 사진 (탭하면 크게 보기) */
    el.appendChild(shareBuildStrip(x));

    /* 가단 · 총장 · 사이즈 — 한 줄 */
    var meas = [];
    if (numOk(shareChestOf(x))) meas.push(T('가단') + ' ' + fmtCm(shareChestOf(x)) + 'cm');
    if (numOk(shareLenOf(x))) meas.push(T('총장') + ' ' + fmtCm(shareLenOf(x)) + 'cm');
    if (shareSizeOf(x)) meas.push(shareSizeOf(x));
    el.appendChild(h('p', 'sspec', meas.length ? meas.join(' · ') : T('가단·총장 없음')));

    /* 복사 · 다운 · 카톡 공유 */
    var acts = h('div', 'sacts three');
    var cp = h('button', 'sact copy', '📋 ' + T('복사'));
    cp.type = 'button';
    cp.title = T('품번·가단·사이즈·상품명을 복사');
    cp.addEventListener('click', function () { shareCopyItem(x); });
    var sv = h('button', 'sact save', T('⬇️ 다운'));
    sv.type = 'button';
    sv.title = T('분할 사진을 모두 저장');
    sv.addEventListener('click', function () { shareSaveAll(x, sv); });
    shareSavePaint(x, sv);
    var sh = h('button', 'sact share', T('📤 카톡 공유'));
    sh.type = 'button';
    sh.title = T('분할 사진을 모두 카톡 등으로 공유');
    sh.addEventListener('click', function () { shareSend(x, sh); });
    acts.append(cp, sv, sh);
    el.appendChild(acts);
    return el;
  }
  var descOpen = {};

  /* ══════════════════ 2번 탭 ✏️ 수정 · 🗑 삭제 → ↩️ 복구 ══════════════════
     공용 저장소(shops/{SHOP}/share) 안의 이 앱 상품만 바꾼다. 삭제는 그 상품 문서와 사진 문서를 통째로 스냅샷해 둔 뒤
     지우고, [↩️ 복구]를 누르면 같은 id 로 문서·사진을 그대로 다시 쓴다. */
  var shareUndo = [];
  function paintShareUndo() {
    var b = $('shUndo');
    if (!b) return;
    b.hidden = !shareUndo.length;
    if (shareUndo.length) b.title = T('방금 삭제한 상품 복구 ({n}건)', { n: shareUndo.length });
  }
  function shareDeleteUndo(x) {
    if (!window.confirm(T('{no} 을(를) 지울까요?', { no: noLabel(x.no) || '' }))) return;
    if (share.mode !== 'live' || !sync.fs) { toast('공용 저장소에 연결된 뒤에 바꿀 수 있어요'); return; }
    var id = x.id;
    var snap = { id: id, doc: null, photos: [] };
    var getDocP = sync.fs.getDoc ? sync.fs.getDoc(shareDocRef(id)) : Promise.resolve(null);
    Promise.resolve(getDocP).then(function (d) {
      snap.doc = (d && d.exists && d.exists()) ? (d.data() || {}) : null;
      return sync.fs.getDocs(sharePhotoColRef(id));
    }).then(function (qs) {
      var ops = [];
      qs.forEach(function (d) {
        snap.photos.push({ id: d.id, data: d.data() || {} });
        ops.push(sync.fs.deleteDoc(d.ref));
      });
      return Promise.all(ops);
    }).then(function () {
      if (!snap.doc) throw new Error('missing');
      return sync.fs.deleteDoc(shareDocRef(id));
    }).then(function () {
      shareUndo.push(snap);
      if (shareUndo.length > 5) shareUndo.shift();
      delete share.photos[id]; delete share.rows[id]; delete sharePick[id];
      share.items = share.items.filter(function (it) { return it.id !== id; });
      share.sig = '';
      renderShare(true);
      toast('삭제했어요 · ↩️ 복구로 되돌릴 수 있어요');
    }, function () {
      toast('삭제하지 못했어요 · 잠시 뒤 다시 눌러 주세요');
    });
  }
  function shareItemFromDoc(id, o) {
    return {
      id: id, no: o.no || '', price: +o.price || 0, note: o.note || '', name: o.name || '',
      chest: o.chest || '', len: o.len || '', size: o.size || '', desc: o.desc || '',
      ts: +o.ts || 0, at: +o.at || 0, uid: o.uid || '', n: +o.n || 0,
      done: !!o.done, doneAt: +o.doneAt || 0, aiAt: +o.aiAt || 0, aiSex: o.aiSex || '',
      bjq: +o.bjq || 0, kno: o.kno || '', kdt: o.kdt || '',
      ths: Array.isArray(o.ths) ? o.ths.filter(Boolean) : []
    };
  }
  function shareUndoDo() {
    var snap = shareUndo[shareUndo.length - 1];
    if (!snap) { toast('복구할 내역이 없어요'); return; }
    if (share.mode !== 'live' || !sync.fs) { toast('공용 저장소에 연결된 뒤에 바꿀 수 있어요'); return; }
    var chain = Promise.resolve();
    if (snap.doc) {
      chain = chain.then(function () { return sync.fs.setDoc(shareDocRef(snap.id), snap.doc); });
    }
    (snap.photos || []).forEach(function (p) {
      chain = chain.then(function () {
        return sync.fs.setDoc(sync.fs.doc(sync.db, 'shops', SHOP, 'share', snap.id, 'photos', p.id), p.data);
      });
    });
    chain.then(function () {
      shareUndo.pop();
      delete share.rows[snap.id]; delete share.photos[snap.id];
      if (snap.doc && !share.items.some(function (it) { return it.id === snap.id; })) {
        share.items = [shareItemFromDoc(snap.id, snap.doc)].concat(share.items);
      }
      share.sig = '';
      renderShare(true);
      toast('↩️ 되돌렸어요');
    }, function () {
      toast('복구하지 못했어요 · 잠시 뒤 다시 눌러 주세요');
      paintShareUndo();
    });
  }
  /* ✏️ 상품 수정 — 품번·상품명·가단·총장·사이즈를 대시보드에 바로 저장(merge) */
  function shareEditOpen(x) {
    $('shEditId').value = x.id;
    $('shEditNo').value = x.no || '';
    $('shEditName').value = shareNameOf(x);
    $('shEditChest').value = numOk(shareChestOf(x)) ? fmtCm(shareChestOf(x)) : '';
    $('shEditLen').value = numOk(shareLenOf(x)) ? fmtCm(shareLenOf(x)) : '';
    $('shEditSize').value = shareSizeOf(x);
    openSheet('shEditSheet');
  }
  function shareEditSubmit() {
    var id = $('shEditId').value;
    var x = null;
    for (var i = 0; i < share.items.length; i++) if (share.items[i].id === id) { x = share.items[i]; break; }
    if (!x) { closeSheet('shEditSheet'); return; }
    var clean = function (v) { return String(v || '').replace(/[^0-9.]/g, '').replace(/(\..*)\./g, '$1'); };
    var patch = {
      no: String($('shEditNo').value || '').replace(/[^0-9A-Za-z_-]/g, '').slice(0, 12).toUpperCase(),
      name: String($('shEditName').value || '').trim().slice(0, 80),
      chest: clean($('shEditChest').value),
      len: clean($('shEditLen').value),
      size: String($('shEditSize').value || '').trim().slice(0, 12)
    };
    shareEditSave(x, patch).then(function () {
      share.sig = '';
      closeSheet('shEditSheet');
      renderShare(true);
      toast('✏️ 상품을 수정했어요');
    }, function () {
      toast('수정을 저장하지 못했어요 · 연결을 확인해 주세요');
    });
  }

