"""🥕 드림 당근셀러 v8 — [오늘만 체크] 로컬 Playwright 검증 (390×844 · 320px · ko/th/en)

   v8 — 3번 탭 🚚 당근 출고 상단 일괄 바의 [전체 선택] 바로 옆에 [오늘만 체크] 체크박스
     · 누르면 출고 날짜(KST 오늘 MM/DD)가 오늘인 지시서만 체크 — 내일·모레·날짜 없음 건은 그대로
     · 다시 누르면 오늘 건만 해제 · 개별 체크/전체 선택과 상태 동기화(mixed) · 오늘 0건이면 disabled
     · 기존 화면·버튼은 그대로 (전체 선택 · ✅ 출고완료 · ↩️ 복구 동작 유지)

   안전: Firestore 쓰기(/Write/channel · Commit · batchWrite)를 전부 막는다 — 읽기만.
        앞뒤로 shops/dream-karrot-only · 다른 앱 데이터를 REST 로 읽어 같은지 확인한다.

   실행: LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu \
         python3 work/dream-karrot-only-pwa/_test/test_today_only_v8.py
"""
import datetime
import json
import pathlib
import re
import urllib.request
import urllib.error
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
SHOTS = ROOT / "_test" / "shots"
SHOTS.mkdir(exist_ok=True)

ORIGIN = "https://jiwoncap1516-creator.github.io/dream-karrot-only/"
MIME = {".html": "text/html; charset=utf-8", ".js": "application/javascript; charset=utf-8",
        ".png": "image/png", ".webmanifest": "application/manifest+json", ".ttf": "font/ttf"}

SRV_KEY = "AIzaSyCoZde-lypuS1SPmrItZVVDjgeOl_7FV0A"
PROJECT = "dream-karrot-shop"
SHOP = "dream-karrot-only"
DOCS = "https://firestore.googleapis.com/v1/projects/%s/databases/(default)/documents/" % PROJECT


def kst_now():
    return datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)


def kst_today():
    d = kst_now()
    return "%02d/%02d" % (d.month, d.day)


def kst_shift(days):
    d = kst_now() + datetime.timedelta(days=days)
    return "%02d/%02d" % (d.month, d.day)


def norm_date(s):
    """앱 안 ksNormDate 와 같은 규칙(앱이 아니라 '기대값'을 만들 때만 쓴다)"""
    v = str(s or "").strip()
    if not v:
        return ""
    m = (re.search(r"(\d{4})\s*[/\-.]\s*(\d{1,2})\s*[/\-.]\s*(\d{1,2})", v)
         or re.search(r"(\d{4})\s*년\s*(\d{1,2})\s*월\s*(\d{1,2})", v))
    if m:
        mm, dd = int(m.group(2)), int(m.group(3))
        return "%02d/%02d" % (mm, dd) if 1 <= mm <= 12 and 1 <= dd <= 31 else v
    m = re.search(r"(\d{1,2})\s*[/\-.월]\s*(\d{1,2})", v)
    if m:
        mm, dd = int(m.group(1)), int(m.group(2))
        return "%02d/%02d" % (mm, dd) if 1 <= mm <= 12 and 1 <= dd <= 31 else v
    m = re.fullmatch(r"(\d{4})(\d{2})(\d{2})", v)
    if m:
        return "%s/%s" % (m.group(2), m.group(3))
    m = re.fullmatch(r"(\d{1,2})(\d{2})", v)
    if m:
        mm, dd = int(m.group(1)), int(m.group(2))
        return "%02d/%02d" % (mm, dd) if 1 <= mm <= 12 and 1 <= dd <= 31 else v
    return v


def serve_local(route):
    url = route.request.url.split("?")[0]
    rel = url[len(ORIGIN):] or "index.html"
    if rel.endswith("/"):
        rel += "index.html"
    if rel == "sw.js":
        return route.fulfill(status=404, body="no sw in test")
    f = ROOT / rel
    if not f.exists() or not f.is_file():
        return route.fulfill(status=404, body="not found")
    return route.fulfill(status=200, path=str(f), content_type=MIME.get(f.suffix, "text/plain"))


