  /* ══════════════════ 🚚 당근 출고 v2 — 사진 2장 → AI 5칸 → 📋 출고지시서 → ✅ 출고 완료·매출 ══════════════════
     · 시안(work/_karrot_kship_v2_preview) 그대로: ① 상품 사진 + ② 수거 정보 두 장을 올리면
       AI가 품번(no · A013) · 출고 날짜(kdate · MM/DD) · 수거번호(kno) · 상품명(name) · 판매금액(price) 5칸을 채운다
     · 📋 출고지시서 만들기 → 지시서 카드(사진·품번·상품명·판매금액·수거번호·출고 날짜 · ✅ 출고 완료 · 📤 카톡으로 보내기)
     · ✅ 출고 완료 → 매출 합산 + 연결된 2번(상품 다운) 상품 비움 · 수거일별 묶음 유지
     · 저장: localStorage 'dkonly_ks_v1' + Firestore shops/dream-karrot-only/{dispatches, done} · sales/main
       (같은 Firestore 프로젝트 · 새 경로 — 기존 매장 데이터 shops/dream/** 는 건드리지 않는다) */
  function esc(s) {
    return String(s === undefined || s === null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function ksPad2(n) { n = String(n); return n.length < 2 ? '0' + n : n; }
  function ksYmNow() { var d = new Date(); return d.getFullYear() + '-' + ksPad2(d.getMonth() + 1); }
  function ksDefaultSales() { return { month: ksYmNow(), monthTotal: 0, total: 0, count: 0, updatedAt: 0 }; }
  function ksNormDate(s) {
    var v = String(s || '').trim();
    if (!v) return '';
    var m = v.match(/(\d{1,2})\s*[\/.\-월]\s*(\d{1,2})/);
    if (m) {
      var mm = Math.min(12, Math.max(1, parseInt(m[1], 10)));
      var dd = Math.min(31, Math.max(1, parseInt(m[2], 10)));
      return ksPad2(mm) + '/' + ksPad2(dd);
    }
    /* 1218 · 917 처럼 구분자 없이 친 숫자도 MM/DD로 */
    var d4 = v.match(/^(\d{1,2})(\d{2})$/);
    if (d4) {
      var m2 = Math.min(12, Math.max(1, parseInt(d4[1], 10)));
      var d2 = Math.min(31, Math.max(1, parseInt(d4[2], 10)));
      return ksPad2(m2) + '/' + ksPad2(d2);
    }
    return v;
  }
  function ksDateToISO(k) {
    var m = String(k || '').match(/^(\d{1,2})\/(\d{1,2})$/);
    if (!m) return '';
    return new Date().getFullYear() + '-' + ksPad2(m[1]) + '-' + ksPad2(m[2]);
  }
  function ksDateSortKey(k) {
    var m = String(k || '').match(/^(\d{1,2})\/(\d{1,2})$/);
    return m ? (parseInt(m[1], 10) * 100 + parseInt(m[2], 10)) : 99999;
  }
  var KS_WD = ['일', '월', '화', '수', '목', '금', '토'];
  function ksDateLabel(k) {
    var s = String(k || '').trim();
    var m = s.match(/^(\d{1,2})\/(\d{1,2})$/);
    if (!m) return s || '—';
    var mm = parseInt(m[1], 10), dd = parseInt(m[2], 10);
    var d = new Date(new Date().getFullYear(), mm - 1, dd);
    return ksPad2(mm) + '/' + ksPad2(dd) + ' (' + T(KS_WD[d.getDay()] || '') + ')';
  }
  /* 품번(A013) — 대문자·영숫자만 */
  function ksNormNo(v) {
    return String(v || '').replace(/[^0-9A-Za-z_-]/g, '').slice(0, 12).toUpperCase();
  }
  function ksMoney(n) { return (Number(n) || 0).toLocaleString('en-US'); }
  /* 달력 아이콘 — 이모지(📅)는 기기마다 특정 날짜 그림으로 보여서 SVG로 그린다 */
  var KS_CAL_SM = '<svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><rect x="3" y="5" width="18" height="16" rx="3" /><path d="M8 3v4M16 3v4M3 10h18" /></svg>';
  var KS_CAL_SVG = '<svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><rect x="3" y="5" width="18" height="16" rx="3" /><path d="M8 3v4M16 3v4M3 10h18" /></svg>';

  var LS_KS = 'dkonly_ks_v1';
  var EXTRACT_SYS = '너는 당근마켓 상품글·판매완료 화면 캡처와 수거(바로구매) 정보 캡처에서 정보를 읽는 도우미다. 사진들에서 다음 5가지를 찾아 JSON으로만 답한다.\n' +
    '- no: 상품 품번. 상품글 본문·제목에 적힌 번호. 예: "A013"\n' +
    '- kdate: 출고(수거) 날짜. "MM/DD" 형식 예: "12/18" (예: "12월 18일 (금)" → "12/18")\n' +
    '- kno: 수거번호. 예: "당근 604D", "당근 144동"\n' +
    '- name: 상품명. 예: "하이드로젠 후드 패딩 L 베이지"\n' +
    '- price: 판매 금액 숫자만 (원). 예: 45000\n' +
    '사진에서 찾을 수 없는 값은 "" 또는 0으로 둔다. 지어내지 않는다.\n' +
    'JSON: {"no":"...","kdate":"...","kno":"...","name":"...","price":0}';
  var EXTRACT_ASK = '이 사진들에서 품번, 출고 날짜, 수거번호, 상품명, 판매 금액을 읽어서 JSON으로만 답해 줘.';

  var ks = {
    form: { open: true, photos: [], no: '', kdate: '', kno: '', name: '', price: '', ai: 'idle' },
    sub: 'list', dispatches: [], done: [], sales: ksDefaultSales(),
    loaded: false, synced: false, pushedAt: {}, dead: {}, seq: 0, pick: 0
  };
  function ksSave() {
    try {
      localStorage.setItem(LS_KS, JSON.stringify({
        form: ks.form, sub: ks.sub, dispatches: ks.dispatches, done: ks.done, sales: ks.sales, seq: ks.seq
      }));
    } catch (e) {}
  }
  function ksLoad() {
    try {
      var raw = JSON.parse(localStorage.getItem(LS_KS) || 'null');
      if (raw && typeof raw === 'object') {
        if (raw.form && typeof raw.form === 'object') ks.form = Object.assign(ks.form, raw.form);
        if (!Array.isArray(ks.form.photos)) ks.form.photos = [];
        if (raw.sub === 'done' || raw.sub === 'list') ks.sub = raw.sub;
        if (Array.isArray(raw.dispatches)) ks.dispatches = raw.dispatches;
        if (Array.isArray(raw.done)) ks.done = raw.done;
        if (raw.sales && typeof raw.sales === 'object') ks.sales = Object.assign(ksDefaultSales(), raw.sales);
        ks.seq = Number(raw.seq) || 0;
      }
    } catch (e) {}
    ks.loaded = true;
  }
  function ksTakeNo() {
    var best = Number(ks.seq) || 0;
    ks.dispatches.concat(ks.done).forEach(function (r) {
      var m = String(r.no || '').match(/^S(\d+)$/);
      if (m && parseInt(m[1], 10) > best) best = parseInt(m[1], 10);
    });
    ks.seq = best + 1;
    return 'S' + String(ks.seq).padStart(3, '0');
  }
  function ksNormName(s) { return String(s || '').toLowerCase().replace(/\s+/g, ''); }
  /* 2번(상품 다운) 상품과 잇기 — 품번이 같으면 먼저, 없으면 상품명으로 */
  function ksMatchShareId(name, no) {
    var hit = '';
    var n0 = ksNormNo(no);
    if (n0) share.items.forEach(function (x) { if (!hit && ksNormNo(x.no) === n0) hit = x.id; });
    if (hit) return hit;
    var q = ksNormName(name);
    if (!q) return '';
    share.items.forEach(function (x) { if (!hit && ksNormName(x.name) === q) hit = x.id; });
    if (!hit) {
      share.items.forEach(function (x) {
        if (hit) return;
        var n = ksNormName(x.name);
        if (n.length >= 4 && q.length >= 4 && (n.indexOf(q) >= 0 || q.indexOf(n) >= 0)) hit = x.id;
      });
    }
    return hit;
  }
  function ksItemNo(id) {
    var out = '';
    if (!id) return out;
    share.items.forEach(function (x) { if (x.id === id) out = ksNormNo(x.no); });
    return out;
  }

  /* ── Firestore (shops/dream-karrot-only) · 실시간 듣기 ── */
  function ksColRef(name) { return sync.fs.collection(sync.db, 'shops', SHOP, name); }
  function ksDocRef(name, id) { return sync.fs.doc(sync.db, 'shops', SHOP, name, id); }
  function ksSalesRef() { return sync.fs.doc(sync.db, 'shops', SHOP, 'sales', 'main'); }
  function ksStripDispatch(d) {
    return {
      no: d.no || '', src: d.src || '', name: d.name || '', price: Number(d.price) || 0,
      kno: d.kno || '', kdate: d.kdate || '', itemId: d.itemId || '', doneAt: Number(d.doneAt) || 0,
      createdAt: Number(d.createdAt) || 0, updatedAt: Number(d.updatedAt) || 0
    };
  }
  function ksPushDoc(col, rec) {
    if (sync.mode !== 'live' || !sync.fs) return Promise.resolve(false);
    try {
      return sync.fs.setDoc(ksDocRef(col, rec.id), ksStripDispatch(rec)).then(function () {
        rec._pending = false; ks.pushedAt[rec.id] = Date.now();
        return true;
      }, function () { return false; });
    } catch (e) { return Promise.resolve(false); }
  }
  function ksDeleteDoc(col, id) {
    if (sync.mode !== 'live' || !sync.fs) return;
    try { sync.fs.deleteDoc(ksDocRef(col, id)).catch(function () {}); } catch (e) {}
  }
  function ksPushSales() {
    if (sync.mode !== 'live' || !sync.fs) return;
    var s = ks.sales || ksDefaultSales();
    try {
      sync.fs.setDoc(ksSalesRef(), {
        month: s.month || ksYmNow(), monthTotal: Number(s.monthTotal) || 0,
        total: Number(s.total) || 0, count: Number(s.count) || 0, updatedAt: Number(s.updatedAt) || Date.now()
      }).then(function () { s._pending = false; }, function () {});
    } catch (e) {}
  }
  function ksSame(a, b) {
    try { return JSON.stringify(ksStripDispatch(a)) === JSON.stringify(ksStripDispatch(b)); } catch (e) { return false; }
  }
  function ksApply(col, qs) {
    var remote = {};
    qs.forEach(function (d) { var o = d.data() || {}; o.id = d.id; remote[d.id] = o; });
    var arr = ks[col] || [];
    var byId = {}; arr.forEach(function (r) { byId[r.id] = r; });
    var out = [], changed = false, now = Date.now();
    Object.keys(remote).forEach(function (id) {
      var dk = col + ':' + id;
      if (ks.dead[dk] && now - ks.dead[dk] < 30000) return;   /* 방금 이 폰에서 지운 문서 — 늦게 도착한 스냅샷 무시 */
      var rm = remote[id], lc = byId[id];
      if (lc && (lc._pending || (Number(lc.updatedAt) || 0) > (Number(rm.updatedAt) || 0))) { out.push(lc); return; }
      var rec = Object.assign({}, rm, { id: id }); delete rec._pending;
      if (lc && ksSame(lc, rec)) out.push(lc);
      else { out.push(rec); changed = true; }
    });
    arr.forEach(function (lc) {
      if (remote[lc.id]) return;
      if (lc._pending || (ks.pushedAt[lc.id] && now - ks.pushedAt[lc.id] < 20000)) { out.push(lc); return; }
      changed = true;
    });
    if (out.length !== arr.length) changed = true;
    if (changed) { ks[col] = out; ksSave(); if (state.tab === 'kship') renderKs(true); }
  }
  function ksListen() {
    if (ks.synced || !sync.fs || sync.mode !== 'live') return;
    ks.synced = true;
    if (!ks.loaded) ksLoad();
    ['dispatches', 'done'].forEach(function (col) {
      try { sync.fs.onSnapshot(ksColRef(col), function (qs) { ksApply(col, qs); }, function () {}); } catch (e) {}
    });
    try {
      sync.fs.onSnapshot(ksSalesRef(), function (snap) {
        if (!snap || !snap.exists || !snap.exists()) return;
        var rm = snap.data() || {};
        var lc = ks.sales || ksDefaultSales();
        if (lc._pending || (Number(lc.updatedAt) || 0) > (Number(rm.updatedAt) || 0)) return;
        var next = {
          month: rm.month || ksYmNow(), monthTotal: Number(rm.monthTotal) || 0,
          total: Number(rm.total) || 0, count: Number(rm.count) || 0, updatedAt: Number(rm.updatedAt) || 0
        };
        if (JSON.stringify(next) !== JSON.stringify({ month: lc.month, monthTotal: lc.monthTotal, total: lc.total, count: lc.count, updatedAt: lc.updatedAt })) {
          ks.sales = next; ksSave(); if (state.tab === 'kship') renderKs(true);
        }
      }, function () {});
    } catch (e) {}
    /* 연결 전에 이 폰에만 있던 기록 올리기 */
    ks.dispatches.forEach(function (r) { if (r._pending) ksPushDoc('dispatches', r); });
    ks.done.forEach(function (r) { if (r._pending) ksPushDoc('done', r); });
    if (ks.sales && ks.sales._pending) ksPushSales();
  }

  /* ── 화면 HTML ── */
  function ksAiInfo() {
    var ai = ks.form.ai || 'idle';
    if (ai === 'reading') return { b: T('🤖 AI가 사진 2장을 읽는 중…'), s: T('품번 · 출고 날짜 · 수거번호 · 상품명 · 금액'), warn: false };
    if (ai === 'done') return { b: T('🤖 AI가 사진 2장을 읽었어요'), s: T('품번 · 출고 날짜 · 수거번호 · 상품명 · 금액을 채웠어요'), warn: false };
    if (ai === 'partial') return { b: T('🤖 AI가 읽은 칸만 채웠어요'), s: T('빈칸은 직접 입력해 주세요'), warn: false };
    if (ai === 'fail') return { b: T('AI가 못 읽었어요'), s: T('직접 입력해 주세요'), warn: true };
    if (ai === 'nokey') return { b: T('직접 입력해 주세요'), s: T('사진은 지시서 카드에 붙어요'), warn: true };
    return { b: T('🤖 AI 자동 입력'), s: T('사진 2장을 올리면 5칸을 읽어요'), warn: false };
  }
  function ksSlotHTML(i, ic, lb) {
    var f = ks.form;
    var num = '<i class="n" aria-hidden="true">' + (i + 1) + '</i>';
    if (f.photos[i]) {
      return '<div class="dks-slot"><span class="ph"><img src="' + esc(f.photos[i]) + '" alt="" />' + num +
        '<button type="button" class="x" data-dks="rm" data-i="' + i + '" aria-label="' + esc(T('삭제')) + '">×</button></span>' +
        '<span class="lbl">' + esc(lb) + '</span></div>';
    }
    return '<button type="button" class="dks-slot empty" data-dks="pick" data-i="' + i + '" aria-label="' + esc(lb) + '">' +
      '<span class="ph"><span class="ico" aria-hidden="true">' + ic + '</span>' + num + '</span>' +
      '<span class="lbl">' + esc(lb) + '</span></button>';
  }
  function ksFormHTML() {
    var f = ks.form;
    if (!f.open) {
      return '<button type="button" class="dks-formbar" data-dks="toggle">' +
        '<b><span class="plus">＋</span>' + esc(T('판매완료 등록')) + '</b>' +
        '<small>' + esc(T('사진 2장 → 🤖 AI 5칸')) + '</small><i aria-hidden="true">›</i></button>';
    }
    var ai = ksAiInfo();
    return '<p class="dks-hintline">' + esc(T('사진 2장만 올리면')) + ' <b>' + esc(T('AI가 5칸을 채워요')) + '</b> · ' + esc(T('고칠 곳만 고치세요')) + '</p>' +
      '<section class="dks-photocard">' +
        '<div class="dks-photorow">' + ksSlotHTML(0, '🛍️', T('상품 사진')) + ksSlotHTML(1, '🚚', T('수거 정보')) + '</div>' +
        '<div class="dks-aifill' + (ai.warn ? ' warn' : '') + '"><span class="ic" aria-hidden="true">🤖</span>' +
          '<span class="tx"><b>' + esc(ai.b) + '</b><small>' + esc(ai.s) + '</small></span></div>' +
      '</section>' +
      '<section class="dks-editcard">' +
        '<div class="dks-ech"><h3>' + esc(T('고칠 곳만 고치세요')) + '</h3>' +
          '<span class="auto2">' + esc(T('🤖 자동으로 채움')) + '</span></div>' +
        '<div class="dks-row2">' +
          '<label class="dks-fld no"><span>' + esc(T('품번')) + ' <i class="ai">' + esc(T('AI')) + '</i></span>' +
            '<span class="inwrap"><input id="ksNo" type="text" autocomplete="off" autocapitalize="characters" maxlength="12" value="' + esc(f.no) + '" placeholder="A013" aria-label="' + esc(T('품번')) + '" /></span></label>' +
          '<span class="dks-fld date"><span>' + esc(T('출고 날짜')) + '</span>' +
            '<span class="dks-dtwrap"><span class="inwrap">' +
              '<input id="ksKdate" class="dti" type="text" inputmode="numeric" autocomplete="off" maxlength="8" value="' + esc(f.kdate) + '" placeholder="12/18" aria-label="' + esc(T('출고 날짜')) + '" /></span>' +
              /* 진짜 달력 칸(input type=date)을 달력 버튼 위에 투명하게 덮는다 — 탭하면 OS 기본 달력이 바로 열린다 */
              '<span class="dks-cal" data-dks="cal" role="button" aria-label="' + esc(T('달력에서 날짜 선택')) + '">' +
                '<span class="dks-cal-ic" aria-hidden="true">' + KS_CAL_SVG + '</span>' +
                '<input id="ksDatePick" class="dks-datein" type="date" value="' + esc(ksDateToISO(f.kdate)) + '" aria-label="' + esc(T('달력에서 날짜 선택')) + '" /></span></span></span>' +
        '</div>' +
        '<label class="dks-fld kno"><span>' + esc(T('수거번호')) + ' <i class="ai">' + esc(T('AI')) + '</i></span>' +
          '<span class="inwrap"><input id="ksKno" type="text" autocomplete="off" value="' + esc(f.kno) + '" placeholder="' + esc(T('당근 604D')) + '" aria-label="' + esc(T('수거번호')) + '" /></span></label>' +
        '<label class="dks-fld"><span>' + esc(T('상품명')) + ' <i class="ai">' + esc(T('AI')) + '</i></span>' +
          '<span class="inwrap"><input id="ksName" type="text" autocomplete="off" value="' + esc(f.name) + '" placeholder="' + esc(T('상품명')) + '" aria-label="' + esc(T('상품명')) + '" /></span></label>' +
        '<label class="dks-fld money"><span>' + esc(T('판매금액')) + ' <i class="ai">' + esc(T('AI')) + '</i></span>' +
          '<span class="inwrap"><input id="ksPrice" type="text" inputmode="numeric" autocomplete="off" value="' + esc(f.price ? ksMoney(String(f.price).replace(/[^\d]/g, '')) : '') + '" placeholder="45,000" aria-label="' + esc(T('판매금액')) + '" />' +
          '<i class="unit">' + esc(T('원')) + '</i></span></label>' +
      '</section>' +
      '<div class="dks-dock">' +
        '<p class="note">' + esc(T('사진은 1번(상품 사진)이 지시서에 들어가요')) + '</p>' +
        '<button type="button" class="dks-cta" id="ksSubmit" data-dks="submit">' + esc(T('📋 출고지시서 만들기')) + '</button>' +
      '</div>';
  }
  function ksSwitchHTML() {
    return '<div class="dks-switch" role="tablist">' +
      '<button type="button" role="tab" class="' + (ks.sub === 'list' ? 'on' : '') + '" data-dks="sub" data-v="list" aria-selected="' + (ks.sub === 'list') + '">' +
        esc(T('📋 출고지시서')) + ' <i>' + ks.dispatches.length + '</i></button>' +
      '<button type="button" role="tab" class="' + (ks.sub === 'done' ? 'on' : '') + '" data-dks="sub" data-v="done" aria-selected="' + (ks.sub === 'done') + '">' +
        esc(T('✅ 매출')) + ' <i>' + ks.done.length + '</i></button>' +
    '</div>';
  }
  function ksGroupByDate(list) {
    var keys = [], map = {};
    list.forEach(function (r) {
      var k = ksNormDate(r.kdate || '') || '—';
      if (!map[k]) { map[k] = []; keys.push(k); }
      map[k].push(r);
    });
    keys.sort(function (a, b) { return ksDateSortKey(a) - ksDateSortKey(b); });
    return keys.map(function (k) { return { key: k, list: map[k] }; });
  }
  function ksSumOf(list) { return list.reduce(function (a, b) { return a + (Number(b.price) || 0); }, 0); }
  function ksDocHTML(d) {
    var price = Number(d.price) || 0;
    var day = ksDateLabel(d.kdate);
    return '<article class="dks-doc" data-id="' + esc(d.id) + '">' +
      '<div class="dks-doch"><span class="dks-doctag">' + esc(T('출고지시서')) + '</span>' +
        '<span class="dks-docdt">' + esc(day) + '</span></div>' +
      '<div class="dks-docmain">' +
        '<div class="dks-docphoto">' + (d.src ? '<img src="' + esc(d.src) + '" alt="" />' : '<span class="noimg" aria-hidden="true">🥕</span>') + '</div>' +
        '<div class="dks-docinfo">' +
          '<div class="dks-docl1"><span class="dks-bno">' + esc(d.no || '—') + '</span></div>' +
          '<p class="dks-docnm">' + esc(d.name) + '</p>' +
          '<div class="dks-docprice"><span class="pl">' + esc(T('판매금액')) + '</span>' +
            '<b>' + esc(ksMoney(price)) + '<em>' + esc(T('원')) + '</em></b></div>' +
        '</div>' +
      '</div>' +
      '<div class="dks-dockno"><i>' + esc(T('수거번호')) + '</i><b>' + esc(d.kno) + '</b>' +
        '<span class="warn">' + esc(T('박스에 써주세요')) + '</span></div>' +
      '<div class="dks-docgrid"><div class="dks-cell"><i>' + esc(T('출고 날짜')) + '</i><b><em>' + esc(day) + '</em></b></div></div>' +
      '<div class="dks-docbtns">' +
        '<button type="button" class="dks-bdone" data-dks="done">' + esc(T('✅ 출고 완료')) + '</button>' +
        '<button type="button" class="dks-bkakao" data-dks="kakao">' + esc(T('📤 카톡으로 보내기')) + '</button>' +
      '</div>' +
      '<p class="dks-docfoot">' + esc(T('완료하면 오늘 매출 {p}원에 합산돼요', { p: ksMoney(price) })) + '</p>' +
      '<div class="dks-docmini">' +
        '<button type="button" data-dks="prev">' + esc(T('↩️ 전단계')) + '</button>' +
        '<button type="button" class="del" data-dks="del">' + esc(T('🗑 삭제')) + '</button>' +
      '</div>' +
    '</article>';
  }
  function ksDispatchHTML() {
    if (!ks.dispatches.length) {
      return '<div class="dks-emptybox"><span class="ico" aria-hidden="true">🥕</span>' +
        '<span class="tx"><b>' + esc(T('출고 대기 없음')) + '</b>' +
        '<small>' + esc(T('사진 2장 올리면 또 지시서가 만들어져요')) + '</small></span></div>';
    }
    var html = '<div class="dks-okstrip"><span class="ok" aria-hidden="true">✓</span>' +
      esc(T('사진 · 품번 · 수거번호 그대로 들어갔어요')) + '</div>';
    ksGroupByDate(ks.dispatches).forEach(function (g) {
      html += '<div class="dks-dayhead"><b><span class="dks-cal-ic" aria-hidden="true">' + KS_CAL_SM + '</span>' + esc(T('수거일별')) + '</b>' +
        '<span>' + esc(T('{d} · {n}건 · {total}원', { d: ksDateLabel(g.key), n: g.list.length, total: ksMoney(ksSumOf(g.list)) })) + '</span></div>';
      html += g.list.map(ksDocHTML).join('');
    });
    return html;
  }
  function ksDoneHTML() {
    var done = ks.done;
    var doneSum = ksSumOf(done);
    var sales = ks.sales || ksDefaultSales();
    var monthNum = Number(String(sales.month || ksYmNow()).split('-')[1]) || (new Date().getMonth() + 1);
    var html = '<article class="dks-sumcard">' +
      '<div class="dks-sumh"><span class="dks-ttl">' + esc(T('완료 매출')) + '</span>' +
        '<span class="dks-cnt">' + esc(T('{n}건', { n: done.length })) + '</span>' +
        '<button type="button" class="dks-reset" data-dks="reset">' + esc(T('🗑️ 매출 초기화')) + '</button></div>' +
      '<div class="dks-sumnum">' + esc(ksMoney(doneSum)) + '<em>' + esc(T('원')) + '</em></div>' +
      '<div class="dks-sumtotal"><span>' + esc(T('총 판매 금액')) + '</span>' +
        '<b>' + esc(ksMoney(sales.monthTotal)) + esc(T('원')) + '</b>' +
        '<small>' + esc(T('{m}월 누적', { m: monthNum })) + '</small></div>' +
    '</article>';
    html += '<div class="dks-donehead"><b>' + esc(T('✅ 완료 내역')) + '</b>' +
      '<span class="dks-cnt2">' + esc(T('{n}건', { n: done.length })) + '</span>' +
      '<button type="button" class="dks-clear" data-dks="clear">' + esc(T('🧹 완료 내역 비우기')) + '</button></div>';
    if (!done.length) {
      html += '<div class="dks-emptynote">' + esc(T('완료 내역이 없어요')) + '</div>';
    } else {
      ksGroupByDate(done).forEach(function (g) {
        html += '<div class="dks-dayhead"><b><span class="dks-cal-ic" aria-hidden="true">' + KS_CAL_SM + '</span>' + esc(T('수거일별')) + '</b>' +
          '<span>' + esc(T('{d} · {n}건 · {total}원', { d: ksDateLabel(g.key), n: g.list.length, total: ksMoney(ksSumOf(g.list)) })) + '</span></div>';
        html += g.list.map(function (d) {
          return '<article class="dks-drow" data-id="' + esc(d.id) + '">' +
            '<div class="dks-thumb">' + (d.src ? '<img src="' + esc(d.src) + '" alt="" />' : '') + '</div>' +
            '<div class="dks-dmain"><b>' + esc(d.name) + '</b>' +
              '<span>' + esc((d.no ? d.no + ' · ' : '') + (d.kno || '') + ' · ' + ksDateLabel(d.kdate)) + '</span></div>' +
            '<span class="dks-amt">+' + esc(ksMoney(d.price)) + '<small>' + esc(T('원')) + '</small></span>' +
          '</article>';
        }).join('');
      });
    }
    if (done.length > 0 && ks.dispatches.length === 0) {
      html += '<div class="dks-empty"><span class="ico" aria-hidden="true">🎉</span>' +
        '<b>' + esc(T('출고 완료!')) + '</b><span class="sub">' + esc(T('지시서 · 대기 · 상품 다운 목록이 모두 비워졌어요\n여기엔 오늘 매출만 남습니다')) + '</span></div>';
    }
    return html;
  }
  function renderKs(force) {
    if (!ks.loaded) ksLoad();
    var el = $('viewKship');
    if (!el) return;
    var n = ks.dispatches.length, dn = ks.done.length;
    var title, right = '';
    if (ks.sub === 'done') {
      title = T('✅ 완료 매출');
      right = dn ? T('{n}건 · {total}원', { n: dn, total: ksMoney(ksSumOf(ks.done)) }) : '';
    } else if (ks.form.open) {
      title = T('🚚 당근 출고');
      right = T('사진 2장 → 지시서');
    } else {
      title = T('📋 출고지시서');
      right = n ? T('{n}건 · {total}원', { n: n, total: ksMoney(ksSumOf(ks.dispatches)) }) : '';
    }
    /* ✅ 매출 화면은 전환 칩이 머리 역할을 한다 (제목·금액이 카드와 겹치지 않게) */
    if (ks.sub === 'done') {
      el.innerHTML = ksSwitchHTML() + ksDoneHTML();
      return;
    }
    el.innerHTML = '<div class="dks-sechead"><h2>' + esc(title) + '</h2>' +
        (right ? '<span class="right">' + esc(right) + '</span>' : '') + '</div>' +
      ksFormHTML() + ksSwitchHTML() + ksDispatchHTML();
  }

  /* ── 사진 2장(① 상품 사진 · ② 수거 정보) → AI 5칸 추출 ── */
  async function ksAddPhotos(fileList, startAt) {
    var files = Array.prototype.slice.call(fileList || []).filter(function (f) {
      return f && (/^image\//.test(f.type || '') || /\.(jpe?g|png|webp)$/i.test(f.name || ''));
    });
    if (!files.length) return;
    var f = ks.form;
    var empties = [0, 1].filter(function (i) { return !f.photos[i]; });
    if (!empties.length) { toast('사진은 2장까지예요'); return; }
    var want = Math.max(0, Math.min(1, Number(startAt) || 0));
    if (!f.photos[want]) empties = [want].concat(empties.filter(function (i) { return i !== want; }));
    var take = files.slice(0, empties.length);
    for (var k = 0; k < take.length; k++) {
      try { f.photos[empties[k]] = await fileToDataURL(take[k], 1024); } catch (e) {}
    }
    f.open = true;
    ksSave();
    if (state.tab === 'kship') renderKs(true);
    if (f.photos.filter(Boolean).length) ksExtract();
  }
  function ksAiExtract(imgs) {
    var key = readAIKey();
    if (!key) return Promise.reject(new Error('nokey'));
    var content = [{ type: 'text', text: EXTRACT_ASK }];
    imgs.forEach(function (u) { content.push({ type: 'image_url', image_url: { url: u, detail: 'high' } }); });
    var ctl = window.AbortController ? new AbortController() : null;
    var timer = ctl ? setTimeout(function () { try { ctl.abort(); } catch (e) {} }, 60000) : null;
    return fetch(AI_URL, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + key },
      body: JSON.stringify({
        model: AI_MODEL, response_format: { type: 'json_object' }, temperature: 0, max_tokens: 400,
        messages: [{ role: 'system', content: EXTRACT_SYS }, { role: 'user', content: content }]
      }),
      signal: ctl ? ctl.signal : undefined
    }).then(function (res) {
      if (timer) clearTimeout(timer);
      if (!res.ok) throw new Error('http-' + res.status);
      return res.json();
    }).then(function (data) {
      var raw = data && data.choices && data.choices[0] && data.choices[0].message && data.choices[0].message.content;
      var out = null;
      try { out = raw ? JSON.parse(raw) : null; } catch (e) { out = null; }
      if (!out) throw new Error('empty');
      return out;
    }).catch(function (err) { if (timer) clearTimeout(timer); throw err; });
  }
  async function ksExtract() {
    var photosNow = ks.form.photos.filter(Boolean).slice(0, 2);
    if (!photosNow.length) return;
    if (!readAIKey()) { ks.form.ai = 'nokey'; ksSave(); if (state.tab === 'kship') renderKs(true); return; }
    ks.form.ai = 'reading'; ksSave();
    if (state.tab === 'kship') renderKs(true);
    try {
      var out = await ksAiExtract(photosNow);
      var got = 0;
      var no = ksNormNo((out && out.no) || '');
      if (no) { ks.form.no = no; got++; }
      var kd = ksNormDate((out && out.kdate) || '');
      if (kd) { ks.form.kdate = kd; got++; }
      var kno = String((out && out.kno) || '').trim();
      if (kno) { ks.form.kno = kno; got++; }
      var nm = String((out && out.name) || '').trim();
      if (nm) { ks.form.name = nm; got++; }
      var pv = out && out.price;
      var pn = (typeof pv === 'number') ? Math.round(pv) : Number(String(pv || '').replace(/[^\d]/g, ''));
      if (pn > 0) { ks.form.price = String(pn); got++; }
      ks.form.ai = got === 5 ? 'done' : (got > 0 ? 'partial' : 'fail');
    } catch (e) {
      ks.form.ai = 'fail';
    }
    ksSave();
    if (state.tab === 'kship') renderKs(true);
  }
  function ksFocus(id) { try { var e = $(id); if (e) e.focus(); } catch (e) {} }
  function ksShrink(src, maxSide, q) {
    return loadImage(src).then(function (img) { return shrinkToBlob(img, maxSide, q); })
      .then(function (b) { return b ? blobToDataURL(b) : ''; }).catch(function () { return ''; });
  }

  /* ── 📤 카톡으로 보내기 (지시서 글 + 1번 상품 사진) ── */
  function ksSheetText(d) {
    var lines = [];
    lines.push('[' + T('출고지시서') + '] ' + ksDateLabel(d.kdate));
    if (d.no) lines.push(T('품번') + ': ' + d.no);
    if (d.name) lines.push(d.name);
    if (Number(d.price)) lines.push(T('판매금액') + ': ' + ksMoney(d.price) + T('원'));
    if (d.kno) lines.push(T('수거번호') + ': ' + d.kno);
    return lines.join('\n');
  }
  function ksKakao(id) {
    var d = null;
    ks.dispatches.forEach(function (r) { if (r.id === id) d = r; });
    if (!d) return;
    var txt = ksSheetText(d);
    var files = [];
    try {
      if (d.src && typeof dataUrlToBlob === 'function' && window.File) {
        var blob = dataUrlToBlob(d.src);
        if (blob) files = [new File([blob], String(d.no || 'sheet').replace(/[^\w-]/g, '') + '_' + String(d.kdate || '').replace('/', '') + '.jpg', { type: 'image/jpeg' })];
      }
    } catch (e) { files = []; }
    if (navigator.share) {
      var can = true;
      if (files.length && navigator.canShare) { try { can = navigator.canShare({ files: files }); } catch (e) { can = false; } }
      if (can) {
        try {
          navigator.share(files.length ? { files: files, text: txt } : { text: txt }).then(function () {}, function () {
            copyText(txt, '지시서 글을 복사했어요 · 카톡에 붙여넣기');
          });
          return;
        } catch (e) {}
      }
    }
    copyText(txt, '지시서 글을 복사했어요 · 카톡에 붙여넣기');
  }

  /* ── 📋 출고지시서 만들기 · 전단계 · 출고 완료 · 삭제 · 비우기 · 매출 초기화 ── */
  async function ksCreateDispatch() {
    var f = ks.form;
    var kno = String(f.kno || '').trim();
    var kdate = ksNormDate(f.kdate);
    var name = String(f.name || '').trim();
    var priceStr = String(f.price || '').replace(/[^\d]/g, '');
    var price = Number(priceStr) || 0;
    var no = ksNormNo(f.no);
    if (!kno) { toast('수거번호를 적어 주세요'); ksFocus('ksKno'); return; }
    if (!kdate) { toast('출고 날짜를 적어 주세요 (예: 12/18)'); ksFocus('ksKdate'); return; }
    if (!name) { toast('상품명을 적어 주세요'); ksFocus('ksName'); return; }
    if (!price) { toast('판매 금액을 적어 주세요'); ksFocus('ksPrice'); return; }
    var itemId = ksMatchShareId(name, no);
    if (!no) no = ksItemNo(itemId) || ksTakeNo();
    var src = '';
    if (f.photos[0]) src = await ksShrink(f.photos[0], 480, 0.72);
    var now = Date.now();
    var rec = {
      id: 'd' + now.toString(36) + Math.random().toString(36).slice(2, 6),
      no: no, src: src, name: name, price: price, kno: kno, kdate: kdate,
      itemId: itemId, createdAt: now, updatedAt: now, _pending: true
    };
    ks.dispatches.push(rec);
    ks.form = { open: false, photos: [], no: '', kdate: '', kno: '', name: '', price: '', ai: 'idle' };
    ks.sub = 'list';
    ksSave();
    ksPushDoc('dispatches', rec);
    renderKs(true);
    toast('📋 출고지시서에 넣었어요');
  }
  function ksPrev(id) {
    var idx = -1;
    for (var i = 0; i < ks.dispatches.length; i++) if (ks.dispatches[i].id === id) { idx = i; break; }
    if (idx < 0) return;
    var d = ks.dispatches[idx];
    ks.dispatches.splice(idx, 1);
    ks.dead['dispatches:' + id] = Date.now();
    ksDeleteDoc('dispatches', id);
    ks.form = {
      open: true, photos: d.src ? [d.src] : [], name: d.name || '', price: String(d.price || ''),
      kno: d.kno || '', kdate: d.kdate || '', no: d.no || '', ai: 'idle'
    };
    ksSave();
    renderKs(true);
    toast('등록 화면으로 되돌렸어요');
  }
  function ksDeleteRow(id) {
    var idx = -1;
    for (var i = 0; i < ks.dispatches.length; i++) if (ks.dispatches[i].id === id) { idx = i; break; }
    if (idx < 0) return;
    ks.dispatches.splice(idx, 1);
    ks.dead['dispatches:' + id] = Date.now();
    ksDeleteDoc('dispatches', id);
    ksSave();
    renderKs(true);
    toast('삭제했어요');
  }
  function ksDropShare(id) {
    if (!id || share.mode !== 'live' || !sync.fs) return;
    try {
      sync.fs.getDocs(sharePhotoColRef(id)).then(function (qs) {
        var ops = []; qs.forEach(function (doc) { ops.push(sync.fs.deleteDoc(doc.ref)); });
        return Promise.all(ops);
      }).then(function () { return sync.fs.deleteDoc(shareDocRef(id)); }).then(function () {
        delete share.photos[id]; delete share.rows[id]; delete sharePick[id]; share.sig = '';
        if (state.tab === 'share') renderShare(true);
      }, function () {});
    } catch (e) {}
  }
  function ksComplete(id) {
    var idx = -1;
    for (var i = 0; i < ks.dispatches.length; i++) if (ks.dispatches[i].id === id) { idx = i; break; }
    if (idx < 0) return;
    var d = ks.dispatches[idx];
    ks.dispatches.splice(idx, 1);
    ks.dead['dispatches:' + id] = Date.now();
    ksDeleteDoc('dispatches', id);
    var now = Date.now();
    var rec = {
      id: d.id, no: d.no, src: d.src, name: d.name, price: Number(d.price) || 0, kno: d.kno, kdate: d.kdate,
      itemId: d.itemId || '', doneAt: now, updatedAt: now, _pending: true
    };
    ks.done.push(rec);
    ksPushDoc('done', rec);
    var s = ks.sales || ksDefaultSales();
    var ym = ksYmNow();
    if (s.month !== ym) { s.month = ym; s.monthTotal = 0; }
    s.monthTotal = (Number(s.monthTotal) || 0) + (Number(d.price) || 0);
    s.total = (Number(s.total) || 0) + (Number(d.price) || 0);
    s.count = (Number(s.count) || 0) + 1;
    s.updatedAt = now; s._pending = true;
    ks.sales = s;
    ksPushSales();
    /* 연결된 2번(상품 다운) 상품이 있으면 함께 비운다 */
    ksDropShare(d.itemId || ksMatchShareId(d.name, d.no));
    if (!ks.dispatches.length) ks.sub = 'done';
    ksSave();
    renderKs(true);
    toast('✅ 출고 완료! 매출에 더했어요');
  }
  function ksClearDone() {
    var list = ks.done.slice();
    var now = Date.now();
    list.forEach(function (d) { ks.dead['done:' + d.id] = now; ksDeleteDoc('done', d.id); });
    ks.done = [];
    ksSave();
    renderKs(true);
    toast('완료 내역을 비웠어요');
  }
  function ksResetSales() {
    var s = ksDefaultSales();
    s.updatedAt = Date.now(); s._pending = true;
    ks.sales = s;
    ksPushSales();
    ksSave();
    renderKs(true);
    toast('매출을 초기화했어요');
  }

  /* ── 3번 탭 이벤트 (위임 — viewKship 안이 다시 그려져도 살아 있다) ── */
  function ksBind() {
    var root = $('viewKship');
    if (!root) return;
    root.addEventListener('click', function (e) {
      var el = e.target.closest ? e.target.closest('[data-dks]') : null;
      if (!el) return;
      var act = el.getAttribute('data-dks');
      var card = el.closest('[data-id]');
      var id = card ? card.getAttribute('data-id') : '';
      if (act === 'toggle') { ks.form.open = true; ksSave(); renderKs(true); return; }
      if (act === 'pick') {
        ks.pick = Number(el.getAttribute('data-i')) || 0;
        var kf = $('ksFile'); if (kf) { kf.value = ''; kf.click(); }
        return;
      }
      if (act === 'rm') { var pi = Number(el.getAttribute('data-i')); ks.form.photos[pi] = ''; ksSave(); renderKs(true); return; }
      if (act === 'cal') {
        var dp = $('ksDatePick'); if (!dp) return;
        if (e.target === dp) return;         /* 투명 달력 칸이 직접 탭을 받았다 — 브라우저가 연다 */
        if (ks.form.kdate) dp.value = ksDateToISO(ks.form.kdate) || dp.value;
        try { if (dp.showPicker) dp.showPicker(); else dp.click(); } catch (err) { try { dp.focus(); dp.click(); } catch (e2) {} }
        return;
      }
      if (act === 'sub') { ks.sub = el.getAttribute('data-v') || 'list'; ksSave(); renderKs(true); return; }
      if (act === 'submit') { ksCreateDispatch(); return; }
      if (act === 'kakao') { ksKakao(id); return; }
      if (act === 'prev') { ksPrev(id); return; }
      if (act === 'done') { ksComplete(id); return; }
      if (act === 'del') { ksDeleteRow(id); return; }
      if (act === 'clear') { ksClearDone(); return; }
      if (act === 'reset') { ksResetSales(); return; }
    });
    root.addEventListener('input', function (e) {
      var inp = e.target;
      if (!inp || inp.tagName !== 'INPUT') return;
      if (inp.id === 'ksNo') {
        var v = ksNormNo(inp.value);
        if (v !== inp.value) inp.value = v;
        ks.form.no = v; ksSave(); return;
      }
      if (inp.id === 'ksKdate') { ks.form.kdate = inp.value; ksSave(); return; }
      if (inp.id === 'ksKno') { ks.form.kno = inp.value; ksSave(); return; }
      if (inp.id === 'ksName') { ks.form.name = inp.value; ksSave(); return; }
      if (inp.id === 'ksPrice') {
        var digits = inp.value.replace(/[^\d]/g, '');
        ks.form.price = digits;
        inp.value = digits ? ksMoney(digits) : '';
        ksSave(); return;
      }
    });
    root.addEventListener('focusout', function (e) {
      var inp = e.target;
      if (inp && inp.id === 'ksKdate') {
        var nd = ksNormDate(inp.value);
        ks.form.kdate = nd;
        if (inp.value !== nd) inp.value = nd;
        ksSave();
      }
    });
    var kf = $('ksFile');
    if (kf) kf.addEventListener('change', function () { var f = kf.files; ksAddPhotos(f, ks.pick); kf.value = ''; });
    /* 달력 칸(input type=date)은 화면을 다시 그릴 때마다 새로 생기므로 위임으로 받는다 */
    root.addEventListener('change', function (e) {
      var inp = e.target;
      if (!inp || inp.id !== 'ksDatePick') return;
      var m = String(inp.value || '').match(/^(\d{4})-(\d{2})-(\d{2})$/);
      if (!m) return;
      ks.form.kdate = m[2] + '/' + m[3];
      ksSave();
      if (state.tab === 'kship') renderKs(true);
    });
    /* 달력에서 고른 직후(같은 값 재선택·취소)에도 값이 비지 않게 */
    root.addEventListener('input', function (e) {
      var inp = e.target;
      if (!inp || inp.id !== 'ksDatePick') return;
      var m = String(inp.value || '').match(/^(\d{4})-(\d{2})-(\d{2})$/);
      if (!m) return;
      ks.form.kdate = m[2] + '/' + m[3];
      ksSave();
    });
  }
