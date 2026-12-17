  /* ══════════════════ 🚚 당근 출고 — 판매 캡처 → 📋 출고지시서 → ✅ 출고 완료·매출 ══════════════════
     · 판매 캡처 1~2장 → AI가 수거번호(kno) · 수거 날짜(MM/DD) · 품명(name) · 판매 금액(price) 추출
     · 수거 날짜별 📋 출고지시서 → ✅ 출고 완료 → 매출 합산 + 완료된 지시서/연결 상품 비움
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

  var LS_KS = 'dkonly_ks_v1';
  var EXTRACT_SYS = '너는 당근마켓 판매완료 화면 캡처와 수거 정보 캡처에서 정보를 읽는 도우미다. 사진들에서 다음 4가지를 찾아 JSON으로만 답한다.\n' +
    '- kno: 수거번호. 예: "당근 144동", "당근 152동"\n' +
    '- kdate: 수거 날짜. "MM/DD" 형식 예: "12/17" (예: "12월 17일", "12/17 (목)" → "12/17")\n' +
    '- name: 상품 품명. 예: "K2 퍼 후드 패딩 베이지 95"\n' +
    '- price: 판매 금액 숫자만 (원). 예: 40000\n' +
    '사진에서 찾을 수 없는 값은 "" 또는 0으로 둔다. 지어내지 않는다.\n' +
    'JSON: {"kno":"...","kdate":"...","name":"...","price":0}';
  var EXTRACT_ASK = '이 캡처 사진들에서 수거번호, 수거 날짜, 상품 품명, 판매 금액을 읽어서 JSON으로만 답해 줘.';

  var ks = {
    form: { open: true, photos: [], kno: '', kdate: '', name: '', price: '', no: '', ai: 'idle' },
    sub: 'list', dispatches: [], done: [], sales: ksDefaultSales(),
    loaded: false, synced: false, pushedAt: {}, dead: {}, seq: 0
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
  function ksMatchShareId(name) {
    var q = ksNormName(name);
    if (!q) return '';
    var hit = '';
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
    if (ai === 'reading') return { b: T('🤖 AI가 4칸을 읽는 중…'), s: T('잠시만요'), warn: false };
    if (ai === 'done') return { b: T('🤖 AI가 4칸을 채웠어요'), s: T('번호·날짜는 눌러서 수정 · 📅 달력'), warn: false };
    if (ai === 'partial') return { b: T('🤖 AI가 읽은 칸만 채웠어요'), s: T('빈칸은 직접 입력해 주세요'), warn: false };
    if (ai === 'fail') return { b: T('AI가 못 읽었어요'), s: T('직접 입력해 주세요'), warn: true };
    if (ai === 'nokey') return { b: T('직접 입력해 주세요'), s: T('사진은 지시서 카드에 붙어요'), warn: true };
    return { b: T('🤖 AI 자동 입력'), s: T('사진을 올리면 4칸을 읽어요'), warn: false };
  }
  function ksSubmitLabel() {
    var d = ksNormDate(ks.form.kdate);
    return d ? T('📋 출고지시서 만들기 · {d}', { d: d }) : T('📋 출고지시서 만들기');
  }
  function ksFormHTML() {
    var f = ks.form;
    if (!f.open) {
      return '<button type="button" class="dks-formbar" data-dks="toggle">' +
        '<b><span class="plus">＋</span>' + esc(T('판매완료 등록')) + '</b>' +
        '<small>' + esc(T('사진 2장 → 🤖 AI 자동')) + '</small><i aria-hidden="true">›</i></button>';
    }
    function slot(i, ic, lb) {
      if (f.photos[i]) {
        return '<span class="dks-shotpic"><img src="' + esc(f.photos[i]) + '" alt="" />' +
          '<button type="button" class="x" data-dks="rm" data-i="' + i + '" aria-label="' + esc(T('삭제')) + '">×</button></span>';
      }
      return '<button type="button" class="dks-shot" data-dks="pick" data-i="' + i + '" aria-label="' + esc(lb) + '">' +
        '<span class="ico" aria-hidden="true">' + ic + '</span><em>' + esc(lb) + '</em></button>';
    }
    var ai = ksAiInfo();
    return '<section class="dks-formcard">' +
      '<div class="dks-fch"><h2><span class="plus">＋</span>' + esc(T('판매완료 등록')) + '</h2>' +
        '<span class="sub">' + esc(T('사진만 올리면 끝')) + '</span></div>' +
      '<div class="dks-shotrow">' + slot(0, '🛍️', T('상품글')) + slot(1, '🚚', T('수거정보')) +
        (f.photos.length < 2 ? '<button type="button" class="dks-addshot" data-dks="pick" data-i="' + f.photos.length + '" aria-label="' + esc(T('추가')) + '"><span aria-hidden="true">＋</span><small>' + esc(T('추가')) + '</small></button>' : '') +
      '</div>' +
      '<div class="dks-ai' + (ai.warn ? ' warn' : '') + '"><b>' + esc(ai.b) + '</b><small>' + esc(ai.s) + '</small></div>' +
      '<div class="dks-formrow">' +
        '<div class="dks-mini"><span class="dks-lb">' + esc(T('수거번호')) + ' <i class="dks-auto">' + esc(T('AI')) + '</i></span>' +
          '<input id="ksKno" type="text" autocomplete="off" value="' + esc(f.kno) + '" placeholder="' + esc(T('당근 144동')) + '" aria-label="' + esc(T('수거번호')) + '" /></div>' +
        '<div class="dks-mini dt"><span class="dks-lb">' + esc(T('수거 날짜')) + '</span>' +
          '<span class="dks-dtwrap"><input id="ksKdate" class="dti" type="text" inputmode="numeric" autocomplete="off" maxlength="8" value="' + esc(f.kdate) + '" placeholder="' + esc(T('12/17')) + '" aria-label="' + esc(T('수거 날짜')) + '" />' +
          /* 📅 버튼 위에 진짜 달력 칸(input type=date)을 투명하게 덮어 — 탭하면 브라우저 기본 달력이 바로 열린다 */
          '<span class="dks-cal" data-dks="cal" role="button" aria-label="' + esc(T('달력에서 날짜 선택')) + '">' +
            '<span class="dks-cal-ic" aria-hidden="true">📅</span>' +
            '<input id="ksDatePick" class="dks-datein" type="date" value="' + esc(ksDateToISO(f.kdate)) + '" aria-label="' + esc(T('달력에서 날짜 선택')) + '" />' +
          '</span></span></div>' +
      '</div>' +
      '<div class="dks-formrow">' +
        '<div class="dks-mini"><span class="dks-lb">' + esc(T('상품 품명')) + ' <i class="dks-auto">' + esc(T('AI')) + '</i></span>' +
          '<input id="ksName" type="text" autocomplete="off" value="' + esc(f.name) + '" placeholder="' + esc(T('상품 품명')) + '" aria-label="' + esc(T('상품 품명')) + '" /></div>' +
        '<div class="dks-mini money"><span class="dks-lb">' + esc(T('판매 금액')) + ' <i class="dks-auto">' + esc(T('AI')) + '</i></span>' +
          '<span class="dks-inwrap"><input id="ksPrice" type="text" inputmode="numeric" autocomplete="off" value="' + esc(f.price ? Number(String(f.price).replace(/[^\d]/g, '')).toLocaleString('en-US') : '') + '" placeholder="' + esc(T('40,000')) + '" aria-label="' + esc(T('판매 금액')) + '" />' +
          '<i class="unit">' + esc(T('원')) + '</i></span></div>' +
      '</div>' +
      '<button type="button" class="dks-submit" id="ksSubmit" data-dks="submit">' + esc(ksSubmitLabel()) + '</button>' +
    '</section>';
  }
  function ksStepsHTML() {
    return '<div class="dks-steps" role="tablist">' +
      '<button type="button" role="tab" class="dks-step' + (ks.sub === 'list' ? ' on' : '') + '" data-dks="sub" data-v="list" aria-selected="' + (ks.sub === 'list') + '">' +
        '<span class="sl">' + esc(T('📋 출고지시서')) + ' <i>' + ks.dispatches.length + '</i></span><span class="dks-sth">' + esc(T('지시서')) + '</span></button>' +
      '<button type="button" role="tab" class="dks-step' + (ks.sub === 'done' ? ' on' : '') + '" data-dks="sub" data-v="done" aria-selected="' + (ks.sub === 'done') + '">' +
        '<span class="sl">' + esc(T('✅ 출고 완료')) + ' <i>' + ks.done.length + '</i></span><span class="dks-sth">' + esc(T('매출 정산')) + '</span></button>' +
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
  function ksDispatchHTML() {
    if (!ks.dispatches.length) {
      return '<div class="dks-empty"><span class="ico" aria-hidden="true">📋</span>' +
        '<b>' + esc(T('출고지시서가 비어 있어요')) + '</b><span class="sub">' + esc(T('위에서 판매완료를 등록하고 출고지시서를 만들어 보세요')) + '</span></div>';
    }
    var html = '';
    ksGroupByDate(ks.dispatches).forEach(function (g) {
      var sum = g.list.reduce(function (a, b) { return a + (Number(b.price) || 0); }, 0);
      html += '<div class="dks-dayhead"><b>' + esc(T('📅 수거일 {d}', { d: ksDateLabel(g.key) })) + '</b>' +
        '<span>' + esc(T('{n}건 · {total}원', { n: g.list.length, total: sum.toLocaleString('en-US') })) + '</span></div>';
      html += g.list.map(function (d) {
        return '<article class="dks-card" data-id="' + esc(d.id) + '">' +
          '<div class="dks-top">' +
            '<div class="dks-thumb">' + (d.src ? '<img src="' + esc(d.src) + '" alt="" />' : '') + '</div>' +
            '<div class="dks-info">' +
              '<div class="dks-l1"><span class="dks-no">' + esc(d.no) + '</span><span class="dks-dt">📅 ' + esc(ksDateLabel(d.kdate)) + '</span></div>' +
              '<h3 class="dks-nm">' + esc(d.name) + '</h3>' +
              '<div class="dks-kno"><i>' + esc(T('수거번호')) + '</i><b>' + esc(d.kno) + '</b></div>' +
            '</div>' +
          '</div>' +
          '<div class="dks-price"><span class="dks-plab">' + esc(T('판매 금액')) + '</span>' +
            '<b>' + esc(Number(d.price || 0).toLocaleString('en-US')) + '<em>' + esc(T('원')) + '</em></b></div>' +
          '<div class="dks-acts">' +
            '<button type="button" class="dks-kb prev" data-dks="prev">' + esc(T('↩️ 전단계')) + '</button>' +
            '<button type="button" class="dks-kb done" data-dks="done">' + esc(T('✅ 출고 완료')) + '</button>' +
            '<button type="button" class="dks-kb del" data-dks="del" aria-label="' + esc(T('삭제')) + '">🗑</button>' +
          '</div>' +
        '</article>';
      }).join('');
    });
    return html;
  }
  function ksDoneHTML() {
    var done = ks.done;
    var doneSum = done.reduce(function (a, b) { return a + (Number(b.price) || 0); }, 0);
    var sales = ks.sales || ksDefaultSales();
    var monthNum = Number(String(sales.month || ksYmNow()).split('-')[1]) || (new Date().getMonth() + 1);
    var html = '<article class="dks-sumcard">' +
      '<div class="dks-sumh"><span class="dks-ttl">' + esc(T('✅ 완료 매출')) + '</span>' +
        '<span class="dks-cnt">' + esc(T('{n}건', { n: done.length })) + '</span>' +
        '<button type="button" class="dks-reset" data-dks="reset">' + esc(T('🗑️ 매출 초기화')) + '</button></div>' +
      '<div class="dks-sumnum">' + esc(doneSum.toLocaleString('en-US')) + '<em>' + esc(T('원')) + '</em></div>' +
      '<div class="dks-sumtotal"><span>' + esc(T('총 판매 금액')) + '</span>' +
        '<b>' + esc(Number(sales.monthTotal || 0).toLocaleString('en-US')) + esc(T('원')) + '</b>' +
        '<small>' + esc(T('{m}월 누적', { m: monthNum })) + '</small></div>' +
    '</article>';
    html += '<div class="dks-donehead"><b>' + esc(T('✅ 완료 내역')) + '</b>' +
      '<span class="dks-cnt2">' + esc(T('{n}건', { n: done.length })) + '</span>' +
      '<button type="button" class="dks-clear" data-dks="clear">' + esc(T('🧹 완료 내역 비우기')) + '</button></div>';
    if (!done.length) {
      html += '<div class="dks-emptynote">' + esc(T('완료 내역이 없어요')) + '</div>';
    } else {
      ksGroupByDate(done).forEach(function (g) {
        var sum = g.list.reduce(function (a, b) { return a + (Number(b.price) || 0); }, 0);
        html += '<div class="dks-dayhead"><b>' + esc(T('📅 수거일 {d}', { d: ksDateLabel(g.key) })) + '</b>' +
          '<span>' + esc(T('{n}건 · {total}원', { n: g.list.length, total: sum.toLocaleString('en-US') })) + '</span></div>';
        html += g.list.map(function (d) {
          return '<article class="dks-drow" data-id="' + esc(d.id) + '">' +
            '<div class="dks-thumb">' + (d.src ? '<img src="' + esc(d.src) + '" alt="" />' : '') + '</div>' +
            '<div class="dks-dmain"><b>' + esc(d.name) + '</b>' +
              '<span>' + esc(d.kno || '') + ' · 📅 ' + esc(ksDateLabel(d.kdate)) + '</span></div>' +
            '<span class="dks-amt">+' + esc(Number(d.price || 0).toLocaleString('en-US')) + '<small>' + esc(T('원')) + '</small></span>' +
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
    el.innerHTML = ksFormHTML() + ksStepsHTML() + (ks.sub === 'done' ? ksDoneHTML() : ksDispatchHTML());
  }

  /* ── 판매 캡처 사진 1~2장 → AI 4칸 추출 ── */
  async function ksAddPhotos(fileList) {
    var files = Array.prototype.slice.call(fileList || []).filter(function (f) {
      return f && (/^image\//.test(f.type || '') || /\.(jpe?g|png|webp)$/i.test(f.name || ''));
    });
    if (!files.length) return;
    var room = 2 - ks.form.photos.length;
    if (room <= 0) { toast('사진은 최대 2장까지예요'); return; }
    var take = files.slice(0, room);
    for (var i = 0; i < take.length; i++) {
      try { ks.form.photos.push(await fileToDataURL(take[i], 1024)); } catch (e) {}
    }
    ks.form.open = true;
    ksSave();
    if (state.tab === 'kship') renderKs(true);
    if (ks.form.photos.length) ksExtract();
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
        model: AI_MODEL, response_format: { type: 'json_object' }, temperature: 0, max_tokens: 350,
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
    var photosNow = ks.form.photos.slice(0, 2);
    if (!photosNow.length) return;
    if (!readAIKey()) { ks.form.ai = 'nokey'; ksSave(); if (state.tab === 'kship') renderKs(true); return; }
    ks.form.ai = 'reading'; ksSave();
    if (state.tab === 'kship') renderKs(true);
    try {
      var out = await ksAiExtract(photosNow);
      var got = 0;
      var kno = String((out && out.kno) || '').trim();
      if (kno) { ks.form.kno = kno; got++; }
      var kd = ksNormDate((out && out.kdate) || '');
      if (kd) { ks.form.kdate = kd; got++; }
      var nm = String((out && out.name) || '').trim();
      if (nm) { ks.form.name = nm; got++; }
      var pv = out && out.price;
      var pn = (typeof pv === 'number') ? Math.round(pv) : Number(String(pv || '').replace(/[^\d]/g, ''));
      if (pn > 0) { ks.form.price = String(pn); got++; }
      ks.form.ai = got === 4 ? 'done' : (got > 0 ? 'partial' : 'fail');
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

  /* ── 출고지시서 만들기 · 전단계 · 출고 완료 · 삭제 · 비우기 · 매출 초기화 ── */
  async function ksCreateDispatch() {
    var f = ks.form;
    var kno = String(f.kno || '').trim();
    var kdate = ksNormDate(f.kdate);
    var name = String(f.name || '').trim();
    var priceStr = String(f.price || '').replace(/[^\d]/g, '');
    var price = Number(priceStr) || 0;
    if (!kno) { toast('수거번호를 적어 주세요'); ksFocus('ksKno'); return; }
    if (!kdate) { toast('수거 날짜를 적어 주세요 (예: 12/17)'); ksFocus('ksKdate'); return; }
    if (!name) { toast('상품 품명을 적어 주세요'); ksFocus('ksName'); return; }
    if (!price) { toast('판매 금액을 적어 주세요'); ksFocus('ksPrice'); return; }
    var no = f.no || ksTakeNo();
    var src = '';
    if (f.photos[0]) src = await ksShrink(f.photos[0], 480, 0.72);
    var now = Date.now();
    var rec = {
      id: 'd' + now.toString(36) + Math.random().toString(36).slice(2, 6),
      no: no, src: src, name: name, price: price, kno: kno, kdate: kdate,
      itemId: ksMatchShareId(name), createdAt: now, updatedAt: now, _pending: true
    };
    ks.dispatches.push(rec);
    ks.form = { open: false, photos: [], kno: '', kdate: '', name: '', price: '', no: '', ai: 'idle' };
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
    ksDropShare(d.itemId || ksMatchShareId(d.name));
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
      if (act === 'pick') { var kf = $('ksFile'); if (kf) { kf.value = ''; kf.click(); } return; }
      if (act === 'rm') { var pi = Number(el.getAttribute('data-i')); ks.form.photos.splice(pi, 1); ksSave(); renderKs(true); return; }
      if (act === 'cal') {
        var dp = $('ksDatePick'); if (!dp) return;
        if (e.target === dp) return;         /* 투명 달력 칸이 직접 탭을 받았다 — 브라우저가 연다 */
        if (ks.form.kdate) dp.value = ksDateToISO(ks.form.kdate) || dp.value;
        try { if (dp.showPicker) dp.showPicker(); else dp.click(); } catch (err) { try { dp.focus(); dp.click(); } catch (e2) {} }
        return;
      }
      if (act === 'sub') { ks.sub = el.getAttribute('data-v') || 'list'; ksSave(); renderKs(true); return; }
      if (act === 'submit') { ksCreateDispatch(); return; }
      if (act === 'prev') { ksPrev(id); return; }
      if (act === 'done') { ksComplete(id); return; }
      if (act === 'del') { ksDeleteRow(id); return; }
      if (act === 'clear') { ksClearDone(); return; }
      if (act === 'reset') { ksResetSales(); return; }
    });
    root.addEventListener('input', function (e) {
      var inp = e.target;
      if (!inp || inp.tagName !== 'INPUT') return;
      if (inp.id === 'ksKno') { ks.form.kno = inp.value; ksSave(); return; }
      if (inp.id === 'ksKdate') {
        ks.form.kdate = inp.value;
        var sb = $('ksSubmit'); if (sb) sb.textContent = ksSubmitLabel();
        ksSave(); return;
      }
      if (inp.id === 'ksName') { ks.form.name = inp.value; ksSave(); return; }
      if (inp.id === 'ksPrice') {
        var digits = inp.value.replace(/[^\d]/g, '');
        ks.form.price = digits;
        inp.value = digits ? Number(digits).toLocaleString('en-US') : '';
        ksSave(); return;
      }
    });
    root.addEventListener('focusout', function (e) {
      var inp = e.target;
      if (inp && inp.id === 'ksKdate') {
        var nd = ksNormDate(inp.value);
        ks.form.kdate = nd;
        if (inp.value !== nd) inp.value = nd;
        var sb = $('ksSubmit'); if (sb) sb.textContent = ksSubmitLabel();
        ksSave();
      }
    });
    var kf = $('ksFile');
    if (kf) kf.addEventListener('change', function () { var f = kf.files; ksAddPhotos(f); kf.value = ''; });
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
