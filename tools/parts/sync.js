  var SHOP = 'dream-karrot-only';   /* Firestore: shops/dream-karrot-only/** — 기존 매장 경로 shops/dream/** 와 100% 분리 */
  var SYNC_FIELDS = ['no', 'collect', 'name', 'price', 'chest', 'len', 'size', 'note', 'desc', 'cuts', 'createdAt', 'updatedAt', 'thumb'];
  var sync = {
    mode: 'off', db: null, fs: null, uid: '', sig: {}, pushed: {}, lastAt: 0,
    timer: null, pending: null, err: '', backfill: false
  };

  function itemsCol() { return sync.fs.collection(sync.db, 'shops', SHOP, 'items'); }
  function itemDoc(id) { return sync.fs.doc(sync.db, 'shops', SHOP, 'items', id); }
  function metaDoc() { return sync.fs.doc(sync.db, 'shops', SHOP, 'meta', 'main'); }

  function pickSync(it) {
    var o = {};
    SYNC_FIELDS.forEach(function (k) { o[k] = it[k] === undefined ? null : it[k]; });
    return o;
  }
  function fromRemote(r) {
    return {
      id: r.id, no: r.no || '', collect: r.collect || '', name: r.name || '',
      price: r.price || 0, chest: r.chest || '', len: r.len || '', size: r.size || '',
      note: r.note || '', desc: r.desc || '', cuts: r.cuts || 0,
      createdAt: r.createdAt || Date.now(), updatedAt: r.updatedAt || Date.now(),
      photoKey: '', packKey: '', thumb: r.thumb || '', packThumb: ''
    };
  }
  /* 최신 updatedAt이 이기는 방식(같은 상품을 두 폰에서 만졌을 때) */
  function mergeRemote(it, r) {
    var rt = +r.updatedAt || 0, lt = +it.updatedAt || 0;
    if (rt > lt) {
      SYNC_FIELDS.forEach(function (k) { if (k in r) it[k] = r[k]; });
      it.updatedAt = rt;
    }
    if (!it.thumb && r.thumb) it.thumb = r.thumb;
    return rt > lt;
  }

  function paintSync() {
    var el = $('syncNote');
    if (!el) return;
    var s;
    if (sync.mode === 'live') s = T('공용 저장소 연결됨 · 실시간 공유');
    else if (sync.mode === 'connecting') s = T('공용 저장소 연결 중…');
    else s = T('이 폰에만 저장 중');
    if (el.textContent !== s) el.textContent = s;
  }

  function startSync() {
    if (sync.mode === 'live') return Promise.resolve('live');
    if (sync.pending) return sync.pending;
    sync.mode = 'connecting';
    paintSync();
    var base = 'https://www.gstatic.com/firebasejs/' + FB_VER + '/';
    sync.pending = Promise.all([
      import(base + 'firebase-app.js'),
      import(base + 'firebase-auth.js'),
      import(base + 'firebase-firestore.js')
    ]).then(function (mods) {
      var appMod = mods[0], authMod = mods[1], fsMod = mods[2];
      var app = (appMod.getApps && appMod.getApps().length) ? appMod.getApp() : appMod.initializeApp(FB_CONF);
      sync.fs = fsMod;
      sync.db = fsMod.getFirestore(app);
      var auth = authMod.getAuth(app);
      var p = auth.currentUser ? Promise.resolve(auth.currentUser)
        : authMod.signInAnonymously(auth).then(function (c) { return c.user; });
      return p.then(function (u) {
        sync.uid = (u && u.uid) || '';
        /* 공용 OpenAI 키 (shops/common/config/openai) — 읽기만 */
        try {
          sync.fs.getDoc(sync.fs.doc(sync.db, 'shops', 'common', 'config', 'openai')).then(function (d) {
            if (d && d.exists && d.exists()) {
              sharedAiKey = (d.data() || {}).apiKey || '';
              paintAIKey();
            }
          }).catch(function () {});
        } catch (e) {}
      });
    }).then(function () {
      sync.mode = 'live';
      sync.pending = null;
      paintSync();
      listenAll();
      listenShare();
      if (typeof ksListen === 'function') ksListen();
      pushMeta();
      setTimeout(backfillThumbs, 1200);
      if (state.tab === 'share') renderShare(true);
      if (state.tab === 'kship') renderKs(true);
      return 'live';
    }).catch(function (e) {
      sync.err = String((e && e.message) || e);
      sync.mode = 'local';
      sync.pending = null;
      paintSync();
      return 'offline';
    });
    return sync.pending;
  }

  function listenAll() {
    var f = sync.fs;
    f.onSnapshot(itemsCol(), function (qs) {
      var remote = {};
      qs.forEach(function (d) { var o = d.data() || {}; o.id = d.id; remote[d.id] = o; });
      sync.lastAt = Date.now();
      applyRemoteItems(remote);
      paintSync();
    }, function (e) {
      sync.err = 'listen:' + String((e && e.message) || e);
      paintSync();
    });
    f.onSnapshot(metaDoc(), function (snap) {
      if (!snap.exists()) return;
      var m = snap.data() || {};
      var changed = false;
      if (m.nextNo && m.nextNo !== meta.nextNo) { meta.nextNo = m.nextNo; changed = true; }
      if (typeof m.note === 'string' && m.note !== meta.note && m.uid !== sync.uid) { meta.note = m.note; changed = true; }
      if (changed) {
        saveMetaRaw();
        try { paintHeadNo(); } catch (e) {}
      }
    }, function () {});
  }

  function applyRemoteItems(remote) {
    var byId = {};
    items.forEach(function (it) { byId[it.id] = it; });
    var next = [], added = [], gone = 0;
    items.forEach(function (it) {
      var r = remote[it.id];
      if (!r) {
        if (sync.sig[it.id] || sync.pushed[it.id]) {
          delete sync.sig[it.id];
          delete sync.pushed[it.id];
          gone++;
          return;
        }
        next.push(it);
        return;
      }
      if (mergeRemote(it, r)) sync.sig[it.id] = JSON.stringify(pickSync(it));
      next.push(it);
    });
    Object.keys(remote).forEach(function (id) {
      if (byId[id]) return;
      var it = fromRemote(remote[id]);
      var mine = !!(remote[id].uid && remote[id].uid === sync.uid);
      next.push(it);
      sync.sig[id] = JSON.stringify(pickSync(it));
      sync.pushed[id] = true;
      if (!mine) added.push(it);
    });
    items = next;
    saveItemsRaw();
    if (state.tab === 'share') renderShare();
    if (added.length) toast('새 상품이 올라왔어요 · {no}', { no: noLabel(added[0].no) || '' });
    else if (gone) toast('다른 폰에서 지운 상품을 정리했어요');
    schedulePush();
  }

  function schedulePush() {
    if (sync.mode !== 'live' || !sync.fs) return;
    if (sync.timer) return;
    sync.timer = setTimeout(function () { sync.timer = null; pushChanges(); }, 350);
  }

  function pushChanges() {
    if (sync.mode !== 'live' || !sync.fs) return;
    var f = sync.fs, cur = {}, ops = [];
    items.forEach(function (it) {
      cur[it.id] = it;
      var sig = JSON.stringify(pickSync(it));
      if (sync.sig[it.id] === sig) return;
      ops.push({ id: it.id, sig: sig, f: pickSync(it) });
    });
    var dels = Object.keys(sync.sig).filter(function (id) { return !cur[id]; });
    ops.forEach(function (o) {
      var payload = o.f;
      payload.uid = sync.uid;
      f.setDoc(itemDoc(o.id), payload, { merge: true }).then(function () {
        sync.sig[o.id] = o.sig;
        sync.pushed[o.id] = true;
      }).catch(function (e) { sync.err = 'push:' + String((e && e.message) || e); paintSync(); });
    });
    dels.forEach(function (id) {
      f.deleteDoc(itemDoc(id)).then(function () {
        delete sync.sig[id];
        delete sync.pushed[id];
      }).catch(function () {});
    });
  }

  function pushMeta() {
    if (sync.mode !== 'live' || !sync.fs) return;
    try {
      sync.fs.setDoc(metaDoc(), {
        nextNo: meta.nextNo || '', note: meta.note || '', updatedAt: Date.now(), uid: sync.uid
      }, { merge: true }).catch(function () {});
    } catch (e) {}
  }

  /* 사진은 폰에 원본 그대로, 공용 저장소에는 작은 썸네일만 */
  function thumbFromImg(img, maxSide, q) {
    return shrinkToBlob(img, maxSide || 560, q || 0.6).then(function (b) {
      if (!b) return '';
      return blobToDataURL(b).catch(function () { return ''; });
    }).catch(function () { return ''; });
  }
  function thumbFromBlob(blob, maxSide, q) {
    if (!blob) return Promise.resolve('');
    var u = URL.createObjectURL(blob);
    return loadImage(u).then(function (img) { return thumbFromImg(img, maxSide, q); })
      .catch(function () { return ''; })
      .then(function (r) { URL.revokeObjectURL(u); return r; });
  }
  function backfillThumbs() {
    if (sync.backfill || sync.mode !== 'live') return;
    sync.backfill = true;
    var todo = items.filter(function (it) { return it.photoKey && !it.thumb; }).slice(0, 60);
    if (!todo.length) return;
    var i = 0;
    function step() {
      if (i >= todo.length) { schedulePush(); return; }
      var it = todo[i++];
      idbGet(it.photoKey).then(function (b) { return thumbFromBlob(b, 560, 0.6); }).then(function (d) {
        if (d) it.thumb = d;
        saveItemsRaw(); setTimeout(step, 120);
      }, function () { setTimeout(step, 120); });
    }
    setTimeout(step, 400);
  }

  function bootSync() { startSync(); }
  function syncLock() {
    var on = !!document.querySelector('.sheet.on') || !!document.querySelector('.zoom.on');
    document.body.classList.toggle('lock', on);
  }

