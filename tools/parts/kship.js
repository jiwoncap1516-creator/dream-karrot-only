  /* ══════════════════ 🚚 당근 출고 v4 — 날짜별 분류 · 자체 매출 집계 · 📊 매출확인(날마다·기간조회) · ✏️수정/🗑️삭제/↩️복구 ══════════════════
     · 상단 큼직한 2칸 전환 바는 어느 화면에서나 그대로: [📝 출고지시서 만들기] | [📋 출고지시서 (N건)]
     · 상단 집계: 오늘 출고 N건 · OOO원 | 전체 지시서 N건 · OOO원 — 이 앱(자기 저장소 shops/dream-karrot-only) 자료만으로 계산
       (오늘 = 한국 시간 KST 오늘 날짜 MM/DD 와 출고 날짜(kdate 정규화)가 같은 지시서)
     · 만들기 화면: ① 상품 사진 + ② 수거 정보 두 장을 올리면 AI가 품번 · 출고 날짜 · 수거번호 · 상품명 · 판매금액 5칸을 채운다
     · 지시서 목록: 날짜(MM/DD)별로 묶고(같은 날짜는 표준 키 하나로 합침 — 중복 그룹 금지) 날짜 헤더에 그 날 건수·소계
     · 지시서 카드(심플 · 큼직): 사진 2장(탭하면 크게 보기) + 수거번호(크게) + 출고 날짜 + 품번 · 상품명 · 판매금액 + [✏️ 수정] [🗑️ 삭제]
     · 카드마다 개별 체크 → 상단 일괄 바의 [전체 선택] · [오늘만 체크] · [✅ 출고완료 (N건)] · [↩️ 복구]
       오늘만 체크 = 출고 날짜가 KST 오늘인 지시서만 체크/해제(다른 날짜 건은 건드리지 않는다)
       출고완료 = 체크한 지시서를 목록에서 일괄 빼고 완료 매출 이력(done)에 저장 · 복구 = 방금 출고완료/삭제한 건을 그대로 되돌림
     · 📊 매출확인(상단 작은 버튼): 출고완료 매출 이력을 날마다(건수·금액·사진·품명) 와 기간조회(시작일~종료일 총 건수·금액 총합)로 본다
     · 저장: localStorage 'dkonly_ks_v1' + Firestore shops/dream-karrot-only/{dispatches, done} · sales/main
       사진 필드: img(① 상품 사진) · img2(② 수거 정보) — 예전 기록의 src(한 장만 저장된 것)도 그대로 읽는다 */
  function esc(s) {
    return String(s === undefined || s === null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function ksPad2(n) { n = String(n); return n.length < 2 ? '0' + n : n; }
  function ksYmNow() { var d = ksKstDate(); return d.y + '-' + ksPad2(d.m); }
  function ksDefaultSales() { return { month: ksYmNow(), monthTotal: 0, total: 0, count: 0, updatedAt: 0 }; }
  /* 한국 시간(KST = UTC+9) 오늘 날짜 — 기기 시간대와 상관없이 KST 기준으로 계산한다 */
  function ksKstDate() {
    var d = new Date(Date.now() + 9 * 3600 * 1000);
    return { y: d.getUTCFullYear(), m: d.getUTCMonth() + 1, d: d.getUTCDate() };
  }
  function ksTodayKey() { var k = ksKstDate(); return ksPad2(k.m) + '/' + ksPad2(k.d); }
  /* 날짜 문자열을 모두 MM/DD 표준 키 하나로: 12/18 · 12-18 · 12.18 · 12월 18일 · 2026-12-18 · 2026년 12월 18일 · 20261218 · 1218 */
  function ksNormDate(s) {
    var v = String(s || '').trim();
    if (!v) return '';
    var mm = 0, dd = 0, m;
    if ((m = v.match(/(\d{4})\s*(?:[\/.\-]|년)\s*(\d{1,2})\s*(?:[\/.\-]|월)\s*(\d{1,2})\s*일?/))) {
      mm = parseInt(m[2], 10); dd = parseInt(m[3], 10);
    } else if ((m = v.match(/(\d{1,2})\s*(?:[\/.\-]|월)\s*(\d{1,2})\s*일?/))) {
      mm = parseInt(m[1], 10); dd = parseInt(m[2], 10);
    } else if ((m = v.match(/^(\d{4})(\d{2})(\d{2})$/))) {
      mm = parseInt(m[2], 10); dd = parseInt(m[3], 10);
    } else if ((m = v.match(/^(\d{1,2})(\d{2})$/))) {
      mm = parseInt(m[1], 10); dd = parseInt(m[2], 10);
    }
    if (mm >= 1 && mm <= 12 && dd >= 1 && dd <= 31) return ksPad2(mm) + '/' + ksPad2(dd);
    return v;
  }
  function ksDateToISO(k) {
    var m = String(ksNormDate(k) || '').match(/^(\d{1,2})\/(\d{1,2})$/);
    if (!m) return '';
    return ksKstDate().y + '-' + ksPad2(m[1]) + '-' + ksPad2(m[2]);
  }
  function ksDateSortKey(k) {
    var m = String(ksNormDate(k) || '').match(/^(\d{1,2})\/(\d{1,2})$/);
    return m ? (parseInt(m[1], 10) * 100 + parseInt(m[2], 10)) : 99999;
  }
  var KS_WD = ['일', '월', '화', '수', '목', '금', '토'];
  function ksDateLabel(k) {
    var s = ksNormDate(k);
    var m = String(s || '').match(/^(\d{1,2})\/(\d{1,2})$/);
    if (!m) return s || '—';
    var mm = parseInt(m[1], 10), dd = parseInt(m[2], 10);
    var d = new Date(ksKstDate().y, mm - 1, dd);
    return ksPad2(mm) + '/' + ksPad2(dd) + ' (' + T(KS_WD[d.getDay()] || '') + ')';
  }
  /* 품번(A013) — 대문자·영숫자만 */
  function ksNormNo(v) {
    return String(v || '').replace(/[^0-9A-Za-z_-]/g, '').slice(0, 12).toUpperCase();
  }
  function ksMoney(n) { return (Number(n) || 0).toLocaleString('en-US'); }
  /* 달력 아이콘 — 이모지(📅)는 기기마다 특정 날짜 그림으로 보여서 SVG로 그린다 */
  var KS_CAL_SM = '<svg viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><rect x="3" y="5" width="18" height="16" rx="3" /><path d="M8 3v4M16 3v4M3 10h18" /></svg>';
  var KS_CAL_SVG = '<svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><rect x="3" y="5" width="18" height="16" rx="3" /><path d="M8 3v4M16 3v4M3 10h18" /></svg>';

  var LS_KS = 'dkonly_ks_v1';
  var EXTRACT_SYS = '너는 당근마켓 상품글·판매완료 화면 캡처와 수거(바로구매) 정보 캡처에서 정보를 읽는 도우미다.\n' +
    '사진 2장이 오며 순서는 정해져 있지 않다 — 1번 칸이 상품 사진이고 2번 칸이 수거 정보라는 보장이 없다.\n' +
    '두 장을 모두 보고 어느 사진에 상품 정보(품번·상품명·판매금액)가 있고 어느 사진에 수거 정보(수거번호·출고 날짜)가 있는지 스스로 가려낸 뒤, 다음 5가지를 찾아 JSON으로만 답한다.\n' +
    '- no: 상품 품번. 상품글 본문·제목에 적힌 번호. 예: "A013"\n' +
    '- kdate: 출고(수거) 날짜. "MM/DD" 형식 예: "12/18" (예: "12월 18일 (금)" → "12/18")\n' +
    '- kno: 수거번호. 예: "당근 604D", "당근 144동"\n' +
    '- name: 상품명. 예: "하이드로젠 후드 패딩 L 베이지"\n' +
    '- price: 판매 금액 숫자만 (원). 예: 45000\n' +
    '사진에서 찾을 수 없는 값은 "" 또는 0으로 둔다. 지어내지 않는다.\n' +
    'JSON: {"no":"...","kdate":"...","kno":"...","name":"...","price":0}';
  var EXTRACT_ASK = '사진 2장을 순서 상관없이 보내. 두 장을 모두 보고(어느 쪽이 상품 사진이고 어느 쪽이 수거 정보인지는 네가 판단해서) 품번, 출고 날짜, 수거번호, 상품명, 판매 금액을 읽어서 JSON으로만 답해 줘.';

  var ks = {
    /* sub: 'list'(📋 출고지시서 — 기본) | 'make'(📝 출고지시서 만들기) | 'sales'(✅ 매출 — 지시서 화면 아래 링크로만 들어간다)
       v7 — 3번 탭에 들어가면 [📋 출고지시서]를 누르지 않아도 전체 지시서 목록(list)이 먼저 보인다 */
    form: { photos: [], no: '', kdate: '', kno: '', name: '', price: '', ai: 'idle', editingId: '' },
    sub: 'list', dispatches: [], done: [], sales: ksDefaultSales(),
    sel: {}, undo: [], rangeFrom: '', rangeTo: '',
    loaded: false, synced: false, pushedAt: {}, dead: {}, seq: 0, pick: 0
  };

  /* ── 이 폰 저장 (사진 2장이 쌓여 공간이 모자라면 오래된 기록의 사진만 빼고 다시 저장) ── */
  function ksSlimList(list, keep) {
    var n = 0;
    return list.map(function (r) {
      n++;
      return n > keep ? Object.assign({}, r, { img: '', img2: '', src: '' }) : r;
    });
  }
  function ksSave() {
    var steps = [9999, 6, 0];
    for (var i = 0; i < steps.length; i++) {
      try {
        localStorage.setItem(LS_KS, JSON.stringify({
          form: ks.form, sub: ks.sub, sales: ks.sales, seq: ks.seq, rangeFrom: ks.rangeFrom, rangeTo: ks.rangeTo,
          dispatches: ksSlimList(ks.dispatches, steps[i]), done: ksSlimList(ks.done, steps[i])
        }));
        return true;
      } catch (e) {}
    }
    return false;
  }
  /* 예전 기록 호환 — 사진 한 장짜리(src)는 img 로 읽는다 */
  function ksNormRec(r) {
    var o = Object.assign({}, r || {});
    if (!o.img && o.src) o.img = o.src;
    if (!o.img2) o.img2 = '';
    return o;
  }
  function ksLoad() {
    try {
      var raw = JSON.parse(localStorage.getItem(LS_KS) || 'null');
      if (raw && typeof raw === 'object') {
        if (raw.form && typeof raw.form === 'object') ks.form = Object.assign(ks.form, raw.form);
        if (!Array.isArray(ks.form.photos)) ks.form.photos = [];
        if (typeof ks.form.editingId !== 'string') ks.form.editingId = '';
        /* v7 — 예전 버전이 sub:'make'로 저장해 둔 폰도 새로고침하면 바로 전체 지시서 목록으로 시작한다 */
        if (raw.sub === 'done' || raw.sub === 'sales') ks.sub = 'sales';
        else ks.sub = 'list';
        if (Array.isArray(raw.dispatches)) ks.dispatches = raw.dispatches.map(ksNormRec);
        if (Array.isArray(raw.done)) ks.done = raw.done.map(ksNormRec);
        if (raw.sales && typeof raw.sales === 'object') ks.sales = Object.assign(ksDefaultSales(), raw.sales);
        if (typeof raw.rangeFrom === 'string') ks.rangeFrom = raw.rangeFrom;
        if (typeof raw.rangeTo === 'string') ks.rangeTo = raw.rangeTo;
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
  /* 사진 두 장 — ① img(예전 기록은 src) ② img2 */
  function ksPic1(d) { return (d && (d.img || d.src)) || ''; }
  function ksPic2(d) { return (d && d.img2) || ''; }
  function ksPicsOf(d) { return [ksPic1(d), ksPic2(d)].filter(Boolean); }
  function ksSumOf(list) { return list.reduce(function (a, b) { return a + (Number(b.price) || 0); }, 0); }

  /* ── 날짜별 묶음 — 모든 날짜 표기를 MM/DD 표준 키 하나로 합쳐 같은 날짜 그룹이 두 번 나오지 않는다 ── */
  function ksDateKeyOf(kdate) {
    var n = ksNormDate(kdate || '');
    return /^\d{2}\/\d{2}$/.test(n) ? n : '';
  }
  function ksDateGroups(list) {
    var map = {}, keys = [];
    list.forEach(function (r) {
      var std = ksDateKeyOf(r.kdate);
      var raw = String(r.kdate || '').trim();
      var key = std || raw || '__none__';
      if (!map[key]) { map[key] = { key: key, std: std, raw: raw, items: [] }; keys.push(key); }
      map[key].items.push(r);
    });
    keys.sort(function (a, b) {
      var d = ksDateSortKey(a) - ksDateSortKey(b);
      if (d) return d;
      return String(a).localeCompare(String(b));
    });
    return keys.map(function (key) {
      var g = map[key];
      g.items.sort(function (a, b) { return (Number(a.createdAt) || 0) - (Number(b.createdAt) || 0); });
      g.count = g.items.length;
      g.sum = ksSumOf(g.items);
      g.isToday = !!g.std && g.std === ksTodayKey();
      return g;
    });
  }
  /* ── 상단 집계 — 이 앱 자기 지시서(ks.dispatches)만으로 계산한다 ──
     오늘 출고 = 출고 날짜(kdate 정규화 MM/DD)가 KST 오늘인 지시서 · 전체 지시서 = 목록 전체 */
  function ksStatsCalc(list) {
    var all = list || ks.dispatches;
    var today = ksTodayKey();
    var t = all.filter(function (r) { return ksDateKeyOf(r.kdate) === today; });
    return {
      todayKey: today, todayCount: t.length, todaySum: ksSumOf(t),
      allCount: all.length, allSum: ksSumOf(all)
    };
  }
  /* ── 출고완료 매출 이력 날짜(YYYY-MM-DD) — 출고 날짜(kdate) 기준, 해는 완료 시각(doneAt · KST)에서 ── */
  function ksDoneDateKey(d) {
    var t = Number(d.doneAt) || Number(d.updatedAt) || Date.now();
    var kd = new Date(t + 9 * 3600 * 1000);
    var y = kd.getUTCFullYear(), dm = kd.getUTCMonth() + 1;
    var m = ksDateKeyOf(d.kdate).match(/^(\d{2})\/(\d{2})$/);
    if (m) {
      var mm = parseInt(m[1], 10);
      if (mm === 12 && dm === 1) y -= 1;
      if (mm === 1 && dm === 12) y += 1;
      return y + '-' + m[1] + '-' + m[2];
    }
    return y + '-' + ksPad2(dm) + '-' + ksPad2(kd.getUTCDate());
  }
  function ksIsoLabel(iso) {
    var m = String(iso || '').match(/^(\d{4})-(\d{2})-(\d{2})$/);
    if (!m) return String(iso || '');
    var d = new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
    return m[2] + '/' + m[3] + ' (' + T(KS_WD[d.getDay()] || '') + ')';
  }
  function ksDoneGroups(list) {
    var map = {}, keys = [];
    list.forEach(function (d) {
      var k = ksDoneDateKey(d);
      if (!map[k]) { map[k] = { key: k, items: [] }; keys.push(k); }
      map[k].items.push(d);
    });
    keys.sort(function (a, b) { return a < b ? 1 : (a > b ? -1 : 0); });
    return keys.map(function (k) {
      var g = map[k];
      g.items.sort(function (a, b) { return (Number(b.doneAt) || 0) - (Number(a.doneAt) || 0); });
      g.count = g.items.length;
      g.sum = ksSumOf(g.items);
      return g;
    });
  }
  function ksDoneInRange(list, from, to) {
    return list.filter(function (d) {
      var k = ksDoneDateKey(d);
      if (from && k < from) return false;
      if (to && k > to) return false;
      return true;
    });
  }

  /* ── Firestore (shops/dream-karrot-only) · 실시간 듣기 ── */
  function ksColRef(name) { return sync.fs.collection(sync.db, 'shops', SHOP, name); }
  function ksDocRef(name, id) { return sync.fs.doc(sync.db, 'shops', SHOP, name, id); }
  function ksSalesRef() { return sync.fs.doc(sync.db, 'shops', SHOP, 'sales', 'main'); }
  function ksStripDispatch(d) {
    return {
      no: d.no || '', img: ksPic1(d), img2: ksPic2(d), src: d.src || '',
      name: d.name || '', price: Number(d.price) || 0,
      kno: d.kno || '', kdate: d.kdate || '', itemId: d.itemId || '',
      doneAt: Number(d.doneAt) || 0, createdAt: Number(d.createdAt) || 0, updatedAt: Number(d.updatedAt) || 0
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
      var rm = remote[id], lc = byId[id];
      if (ks.dead[dk] && now - ks.dead[dk] < 30000) {   /* 방금 이 폰에서 지운 문서 — 늦게 도착한 스냅샷 무시 */
        if (lc) out.push(lc);                          /* 이미 이 폰에서 되살렸으면 그 기록을 지킨다 */
        return;
      }
      if (lc && (lc._pending || (Number(lc.updatedAt) || 0) > (Number(rm.updatedAt) || 0))) { out.push(lc); return; }
      var rec = ksNormRec(Object.assign({}, rm, { id: id })); delete rec._pending;
      if (lc && ksSame(lc, rec)) out.push(lc);
      else { out.push(rec); changed = true; }
    });
    arr.forEach(function (lc) {
      if (remote[lc.id]) return;
      if (lc._pending || (ks.pushedAt[lc.id] && now - ks.pushedAt[lc.id] < 20000)) { out.push(lc); return; }
      changed = true;
    });
    if (out.length !== arr.length) changed = true;
    if (changed) {
      ks[col] = out;
      /* 목록에서 사라진 지시서의 체크는 푼다 */
      Object.keys(ks.sel).forEach(function (id) {
        if (!ks.dispatches.some(function (r) { return r.id === id; })) delete ks.sel[id];
      });
      ksSave();
      if (state.tab === 'kship') renderKs(true);
    }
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

  /* ── 체크(선택) ── */
  function ksSelCount() { return ks.dispatches.filter(function (r) { return !!ks.sel[r.id]; }).length; }
  function ksSelAllOn() { return ks.dispatches.length > 0 && ksSelCount() === ks.dispatches.length; }
  function ksSelToggle(id) {
    if (!id) return;
    if (ks.sel[id]) delete ks.sel[id]; else ks.sel[id] = true;
    renderKs(true);
  }
  function ksSelAll() {
    if (ksSelAllOn()) ks.sel = {};
    else ks.dispatches.forEach(function (r) { ks.sel[r.id] = true; });
    renderKs(true);
  }
  /* 오늘만 체크 — 출고 날짜(kdate 정규화 MM/DD)가 KST 오늘인 지시서 id만 */
  function ksTodayIds() {
    var today = ksTodayKey();
    return ks.dispatches.filter(function (r) { return ksDateKeyOf(r.kdate) === today; })
      .map(function (r) { return r.id; });
  }
  function ksSelTodayStats() {
    var ids = ksTodayIds(), on = 0;
    ids.forEach(function (id) { if (ks.sel[id]) on++; });
    return { n: ids.length, on: on, all: ids.length > 0 && on === ids.length, some: on > 0 };
  }
  /* 오늘 건이 하나도 없으면 아무것도 건드리지 않는다(다른 날짜 선택 보존) */
  function ksSelToday() {
    var t = ksSelTodayStats();
    if (!t.n) return;
    var ids = ksTodayIds();
    ids.forEach(function (id) { if (t.all) delete ks.sel[id]; else ks.sel[id] = true; });
    renderKs(true);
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
  /* 상단 큼직한 2칸 전환 바 — 만들기 | 지시서 (N건) : 어느 화면에서나 그대로 있다 */
  function ksTopHTML() {
    var n = ks.dispatches.length;
    var onMake = ks.sub === 'make';
    return '<div class="dks-tabs2" role="tablist">' +
      '<button type="button" role="tab" class="dks-t2' + (onMake ? ' on' : '') + '" data-dks="sub" data-v="make" aria-selected="' + onMake + '">' +
        '<span class="ic" aria-hidden="true">📝</span><span class="tx">' + esc(T('출고지시서 만들기')) + '</span></button>' +
      '<button type="button" role="tab" class="dks-t2' + (onMake ? '' : ' on') + '" data-dks="sub" data-v="list" aria-selected="' + (!onMake) + '">' +
        '<span class="ic" aria-hidden="true">📋</span><span class="tx">' + esc(T('출고지시서')) + '</span>' +
        '<i class="n">' + esc(T('{n}건', { n: n })) + '</i></button>' +
    '</div>';
  }
  /* 상단 집계 — 오늘 출고 N건 · OOO원 | 전체 지시서 N건 · OOO원 + 작은 📊 매출확인 버튼 */
  function ksStatsHTML() {
    var s = ksStatsCalc();
    return '<section class="dks-stats" aria-label="' + esc(T('출고 집계')) + '">' +
      '<div class="dks-stathd">' +
        '<span class="ttl">' + esc(T('출고 현황')) + '</span>' +
        '<button type="button" class="dks-salesbtn" data-dks="salesmodal">' + esc(T('📊 매출확인')) + '</button>' +
      '</div>' +
      '<div class="dks-statgrid">' +
        '<div class="dks-stat today">' +
          '<span class="lb"><span>' + esc(T('오늘 출고')) + '</span><i>' + esc(ksDateLabel(s.todayKey)) + '</i></span>' +
          '<b class="cnt" data-kstat="today-count">' + esc(T('{n}건', { n: s.todayCount })) + '</b>' +
          '<b class="amt" data-kstat="today-amt">' + esc(ksMoney(s.todaySum)) + '<small>' + esc(T('원')) + '</small></b>' +
        '</div>' +
        '<div class="dks-stat all">' +
          '<span class="lb"><span>' + esc(T('전체 지시서')) + '</span></span>' +
          '<b class="cnt" data-kstat="all-count">' + esc(T('{n}건', { n: s.allCount })) + '</b>' +
          '<b class="amt" data-kstat="all-amt">' + esc(ksMoney(s.allSum)) + '<small>' + esc(T('원')) + '</small></b>' +
        '</div>' +
      '</div>' +
    '</section>';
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
    var ai = ksAiInfo();
    var editing = !!f.editingId;
    return (editing ? '<div class="dks-editbar"><b>' + esc(T('✏️ 지시서 수정 중')) + '</b><span>' + esc(f.no || '') + '</span></div>' : '') +
      '<p class="dks-hintline">' + esc(T('사진 2장을 순서 상관없이 올리면')) + ' <b>' + esc(T('AI가 알아서 읽고 5칸을 채워요')) + '</b></p>' +
      '<section class="dks-photocard">' +
        '<div class="dks-photorow">' + ksSlotHTML(0, '🖼️', T('사진 1')) + ksSlotHTML(1, '🖼️', T('사진 2')) + '</div>' +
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
        '<p class="note">' + esc(T('올린 사진 2장이 모두 지시서에 들어가요')) + '</p>' +
        '<button type="button" class="dks-cta" id="ksSubmit" data-dks="submit">' + esc(editing ? T('✏️ 수정 저장') : T('📋 출고지시서 만들기')) + '</button>' +
        (editing ? '<button type="button" class="dks-editcancel" data-dks="editcancel">' + esc(T('취소')) + '</button>' : '') +
      '</div>';
  }
  /* 상단 일괄 제어 바 — 전체 선택 · ✅ 출고완료 (N건) · ↩️ 복구 */
  function ksBulkHTML() {
    var n = ks.dispatches.length, sel = ksSelCount(), all = ksSelAllOn();
    var aria = all ? 'true' : (sel ? 'mixed' : 'false');
    var mark = all ? '✓' : (sel ? '–' : '');
    var td = ksSelTodayStats();
    var tAria = td.all ? 'true' : (td.some ? 'mixed' : 'false');
    var tMark = td.all ? '✓' : (td.some ? '–' : '');
    return '<div class="dks-bulk">' +
      '<div class="dks-bk-top">' +
        '<button type="button" class="dks-all" data-dks="selall" role="checkbox" aria-checked="' + aria + '"' + (n ? '' : ' disabled') + '>' +
          '<span class="bx" aria-hidden="true">' + mark + '</span><span>' + esc(T('전체 선택')) + '</span></button>' +
        '<button type="button" class="dks-all dks-seltoday" data-dks="seltoday" role="checkbox" aria-checked="' + tAria + '"' + (td.n ? '' : ' disabled') + '>' +
          '<span class="bx" aria-hidden="true">' + tMark + '</span><span>' + esc(T('오늘만 체크')) + '</span></button>' +
        '<span class="dks-bk-cnt">' + esc(T('선택 {n}건', { n: sel })) + '</span>' +
      '</div>' +
      '<div class="dks-bk-btns">' +
        '<button type="button" class="dks-bk-done" data-dks="bulkdone"' + (sel ? '' : ' disabled') + '>' +
          esc(T('✅ 출고완료 ({n}건)', { n: sel })) + '</button>' +
        '<button type="button" class="dks-bk-undo" data-dks="undo"' + (ks.undo.length ? '' : ' disabled') + '>' +
          esc(T('↩️ 복구')) + '</button>' +
      '</div>' +
    '</div>';
  }
  /* 지시서 카드 — 사진 2장 · 수거번호(크게) · 출고 날짜 · 품번 · 상품명 · 판매금액 만 */
  function ksCardHTML(d) {
    var p1 = ksPic1(d), p2 = ksPic2(d);
    var on = !!ks.sel[d.id];
    var photos;
    if (p1 && p2) {
      photos = '<div class="dks-photos two">' +
        '<button type="button" class="dks-ph" data-dks="zoom" data-i="0" aria-label="' + esc(T('사진 {n} 크게 보기', { n: 1 })) + '">' +
          '<img src="' + esc(p1) + '" alt="" /><i class="phl" aria-hidden="true">1</i></button>' +
        '<button type="button" class="dks-ph" data-dks="zoom" data-i="1" aria-label="' + esc(T('사진 {n} 크게 보기', { n: 2 })) + '">' +
          '<img src="' + esc(p2) + '" alt="" /><i class="phl" aria-hidden="true">2</i></button>' +
      '</div>';
    } else if (p1 || p2) {
      photos = '<div class="dks-photos one">' +
        '<button type="button" class="dks-ph" data-dks="zoom" data-i="0" aria-label="' + esc(T('사진 크게 보기')) + '">' +
          '<img src="' + esc(p1 || p2) + '" alt="" /></button>' +
      '</div>';
    } else {
      photos = '<div class="dks-photos none"><span aria-hidden="true">🥕</span><small>' + esc(T('사진 없음')) + '</small></div>';
    }
    return '<article class="dks-card' + (on ? ' dks-sel' : '') + '" data-id="' + esc(d.id) + '">' +
      '<div class="dks-ctop">' +
        '<button type="button" class="dks-ck" data-dks="ck" role="checkbox" aria-checked="' + on + '" aria-label="' + esc(T('선택')) + '">✓</button>' +
        (d.no ? '<span class="dks-bno">' + esc(d.no) + '</span>' : '') +
        '<span class="dks-cdate"><span class="dks-cal-ic" aria-hidden="true">' + KS_CAL_SM + '</span>' + esc(ksDateLabel(d.kdate)) + '</span>' +
      '</div>' +
      photos +
      '<div class="dks-kno"><i>' + esc(T('수거번호')) + '</i><b>' + esc(d.kno || '—') + '</b></div>' +
      '<p class="dks-cname">' + esc(d.name || '') + '</p>' +
      '<div class="dks-cprice"><b>' + esc(ksMoney(d.price)) + '</b><em>' + esc(T('원')) + '</em></div>' +
      '<div class="dks-cacts">' +
        '<button type="button" class="dks-cact ed" data-dks="edit">' + esc(T('✏️ 수정')) + '</button>' +
        '<button type="button" class="dks-cact del" data-dks="del">' + esc(T('🗑️ 삭제')) + '</button>' +
      '</div>' +
    '</article>';
  }
  function ksListHTML() {
    if (!ks.dispatches.length) {
      var undoN = ks.undo.length ? (ks.undo[ks.undo.length - 1].items || []).length : 0;
      return '<div class="dks-emptybox"><span class="ico" aria-hidden="true">🥕</span>' +
        '<span class="tx"><b>' + esc(T('출고 대기 없음')) + '</b>' +
        '<small>' + esc(T('📝 출고지시서 만들기에서 사진 2장을 올려 주세요')) + '</small></span></div>' +
        (undoN ? '<button type="button" class="dks-emptyundo" data-dks="undo">' + esc(T('↩️ 방금 {n}건 복구', { n: undoN })) + '</button>' : '');
    }
    var groups = ksDateGroups(ks.dispatches);
    return '<div class="dks-list">' + groups.map(function (g) {
      var lbl = g.std ? ksDateLabel(g.std) : (g.raw || T('날짜 없음'));
      return '<section class="dks-dgrp" data-date="' + esc(g.key) + '">' +
        '<div class="dks-dhd">' +
          '<b class="dks-dlbl">' + esc(lbl) + '</b>' +
          (g.isToday ? '<em class="dks-today">' + esc(T('오늘')) + '</em>' : '') +
          '<span class="dks-dmeta">' + esc(T('{n}건 · {total}원', { n: g.count, total: ksMoney(g.sum) })) + '</span>' +
        '</div>' +
        '<div class="dks-dlist">' + g.items.map(ksCardHTML).join('') + '</div>' +
      '</section>';
    }).join('') + '</div>';
  }
  /* ── 📊 매출확인 — 출고완료 매출 이력(ks.done · 이 앱 자기 저장소만) 날마다 · 기간조회 ── */
  function ksRangeDefault() {
    var tc = ksKstDate();
    return { from: tc.y + '-' + ksPad2(tc.m) + '-01', to: tc.y + '-' + ksPad2(tc.m) + '-' + ksPad2(tc.d) };
  }
  function ksDoneRowHTML(d) {
    var pic = ksPic1(d);
    return '<article class="dks-mrow" data-id="' + esc(d.id) + '">' +
      '<div class="dks-mthumb">' + (pic ? '<img src="' + esc(pic) + '" alt="" />' : '<span aria-hidden="true">🥕</span>') + '</div>' +
      '<div class="dks-mmain"><b>' + esc(d.name || '') + '</b>' +
        '<span>' + esc([d.no || '', d.kno || '', ksDateLabel(d.kdate)].filter(Boolean).join(' · ')) + '</span></div>' +
      '<span class="dks-mamt">' + esc(ksMoney(d.price)) + '<small>' + esc(T('원')) + '</small></span>' +
    '</article>';
  }
  function ksPeriodHTML() {
    var from = ks.rangeFrom || '', to = ks.rangeTo || '';
    if (from && to && from > to) {
      return '<div class="dks-mrescard"><div class="dks-emptynote">' + esc(T('시작일이 종료일보다 늦어요')) + '</div></div>';
    }
    var items = ksDoneInRange(ks.done, from, to).slice().sort(function (a, b) {
      var ka = ksDoneDateKey(a), kb = ksDoneDateKey(b);
      if (ka !== kb) return ka < kb ? 1 : -1;
      return (Number(b.doneAt) || 0) - (Number(a.doneAt) || 0);
    });
    var sum = ksSumOf(items);
    var strip = items.map(function (d) {
      var pic = ksPic1(d);
      if (!pic) return '';
      return '<span class="dks-mpic"><img src="' + esc(pic) + '" alt="" /><i>' + esc(ksMoney(d.price)) + '</i></span>';
    }).join('');
    return '<div class="dks-mrescard">' +
      '<div class="dks-mresline"><span>' + esc(T('기간 합계')) + '</span>' +
        '<b class="cnt" data-km="period-cnt">' + esc(T('{n}건', { n: items.length })) + '</b>' +
        '<b class="amt" data-km="period-amt">' + esc(ksMoney(sum)) + '<small>' + esc(T('원')) + '</small></b></div>' +
      (strip ? '<div class="dks-mstrip">' + strip + '</div>' : '') +
      (items.length ? '<div class="dks-mrowlist">' + items.map(ksDoneRowHTML).join('') + '</div>'
        : '<div class="dks-emptynote">' + esc(T('이 기간에는 출고완료가 없어요')) + '</div>') +
    '</div>';
  }
  function ksSalesHTML() {
    var done = ks.done;
    var totalSum = ksSumOf(done);
    var groups = ksDoneGroups(done);
    var html = '<div class="dks-mtop">' +
      '<div><span>' + esc(T('전체 출고완료 매출')) + '</span>' +
        '<b data-km="all-cnt">' + esc(T('{n}건', { n: done.length })) + '</b></div>' +
      '<b class="dks-mtopamt" data-km="all-amt">' + esc(ksMoney(totalSum)) + '<small>' + esc(T('원')) + '</small></b>' +
    '</div>';
    html += '<section class="dks-msec"><h4>' + esc(T('📅 기간조회 매출')) + '</h4>' +
      '<div class="dks-mrange">' +
        '<label><span>' + esc(T('시작일')) + '</span><input type="date" id="ksFrom" value="' + esc(ks.rangeFrom) + '" /></label>' +
        '<i aria-hidden="true">~</i>' +
        '<label><span>' + esc(T('종료일')) + '</span><input type="date" id="ksTo" value="' + esc(ks.rangeTo) + '" /></label>' +
      '</div>' +
      '<div id="ksPeriodRes">' + ksPeriodHTML() + '</div></section>';
    html += '<section class="dks-msec"><h4>' + esc(T('📆 날마다 매출')) + '</h4>';
    if (!groups.length) {
      html += '<div class="dks-emptynote">' + esc(T('출고완료된 매출이 없어요')) + '</div>';
    } else {
      html += '<div class="dks-mdays">' + groups.map(function (g) {
        return '<div class="dks-mday" data-mdate="' + esc(g.key) + '">' +
          '<div class="dks-mdayhd"><b class="d">' + esc(ksIsoLabel(g.key)) + '</b>' +
            '<span class="m">' + esc(T('{n}건 · {total}원', { n: g.count, total: ksMoney(g.sum) })) + '</span></div>' +
          '<div class="dks-mdayrows">' + g.items.map(ksDoneRowHTML).join('') + '</div>' +
        '</div>';
      }).join('') + '</div>';
    }
    html += '</section>';
    return html;
  }
  function ksSalesOpen() {
    var body = $('ksSalesBody');
    if (!body) return;
    if (!ks.rangeFrom || !ks.rangeTo) {
      var d = ksRangeDefault();
      ks.rangeFrom = ks.rangeFrom || d.from; ks.rangeTo = ks.rangeTo || d.to;
      ksSave();
    }
    body.innerHTML = ksSalesHTML();
    openSheet('ksSalesSheet');
  }
  function ksSalesLinkHTML() {
    var dn = ks.done.length, sum = ksSumOf(ks.done);
    return '<button type="button" class="dks-salesrow" data-dks="salesopen">' +
      '<span aria-hidden="true">✅</span><span>' + esc(T('매출 보기')) + '</span>' +
      '<b>' + esc(T('{n}건 · {total}원', { n: dn, total: ksMoney(sum) })) + '</b><i aria-hidden="true">›</i></button>';
  }
  function ksDoneHTML() {
    var done = ks.done.slice().sort(function (a, b) { return (Number(b.doneAt) || 0) - (Number(a.doneAt) || 0); });
    var doneSum = ksSumOf(done);
    var sales = ks.sales || ksDefaultSales();
    var monthNum = Number(String(sales.month || ksYmNow()).split('-')[1]) || (new Date().getMonth() + 1);
    var html = '<div class="dks-saleshead"><button type="button" class="dks-salesback" data-dks="salesback">' + esc(T('← 출고지시서')) + '</button></div>' +
      '<article class="dks-sumcard">' +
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
      html += done.map(function (d) {
        var pic = ksPic1(d);
        return '<article class="dks-drow" data-id="' + esc(d.id) + '">' +
          '<div class="dks-thumb">' + (pic ? '<img src="' + esc(pic) + '" alt="" />' : '') + '</div>' +
          '<div class="dks-dmain"><b>' + esc(d.name) + '</b>' +
            '<span>' + esc((d.no ? d.no + ' · ' : '') + (d.kno || '') + ' · ' + ksDateLabel(d.kdate)) + '</span></div>' +
          '<span class="dks-amt">+' + esc(ksMoney(d.price)) + '<small>' + esc(T('원')) + '</small></span>' +
        '</article>';
      }).join('');
    }
    if (done.length > 0 && ks.dispatches.length === 0) {
      html += '<div class="dks-empty"><span class="ico" aria-hidden="true">🎉</span>' +
        '<b>' + esc(T('출고 완료!')) + '</b><span class="sub">' + esc(T('출고할 지시서가 모두 비었어요\n여기엔 출고한 매출만 남습니다')) + '</span></div>';
    }
    return html;
  }
  function renderKs(force) {
    if (!ks.loaded) ksLoad();
    var el = $('viewKship');
    if (!el) return;
    /* 수정 중이던 지시서가 사라졌으면(다른 폰에서 삭제 등) 수정 모드를 끝낸다 */
    if (ks.form.editingId && !ks.dispatches.some(function (r) { return r.id === ks.form.editingId; })) ks.form.editingId = '';
    var html = ksTopHTML() + ksStatsHTML();
    if (ks.sub === 'sales') html += ksDoneHTML();
    else if (ks.sub === 'make') html += ksFormHTML();
    else html += ksBulkHTML() + ksListHTML() + ksSalesLinkHTML();
    if (el.innerHTML !== html) el.innerHTML = html;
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
    ks.sub = 'make';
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
  /* 지시서 사진 크게 보기 — 앱 공용 크게 보기 상자(◀ ▶ · 저장)를 그대로 쓴다 */
  function ksZoom(d, idx) {
    var pics = ksPicsOf(d);
    if (!pics.length) { toast('사진이 없어요'); return; }
    var i = Math.max(0, Math.min(Number(idx) || 0, pics.length - 1));
    zoomState.x = { no: d.no || 'sheet', ths: pics };
    zoomState.i = i;
    zoomState.saved = {};
    zoomState.rows = [];
    zoomState.names = pics.map(function (p, k) {
      return String(d.no || 'sheet').replace(/[^\w-]/g, '') + '_' + (k + 1) + '_' + shareTimeStamp() + '.jpg';
    });
    shareZoomPaint();
    $('zoomBox').classList.add('on');
    syncLock();
  }

  /* ── 📋 출고지시서 만들기 ── */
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
    /* 사진 2장 모두 저장 — ① 상품 사진(img) ② 수거 정보(img2) */
    var img = '';
    if (f.photos[0]) img = await ksShrink(f.photos[0], 480, 0.72);
    var img2 = '';
    if (f.photos[1]) img2 = await ksShrink(f.photos[1], 480, 0.72);
    var now = Date.now();
    /* ✏️ 수정 모드 — 새로 만들지 않고 그 지시서를 고친다 */
    if (f.editingId) {
      var editRec = null;
      ks.dispatches.forEach(function (r) { if (r.id === f.editingId) editRec = r; });
      if (editRec) {
        editRec.no = no; editRec.img = img; editRec.img2 = img2; editRec.src = '';
        editRec.name = name; editRec.price = price; editRec.kno = kno; editRec.kdate = kdate;
        editRec.itemId = itemId; editRec.updatedAt = now; editRec._pending = true;
        ks.form = { photos: [], no: '', kdate: '', kno: '', name: '', price: '', ai: 'idle', editingId: '' };
        ks.sub = 'list';
        ksSave();
        ksPushDoc('dispatches', editRec);
        renderKs(true);
        toast('✏️ 지시서를 수정했어요');
        return;
      }
    }
    var rec = {
      id: 'd' + now.toString(36) + Math.random().toString(36).slice(2, 6),
      no: no, img: img, img2: img2, src: '', name: name, price: price, kno: kno, kdate: kdate,
      itemId: itemId, createdAt: now, updatedAt: now, _pending: true
    };
    ks.dispatches.push(rec);
    ks.form = { photos: [], no: '', kdate: '', kno: '', name: '', price: '', ai: 'idle', editingId: '' };
    ks.sub = 'list';
    ksSave();
    ksPushDoc('dispatches', rec);
    renderKs(true);
    toast('📋 출고지시서에 넣었어요');
  }
  /* ── ✏️ 지시서 수정 ── */
  function ksStartEdit(id) {
    var d = null;
    ks.dispatches.forEach(function (r) { if (r.id === id) d = r; });
    if (!d) return;
    ks.form = {
      photos: [ksPic1(d) || '', ksPic2(d) || ''], no: d.no || '', kdate: ksNormDate(d.kdate || ''),
      kno: d.kno || '', name: d.name || '', price: d.price ? String(d.price) : '', ai: 'idle', editingId: d.id
    };
    ks.sub = 'make';
    ksSave();
    renderKs(true);
    window.scrollTo({ top: 0, behavior: 'auto' });
  }
  function ksCancelEdit() {
    ks.form = { photos: [], no: '', kdate: '', kno: '', name: '', price: '', ai: 'idle', editingId: '' };
    ks.sub = 'list';
    ksSave();
    renderKs(true);
    window.scrollTo({ top: 0, behavior: 'auto' });
  }

  /* ── ✅ 출고완료(일괄) · ↩️ 복구 · 🗑 삭제 ── */
  function ksRecSnap(d) {
    return {
      id: d.id, no: d.no || '', img: ksPic1(d), img2: ksPic2(d), src: d.src || '',
      name: d.name || '', price: Number(d.price) || 0, kno: d.kno || '', kdate: d.kdate || '',
      itemId: d.itemId || '', createdAt: Number(d.createdAt) || 0, updatedAt: Number(d.updatedAt) || 0
    };
  }
  function ksPushUndo(act) {
    act.at = Date.now();
    ks.undo.push(act);
    if (ks.undo.length > 10) ks.undo.shift();
  }
  function ksBulkDone() {
    var ids = Object.keys(ks.sel).filter(function (id) { return !!ks.sel[id]; });
    var recs = ks.dispatches.filter(function (r) { return ids.indexOf(r.id) >= 0; });
    if (!recs.length) { toast('출고할 지시서를 체크해 주세요'); return; }
    var now = Date.now();
    var s = ks.sales || ksDefaultSales();
    var salesBefore = { month: s.month, monthTotal: Number(s.monthTotal) || 0, total: Number(s.total) || 0, count: Number(s.count) || 0 };
    var ym = ksYmNow();
    if (s.month !== ym) { s.month = ym; s.monthTotal = 0; }
    recs.forEach(function (d) {
      ks.dispatches = ks.dispatches.filter(function (r) { return r.id !== d.id; });
      ks.dead['dispatches:' + d.id] = now;
      ksDeleteDoc('dispatches', d.id);
      var rec = Object.assign(ksRecSnap(d), { doneAt: now, updatedAt: now, _pending: true });
      ks.done = ks.done.filter(function (r) { return r.id !== d.id; }).concat([rec]);
      ksPushDoc('done', rec);
      s.monthTotal = (Number(s.monthTotal) || 0) + (Number(d.price) || 0);
      s.total = (Number(s.total) || 0) + (Number(d.price) || 0);
      s.count = (Number(s.count) || 0) + 1;
    });
    s.updatedAt = now; s._pending = true;
    ks.sales = s;
    ksPushSales();
    ksPushUndo({ kind: 'complete', items: recs.map(ksRecSnap), salesBefore: salesBefore });
    ks.sel = {};
    ksSave();
    renderKs(true);
    toast('✅ {n}건 출고 완료 · 매출에 더했어요', { n: recs.length });
  }
  function ksDeleteOne(id) {
    var idx = -1;
    for (var i = 0; i < ks.dispatches.length; i++) if (ks.dispatches[i].id === id) { idx = i; break; }
    if (idx < 0) return;
    var d = ks.dispatches[idx];
    var snap = ksRecSnap(d);
    var now = Date.now();
    ks.dispatches.splice(idx, 1);
    delete ks.sel[id];
    ks.dead['dispatches:' + id] = now;
    ksDeleteDoc('dispatches', id);
    ksPushUndo({ kind: 'delete', items: [snap] });
    ksSave();
    renderKs(true);
    toast('지시서를 지웠어요 · ↩️ 복구로 되돌릴 수 있어요');
  }
  function ksUndo() {
    var act = ks.undo.pop();
    if (!act) { toast('복구할 내역이 없어요'); return; }
    var now = Date.now();
    var n = 0;
    if (act.kind === 'complete') {
      act.items.forEach(function (it) {
        ks.done = ks.done.filter(function (r) { return r.id !== it.id; });
        ks.dead['done:' + it.id] = now;
        delete ks.dead['dispatches:' + it.id];      /* 되살리는 지시서 — 방금 지움 표시를 풀어야 늦은 스냅샷에 안 지워진다 */
        ksDeleteDoc('done', it.id);
        var rec = Object.assign({}, it, { updatedAt: now, _pending: true });
        if (!ks.dispatches.some(function (r) { return r.id === rec.id; })) ks.dispatches.push(rec);
        ksPushDoc('dispatches', rec);
        n++;
      });
      var s = ks.sales || ksDefaultSales();
      s.month = act.salesBefore.month;
      s.monthTotal = act.salesBefore.monthTotal;
      s.total = act.salesBefore.total;
      s.count = act.salesBefore.count;
      s.updatedAt = now; s._pending = true;
      ks.sales = s;
      ksPushSales();
    } else if (act.kind === 'delete') {
      act.items.forEach(function (it) {
        delete ks.dead['dispatches:' + it.id];
        var rec = Object.assign({}, it, { updatedAt: now, _pending: true });
        if (!ks.dispatches.some(function (r) { return r.id === rec.id; })) ks.dispatches.push(rec);
        ksPushDoc('dispatches', rec);
        n++;
      });
    }
    ksSave();
    renderKs(true);
    toast('↩️ {n}건 되돌렸어요', { n: n });
  }
  function ksClearDone() {
    if (!ks.done.length) return;
    if (!window.confirm(T('완료 내역 {n}건을 비울까요? 매출 합계는 그대로 남아요', { n: ks.done.length }))) return;
    var list = ks.done.slice();
    var now = Date.now();
    list.forEach(function (d) { ks.dead['done:' + d.id] = now; ksDeleteDoc('done', d.id); });
    ks.done = [];
    ksSave();
    renderKs(true);
    toast('완료 내역을 비웠어요');
  }
  function ksResetSales() {
    if (!window.confirm(T('매출 합계를 0으로 되돌릴까요?'))) return;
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
      if (act === 'sub') {
        var nv = el.getAttribute('data-v') || 'make';
        /* 수정 중에 다른 화면으로 가면 수정 모드를 끝낸다 */
        if (nv !== 'make' && ks.form.editingId) ks.form = { photos: [], no: '', kdate: '', kno: '', name: '', price: '', ai: 'idle', editingId: '' };
        ks.sub = nv; ksSave(); renderKs(true); window.scrollTo({ top: 0, behavior: 'auto' }); return;
      }
      if (act === 'selall') { ksSelAll(); return; }
      if (act === 'seltoday') { ksSelToday(); return; }
      if (act === 'ck') { ksSelToggle(id); return; }
      if (act === 'bulkdone') { ksBulkDone(); return; }
      if (act === 'undo') { ksUndo(); return; }
      if (act === 'del') { ksDeleteOne(id); return; }
      if (act === 'edit') { ksStartEdit(id); return; }
      if (act === 'editcancel') { ksCancelEdit(); return; }
      if (act === 'salesmodal') { ksSalesOpen(); return; }
      if (act === 'zoom') {
        var d = null;
        ks.dispatches.forEach(function (r) { if (r.id === id) d = r; });
        if (d) ksZoom(d, Number(el.getAttribute('data-i')) || 0);
        return;
      }
      if (act === 'salesopen') { ks.sub = 'sales'; ksSave(); renderKs(true); window.scrollTo({ top: 0, behavior: 'auto' }); return; }
      if (act === 'salesback') { ks.sub = 'list'; ksSave(); renderKs(true); window.scrollTo({ top: 0, behavior: 'auto' }); return; }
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
      if (act === 'submit') { ksCreateDispatch(); return; }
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
    /* 📊 매출확인 시트 — 기간(시작일~종료일)을 바꾸면 기간 합계를 바로 다시 계산 */
    var ss = $('ksSalesSheet');
    if (ss) {
      var onRange = function (e) {
        var inp = e.target;
        if (!inp || (inp.id !== 'ksFrom' && inp.id !== 'ksTo')) return;
        if (inp.id === 'ksFrom') ks.rangeFrom = inp.value || '';
        else ks.rangeTo = inp.value || '';
        ksSave();
        var box = $('ksPeriodRes');
        if (box) box.innerHTML = ksPeriodHTML();
      };
      ss.addEventListener('change', onRange);
      ss.addEventListener('input', onRange);
    }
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