WRITE_BLOCKED = []


def fs_guard(route):
    u = route.request.url
    try:
        b = route.request.post_data or ""
    except Exception:
        b = ""
    if "/Write/channel" in u or "Commit" in u or "batchWrite" in u or (b and ":commit" in u):
        WRITE_BLOCKED.append(u[:120])
        return route.abort()
    return route.continue_()


def _post(url, data):
    req = urllib.request.Request(url, data=json.dumps(data).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.load(r)


def fs_token():
    return _post("https://identitytoolkit.googleapis.com/v1/accounts:signUp?key=" + SRV_KEY,
                 {"returnSecureToken": True})["idToken"]


def fs_req(path, token):
    req = urllib.request.Request(DOCS + path, headers={"Authorization": "Bearer " + token})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        return {"__error": e.code}


def fs_list(path, token):
    out, page = [], ""
    while True:
        d = fs_req("shops/%s?pageSize=300" % path + (("&pageToken=" + page) if page else ""), token)
        out += d.get("documents", [])
        page = d.get("nextPageToken", "")
        if not page:
            break
    return out


def snapshot(token):
    snap = {}
    for col in ("items", "share", "dispatches", "done"):
        snap[col] = {d["name"].split("/")[-1]: d.get("fields", {}) for d in fs_list(SHOP + "/" + col, token)}
    for p in ("sales/main", "meta/main"):
        d = fs_req("shops/%s/%s" % (SHOP, p), token)
        snap[p] = d.get("fields", {}) if "__error" not in d else {"__error": d["__error"]}
    snap["dream/items"] = {d["name"].split("/")[-1]: d.get("fields", {}) for d in fs_list("dream/items", token)}
    return snap


PASS, FAIL, OVERFLOW = [], [], []


def chk(name, ok, extra=""):
    if ok:
        PASS.append(name)
        print("OK   " + name)
    else:
        FAIL.append(name)
        print("FAIL " + name + (" :: " + str(extra)[:400] if extra else ""))


def overflow(pg, label, w=390):
    r = pg.evaluate("""() => {
      const de = document.documentElement, vw = window.innerWidth, off = [];
      document.querySelectorAll('body *').forEach(el => {
        if (!(el instanceof HTMLElement)) return;
        if (el.closest('.sstrip')) return;
        const r = el.getBoundingClientRect();
        if (r.width === 0 || r.height === 0) return;
        if (r.right > vw + 0.5 || r.left < -0.5) off.push({cls:(el.className||el.tagName).toString().slice(0,34), l:Math.round(r.left), rr:Math.round(r.right)});
      });
      return {vw, scrollW: de.scrollWidth, bodyW: document.body.scrollWidth, off: off.slice(0,6)};
    }""")
    ok = (r["scrollW"] <= w and r["bodyW"] <= w and not r["off"])
    if not ok:
        OVERFLOW.append({"where": label, "r": r})
    chk("가로 넘침 없음 (%s · %dpx)" % (label, w), ok, r)


BAR = """() => {
  const bar = document.querySelector('#viewKship .dks-bk-top');
  if (!bar) return {no: true};
  const btns = [...bar.querySelectorAll('button.dks-all')];
  const box = b => { const r = b.getBoundingClientRect();
    return {l: Math.round(r.left), r: Math.round(r.right), t: Math.round(r.top), w: Math.round(r.width), h: Math.round(r.height)}; };
  const all = bar.querySelector('.dks-all[data-dks=selall]');
  const td = bar.querySelector('[data-dks=seltoday]');
  const cnt = bar.querySelector('.dks-bk-cnt');
  const cr = cnt ? cnt.getBoundingClientRect() : null;
  return {
    n: btns.length,
    all: all ? {label: [all.querySelector('span:last-child')].map(s => s ? s.textContent.trim() : '').join(''), aria: all.getAttribute('aria-checked'),
                dis: all.disabled, ...box(all)} : null,
    td: td ? {label: (td.querySelector('span:last-child') || {}).textContent ? td.querySelector('span:last-child').textContent.trim() : '',
              aria: td.getAttribute('aria-checked'),
              dis: td.disabled, ...box(td),
              tag: td.tagName, dks: td.getAttribute('data-dks'), role: td.getAttribute('role')} : null,
    cnt: cnt ? cnt.innerText.replace(/\\s+/g, ' ').trim() : null,
    cntCut: cnt ? (cnt.scrollWidth > cnt.clientWidth + 0) : null,
    bar: box(bar), vw: window.innerWidth
  };
}"""

SEL = """() => Object.keys(window.__dk.ks.sel || {}).sort()"""

CARDS = """() => [...document.querySelectorAll('#viewKship .dks-card')].map(c => ({
  id: c.getAttribute('data-id'), on: c.classList.contains('dks-sel') }))"""


def main():
    token = fs_token()
    before = snapshot(token)
    print("라이브 dispatches:", list(before["dispatches"].keys()))

    console_errors, page_errors = [], []

    def make_ctx(b, w=390):
        c = b.new_context(viewport={"width": w, "height": 844}, device_scale_factor=2,
                          is_mobile=True, has_touch=True, locale="ko-KR", timezone_id="Asia/Seoul",
                          service_workers="block", accept_downloads=True)
        c.route(ORIGIN + "**", serve_local)
        c.route("https://firestore.googleapis.com/**", fs_guard)
        return c

    today_k = kst_today()
    tmw_k = kst_shift(1)
    print("KST 오늘:", today_k, "· 내일:", tmw_k)

    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = make_ctx(b)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: page_errors.append(str(e)))
        pg.on("console", lambda m: console_errors.append(m.text) if (m.type == "error") else None)
        pg.on("dialog", lambda d: d.accept())
        pg.goto(ORIGIN, wait_until="domcontentloaded")
        pg.wait_for_function("window.__dk && window.__dk.sync.mode === 'live'", timeout=40000)
        pg.wait_for_timeout(800)
        pg.click(".tabs button[data-tab=kship]")
        pg.wait_for_selector("#viewKship .dks-bulk")
        pg.wait_for_function("window.__dk.ks.loaded === true", timeout=25000)
        pg.wait_for_timeout(1500)

        # ── 0. 오늘·내일·날짜없음 지시서를 심는다 (이 폰 메모리에만 · 서버로 안 올라감) ──
        #    pushedAt 을 지금 시각으로 적어 두면 클라우드 스냅샷이 와도 이 폰 기록을 지우지 않는다
        seed = pg.evaluate("""(o) => {
          const ks = window.__dk.ks;
          ks.sel = {};
          const mk = (id, no, name, price, kno, kdate) => ({ id, no, img: '', img2: '', src: '', name, price,
            kno, kdate, itemId: '', createdAt: Date.now() + Math.random(), updatedAt: Date.now() });
          ks.dispatches = ks.dispatches.filter(d => String(d.id).indexOf('x_') !== 0);
          ks.dispatches.push(mk('x_t1', 'A101', '오늘 패딩', 45000, '당근 604D', o.today));
          ks.dispatches.push(mk('x_t2', 'A102', '오늘 니트', 32000, '당근 152동', o.today));
          ks.dispatches.push(mk('x_m1', 'A103', '내일 자켓', 21000, '당근 777동', o.tomorrow));
          ks.dispatches.push(mk('x_n1', 'A104', '날짜 없는 셔츠', 15000, '당근 888동', ''));
          ['x_t1', 'x_t2', 'x_m1', 'x_n1'].forEach(id => { ks.pushedAt[id] = Date.now(); });
          window.__dk.renderKs(true);
          return ks.dispatches.map(d => ({ id: d.id, kdate: d.kdate }));
        }""", {"today": today_k, "tomorrow": tmw_k})
        pg.wait_for_timeout(300)
        all_recs = pg.evaluate("() => window.__dk.ks.dispatches.map(d => ({id:d.id, kdate:d.kdate}))")
        exp_today = sorted(d["id"] for d in all_recs if norm_date(d["kdate"]) == today_k)
        other_ids = sorted(d["id"] for d in all_recs if norm_date(d["kdate"]) != today_k)
        chk("오늘 건 %d개(심은 2개 포함) · 다른 날짜 %d개" % (len(exp_today), len(other_ids)),
            len([d for d in all_recs if d["id"] in ("x_t1", "x_t2")]) == 2 and "x_m1" in other_ids)

        # ── 1. 버튼 모양 — 전체 선택 바로 옆, 같은 줄, 같은 높이 ────────
        bar = pg.evaluate(BAR)
        chk("[오늘만 체크] 버튼이 일괄 바에 있다", bool(bar.get("td")), bar.get("td"))
        chk("라벨 '오늘만 체크' · 체크박스 역할(role=checkbox) · data-dks=seltoday",
            bar["td"] and bar["td"]["label"] == "오늘만 체크" and bar["td"]["role"] == "checkbox" and
            bar["td"]["dks"] == "seltoday", bar.get("td"))
        chk("[전체 선택] 바로 옆 · 같은 줄 (위치 차이 2px 이내 · 간격 12px 이내)",
            bar["td"] and abs(bar["td"]["t"] - bar["all"]["t"]) <= 2 and
            0 < (bar["td"]["l"] - bar["all"]["r"]) <= 12, (bar.get("all"), bar.get("td")))
        chk("[전체 선택]과 같은 높이 · 같은 모양(체크박스 칸 포함)",
            bar["td"] and bar["td"]["h"] == bar["all"]["h"] and
            pg.evaluate("() => { const b = document.querySelector('#viewKship .dks-seltoday'); const b0 = document.querySelector('#viewKship [data-dks=selall]');"
                        "  const a = b && b.querySelector('.bx'), a0 = b0 && b0.querySelector('.bx');"
                        "  return !!a && !!a0 && Math.round(a.getBoundingClientRect().width) === Math.round(a0.getBoundingClientRect().width); }"))
        chk("처음엔 아무것도 선택 안 됨 · 오늘만 체크는 켜 둘 수 있는 상태(disabled 아님)",
            pg.evaluate(SEL) == [] and bar["td"]["aria"] == "false" and bar["td"]["dis"] is False, bar.get("td"))

        # ── 2. 오늘만 체크 → 오늘 건만 · 내일/날짜없음 건 그대로 ─────────
        pg.click("#viewKship [data-dks=seltoday]")
        pg.wait_for_timeout(250)
        sel = pg.evaluate(SEL)
        bar = pg.evaluate(BAR)
        chk("오늘만 체크 → 오늘 건만 체크 (오늘 %d개)" % len(exp_today), sel == exp_today, (sel, exp_today))
        chk("내일 건·날짜 없음 건은 체크 안 됨", all(i not in sel for i in other_ids), (sel, other_ids))
        chk("오늘만 체크 표시 ✓ (aria-checked true)", bar["td"]["aria"] == "true", bar["td"])
        chk("오늘 건이 전체가 아니면 [전체 선택]은 반쯤(mixed)",
            bar["all"]["aria"] == ("true" if len(exp_today) == len(all_recs) else "mixed"), bar["all"])
        chk("선택 N건 = 오늘 건수 · ✅ 출고완료 (N건) 라벨도 같은 수",
            bar["cnt"] == "선택 %d건" % len(exp_today) and
            ("%d건" % len(exp_today)) in pg.evaluate("document.querySelector('#viewKship .dks-bk-done').textContent"),
            bar["cnt"])
        cards = pg.evaluate(CARDS)
        chk("카드 테두리도 오늘 건만 켜짐",
            all(c["on"] == (c["id"] in exp_today) for c in cards), cards)
        pg.screenshot(path=str(SHOTS / "v8_today_only_390.png"), full_page=True)
        overflow(pg, "오늘만 체크 선택(390)")

        # ── 3. 다시 누르면 오늘 건만 해제 ───────────────────────────────
        pg.click("#viewKship [data-dks=seltoday]")
        pg.wait_for_timeout(250)
        chk("오늘만 체크 한 번 더 → 오늘 건만 해제 (선택 0건)",
            pg.evaluate(SEL) == [] and pg.evaluate(BAR)["td"]["aria"] == "false",
            (pg.evaluate(SEL), pg.evaluate(BAR)["td"]))

        # ── 4. 내일 건 보존 — 개별 체크한 내일 건은 오늘만 체크가 건드리지 않는다 ──
        pg.click("#viewKship .dks-card[data-id=x_m1] [data-dks=ck]")
        pg.wait_for_timeout(200)
        chk("내일 건을 개별 체크 (선택 1건)", pg.evaluate(SEL) == ["x_m1"], pg.evaluate(SEL))
        pg.click("#viewKship [data-dks=seltoday]")
        pg.wait_for_timeout(250)
        chk("오늘만 체크 → 오늘 건 추가 + 내일 건 그대로",
            pg.evaluate(SEL) == sorted(["x_m1"] + exp_today), (pg.evaluate(SEL), exp_today))
        pg.click("#viewKship [data-dks=seltoday]")
        pg.wait_for_timeout(250)
        chk("오늘만 체크 다시 → 오늘 건만 빠지고 내일 건은 그대로 남음",
            pg.evaluate(SEL) == ["x_m1"], pg.evaluate(SEL))
        chk("내일 건 카드 테두리는 그대로", 
            [c for c in pg.evaluate(CARDS) if c["id"] == "x_m1"][0]["on"] is True)

        # ── 5. 부분 선택 → mixed → 누르면 전부 ──────────────────────────
        pg.click("#viewKship .dks-card[data-id=x_m1] [data-dks=ck]")
        pg.wait_for_timeout(150)
        pg.click("#viewKship .dks-card[data-id=%s] [data-dks=ck]" % exp_today[0])
        pg.wait_for_timeout(200)
        chk("오늘 건 하나만 체크 → 오늘만 체크는 반쯤(mixed)", pg.evaluate(BAR)["td"]["aria"] == "mixed",
            pg.evaluate(BAR)["td"])
        pg.click("#viewKship [data-dks=seltoday]")
        pg.wait_for_timeout(250)
        chk("그 상태에서 누르면 오늘 건 전부 체크 (aria true · 선택 %d건)" % len(exp_today),
            pg.evaluate(SEL) == exp_today and pg.evaluate(BAR)["td"]["aria"] == "true", pg.evaluate(SEL))

        # ── 6. 전체 선택과 동기화 ─────────────────────────────────────
        pg.click("#viewKship [data-dks=selall]")
        pg.wait_for_timeout(250)
        chk("전체 선택 → 다 체크되면 오늘만 체크도 ✓",
            pg.evaluate(SEL) == sorted(d["id"] for d in all_recs) and pg.evaluate(BAR)["td"]["aria"] == "true",
            (len(pg.evaluate(SEL)), pg.evaluate(BAR)["td"]))
        pg.click("#viewKship [data-dks=selall]")
        pg.wait_for_timeout(250)
        chk("전체 선택 한 번 더 → 전체 해제 · 오늘만 체크도 빈칸", 
            pg.evaluate(SEL) == [] and pg.evaluate(BAR)["td"]["aria"] == "false")

        # ── 6b. 기존 일괄 동작 그대로 — 오늘만 체크로 고른 오늘 건만 출고완료 · ↩️ 복구 ──
        done_before = pg.evaluate("() => window.__dk.ks.done.length")
        n_before = pg.evaluate("() => window.__dk.ks.dispatches.length")
        pg.click("#viewKship [data-dks=seltoday]")
        pg.wait_for_timeout(250)
        pg.click("#viewKship .dks-bk-done")
        pg.wait_for_timeout(500)
        left = sorted(d["id"] for d in pg.evaluate("() => window.__dk.ks.dispatches.map(d => ({id: d.id}))"))
        chk("✅ 출고완료 — 체크한 오늘 건만 빠지고 내일·날짜없음 건은 목록에 남음",
            left == other_ids and pg.evaluate("() => window.__dk.ks.done.length") == done_before + len(exp_today),
            (left, other_ids))
        chk("출고완료 후 선택 0건 · 오늘만 체크는 오늘 건이 없어 잠금",
            pg.evaluate(SEL) == [] and pg.evaluate(BAR)["td"]["dis"] is True, pg.evaluate(BAR)["td"])
        pg.click("#viewKship .dks-bk-undo")
        pg.wait_for_timeout(600)
        back = sorted(d["id"] for d in pg.evaluate("() => window.__dk.ks.dispatches.map(d => ({id: d.id}))"))
        chk("↩️ 복구 — 오늘 건이 원래대로 돌아옴 (전체 %d건)" % n_before,
            len(back) == n_before and all(i in back for i in exp_today) and
            pg.evaluate("() => window.__dk.ks.done.length") == done_before, (back, n_before))
        pg.click("#viewKship [data-dks=selall]")
        pg.wait_for_timeout(150)
        pg.click("#viewKship [data-dks=selall]")
        pg.wait_for_timeout(200)

        # ── 7. 오늘 0건일 때 안전 처리 ─────────────────────────────────
        kept = pg.evaluate("""(tmw) => {
          const ks = window.__dk.ks;
          window.__dk.__bak = ks.dispatches.map(d => Object.assign({}, d));
          ks.dispatches = ks.dispatches.map(d => Object.assign({}, d, { kdate: tmw }));
          ks.sel = {}; ks.sel[ks.dispatches[0].id] = true;
          window.__dk.renderKs(true);
          return { n: ks.dispatches.length, sel: Object.keys(ks.sel) };
        }""", tmw_k)
        pg.wait_for_timeout(250)
        bar = pg.evaluate(BAR)
        chk("오늘 건 0건이면 [오늘만 체크]는 잠금(disabled) · 표시 빈칸",
            bar["td"]["dis"] is True and bar["td"]["aria"] == "false", bar["td"])
        before_sel = pg.evaluate(SEL)
        pg.evaluate("() => { const b = document.querySelector('#viewKship [data-dks=seltoday]'); if (b) b.click(); }")
        pg.wait_for_timeout(250)
        chk("오늘 0건에서 눌러도 아무것도 안 바뀜 (기존 선택 보존)",
            pg.evaluate(SEL) == before_sel, (before_sel, pg.evaluate(SEL)))
        pg.evaluate("""() => { const ks = window.__dk.ks; ks.dispatches = window.__dk.__bak; ks.sel = {}; window.__dk.renderKs(true); }""")
        pg.wait_for_timeout(250)
        chk("복원 후 원래대로 (오늘만 체크 다시 켤 수 있음)",
            pg.evaluate(BAR)["td"]["dis"] is False and pg.evaluate(SEL) == [])

        # ── 8. 3개국어 ────────────────────────────────────────────────
        pg.click("#viewKship [data-dks=seltoday]")
        pg.wait_for_timeout(200)
        pg.click("[data-lang=th]")
        pg.wait_for_timeout(400)
        th = pg.evaluate(BAR)
        chk("태국어 라벨 'เลือกเฉพาะวันนี้'", th["td"] and th["td"]["label"] == "เลือกเฉพาะวันนี้", th.get("td"))
        pg.screenshot(path=str(SHOTS / "v8_today_only_390_th.png"), full_page=True)
        overflow(pg, "오늘만 체크 태국어", 390)
        pg.click("[data-lang=en]")
        pg.wait_for_timeout(400)
        en = pg.evaluate(BAR)
        chk("영어 라벨 'Today only'", en["td"] and en["td"]["label"] == "Today only", en.get("td"))
        overflow(pg, "오늘만 체크 영어", 390)
        pg.click("[data-lang=ko]")
        pg.wait_for_timeout(400)
        chk("한국어로 돌아오면 '오늘만 체크'", pg.evaluate(BAR)["td"]["label"] == "오늘만 체크")

        # ── 9. 320px ─────────────────────────────────────────────────
        pg.set_viewport_size({"width": 320, "height": 844})
        pg.wait_for_timeout(400)
        bar = pg.evaluate(BAR)
        chk("320px — 두 버튼이 한 줄에 그대로 (줄바꿈 없음 · 높이 같음)",
            bar["td"]["h"] == bar["all"]["h"] and bar["td"]["l"] > bar["all"]["r"] and
            bar["td"]["r"] <= bar["bar"]["r"], bar)
        chk("320px — '선택 N건'이 잘리지 않음", bar["cntCut"] is False, (bar["cnt"], bar["cntCut"]))
        pg.screenshot(path=str(SHOTS / "v8_today_only_320.png"), full_page=True)
        overflow(pg, "오늘만 체크(320)", 320)
        pg.set_viewport_size({"width": 390, "height": 844})
        pg.wait_for_timeout(300)

        # ── 10. 앱 에러 0 ────────────────────────────────────────────
        # 콘솔 에러 — 앱 JS 오류 0. 'Failed to load resource: net::ERR_FAILED' 는 테스트가 일부러 막은
        # Firestore 쓰기 채널(/Write/channel) 요청이 브라우저 기록에 남은 것이라 앱 오류가 아니다.
        net_blocked = [m for m in console_errors if "Failed to load resource" in m and "net::ERR_FAILED" in m]
        js_errors = [m for m in console_errors if m not in net_blocked]
        chk("콘솔 에러 0 (앱 JS 오류)", not js_errors, js_errors[:3])
        chk("콘솔의 네트워크 실패는 막은 Firestore 쓰기 채널뿐 (%d건 / 막은 요청 %d건)"
            % (len(net_blocked), len(WRITE_BLOCKED)),
            len(net_blocked) <= len(WRITE_BLOCKED) and len(WRITE_BLOCKED) > 0, (len(net_blocked), len(WRITE_BLOCKED)))
        chk("페이지 에러 0", not page_errors, page_errors[:3])

        # 정리 — 심은 지시서 제거 (이 폰 메모리만 · 서버는 애초에 안 건드림)
        pg.evaluate("""() => {
          const ks = window.__dk.ks;
          ks.dispatches = ks.dispatches.filter(d => String(d.id).indexOf('x_') !== 0);
          ks.sel = {};
          window.__dk.renderKs(true);
        }""")
        pg.wait_for_timeout(200)
        ctx.close()
        b.close()

    after = snapshot(token)
    chk("운영 dispatches 무변경", before["dispatches"] == after["dispatches"],
        (list(before["dispatches"]), list(after["dispatches"])))
    chk("운영 done / items / share 무변경",
        before["done"] == after["done"] and before["items"] == after["items"] and before["share"] == after["share"])
    chk("운영 매출 / meta / 다른 앱(dream) 무변경",
        before["sales/main"] == after["sales/main"] and before["meta/main"] == after["meta/main"] and
        before["dream/items"] == after["dream/items"])
    print("차단한 Firestore 쓰기 요청:", len(WRITE_BLOCKED))

    print("\n=== RESULT ===")
    print("PASS", len(PASS), "FAIL", len(FAIL), "OVERFLOW", len(OVERFLOW))
    if FAIL:
        print("FAILED:", FAIL)
    if OVERFLOW:
        print("OVERFLOW:", json.dumps(OVERFLOW, ensure_ascii=False)[:1200])


if __name__ == "__main__":
    main()
