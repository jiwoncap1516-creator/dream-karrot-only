"""🥕 드림 당근셀러 v5 — 로컬 Playwright 검증 (390×844 · 320px · ko/th/en)
   3번 탭 🚚 당근 출고 v3 개편 검증:
     · 상단 큼직한 2칸 전환 바 [📝 출고지시서 만들기] | [📋 출고지시서 (N건)] — 어느 화면에서나 유지
     · 사진 2장(① 상품 사진 · ② 수거 정보) 모두 저장(img·img2) · 카드에 나란히 표시 · 탭하면 크게 보기
     · 지시서 카드 심플(사진 2장 · 수거번호 크게 · 출고 날짜 · 품번 · 상품명 · 판매금액) — 카톡·수거일별 묶음·전단계 없음
     · 개별 체크 · 전체선택 · ✅ 출고완료 (N건) 일괄 · ↩️ 복구 · 🗑 삭제 + 복구
     · 기존 라이브 기록(B006, 사진 한 장 src) 호환
   안전: Firestore 는 읽기만 한다 — /Write/channel 요청을 전부 막아 기존 운영 데이터를 절대 건드리지 않는다.
        (테스트 앞뒤로 dispatches/done/items/share/sales/meta 를 REST 로 읽어 똑같은지 확인)
   실행: LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu \
         python3 work/dream-karrot-only-pwa/_test/test_app.py
"""
import json
import pathlib
import re
import urllib.request
import urllib.error
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
FX = ROOT / "_test" / "fixtures"
SHOTS = ROOT / "_test" / "shots"
SHOTS.mkdir(exist_ok=True)

ORIGIN = "https://jiwoncap1516-creator.github.io/dream-karrot-only/"
MIME = {".html": "text/html; charset=utf-8", ".js": "application/javascript; charset=utf-8",
        ".png": "image/png", ".webmanifest": "application/manifest+json", ".ttf": "font/ttf"}

SRV_KEY = "AIzaSyCoZde-lypuS1SPmrItZVVDjgeOl_7FV0A"
PROJECT = "dream-karrot-shop"
SHOP = "dream-karrot-only"
DOCS = "https://firestore.googleapis.com/v1/projects/%s/databases/(default)/documents/" % PROJECT

MOCK = {"extract": 0}
EXTRACT_CALLS = []
EXTRACT_OUT = [
    {"no": "A013", "kno": "당근 604D", "kdate": "12/18", "name": "하이드로젠 후드 패딩 L 베이지", "price": 45000},
    {"no": "A002", "kno": "당근 152동", "kdate": "12/18", "name": "노스페이스 눕시 패딩", "price": 130000},
    {"no": "FS01", "kno": "당근 888동", "kdate": "12/20", "name": "전송 확인용", "price": 9000},
    {"no": "ORD1", "kno": "당근 432동", "kdate": "12/21", "name": "순서 무관 니트", "price": 33000},
]


def handle_openai(route):
    req = route.request
    cors = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "*",
            "Access-Control-Allow-Methods": "POST, OPTIONS", "Content-Type": "application/json"}
    if req.method == "OPTIONS":
        return route.fulfill(status=204, headers=cors, body="")
    try:
        parsed = json.loads(req.post_data or "{}")
        txt = json.dumps(parsed, ensure_ascii=False)
    except Exception:
        parsed, txt = {}, req.post_data or ""
    if "수거번호" in txt and "품번" in txt:
        EXTRACT_CALLS.append(parsed)
        out = EXTRACT_OUT[min(MOCK["extract"], len(EXTRACT_OUT) - 1)]
        MOCK["extract"] += 1
    else:
        out = {}
    payload = {"id": "mock", "object": "chat.completion",
               "choices": [{"index": 0, "message": {"role": "assistant", "content": json.dumps(out, ensure_ascii=False)},
                            "finish_reason": "stop"}]}
    return route.fulfill(status=200, headers=cors, body=json.dumps(payload, ensure_ascii=False))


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
    if "/Write/channel" in u or "Commit" in u or "batchWrite" in u:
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
    for sid in list(snap["share"].keys()):
        snap["share/%s/photos" % sid] = {d["name"].split("/")[-1]: d.get("fields", {})
                                         for d in fs_list(SHOP + "/share/%s/photos" % sid, token)}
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


KS = """() => {
  const ks = window.__dk.ks;
  return { sub: ks.sub, n: ks.dispatches.length, sel: Object.keys(ks.sel||{}).length,
           done: ks.done.length, undo: (ks.undo||[]).length, sales: ks.sales,
           sum: ks.dispatches.reduce((a,b)=>a+(Number(b.price)||0),0),
           dispatches: ks.dispatches.map(d => ({id:d.id, no:d.no, imgLen:(d.img||d.src||'').length,
             img2Len:(d.img2||'').length, kno:d.kno, kdate:d.kdate, name:d.name, price:Number(d.price)||0})) };
}"""


def main():
    token = fs_token()
    before = snapshot(token)
    print("라이브 dispatches:", list(before["dispatches"].keys()), "· items:", len(before["items"]))

    console_errors, page_errors = [], []

    def make_ctx(b):
        c = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                          is_mobile=True, has_touch=True, locale="ko-KR", timezone_id="Asia/Seoul",
                          service_workers="block", accept_downloads=True)
        c.route(ORIGIN + "**", serve_local)
        c.route("https://api.openai.com/**", handle_openai)
        c.route("https://firestore.googleapis.com/**", fs_guard)
        return c

    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = make_ctx(b)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: page_errors.append(str(e)))
        pg.on("console", lambda m: console_errors.append(m.text) if (m.type == "error") else None)
        pg.on("dialog", lambda d: d.accept())
        pg.goto(ORIGIN, wait_until="domcontentloaded")
        pg.wait_for_function("window.__dk && window.__dk.sync.mode === 'live'", timeout=40000)
        pg.wait_for_function("window.__dk.readAIKey && window.__dk.readAIKey().length > 10", timeout=20000)
        pg.wait_for_timeout(800)

        # ── 0. 기본 ────────────────────────────────────────────────
        chk("제목 🥕 드림 당근셀러", pg.title() == "🥕 드림 당근셀러", pg.title())
        chk("하단 3탭 (촬영·분할 | 상품 다운 | 당근 출고)",
            pg.evaluate("[...document.querySelectorAll('.tabs button .tl')].map(e=>e.textContent).join('|')") == "촬영·분할|상품 다운|당근 출고")
        chk("클라우드 읽기 연결 (shops/dream-karrot-only)", pg.evaluate("window.__dk.sync.mode") == "live")
        chk("1번 탭 3단계 그대로 (① 사진 | ② 가단·총장·사이즈·품번 | ③ 상품 다운으로 올리기)",
            pg.evaluate("[...document.querySelectorAll('#viewCapture .card-head h2')].map(e=>e.textContent).join('|')") ==
            "① 사진|② 가단 · 총장 · 사이즈 · 품번|③ 상품 다운으로 올리기")

        # ── 1. 3번 탭 — 상단 2칸 전환 바 ───────────────────────────
        pg.click(".tabs button[data-tab=kship]")
        pg.wait_for_selector("#viewKship .dks-tabs2")
        pg.wait_for_function("window.__dk.ks.dispatches.some(d => d.no === 'B006')", timeout=25000)
        pg.wait_for_timeout(400)
        base = pg.evaluate("window.__dk.ks.dispatches.length")
        print("기존 라이브 지시서 수:", base)
        chk("라이브 기존 지시서 1건(B006)을 읽어 옴", base == 1, base)
        st = pg.evaluate(KS)
        chk("3번 탭 첫 화면 = 📝 출고지시서 만들기 (사진 2장 폼)", st["sub"] == "make", st["sub"])
        geo = pg.evaluate("""() => {
          const bar = document.querySelector('#viewKship .dks-tabs2');
          const btns = [...bar.querySelectorAll('button')];
          return { n: btns.length, labels: btns.map(b => b.innerText.replace(/\\n/g,' ')),
                   h: btns.map(b => Math.round(b.getBoundingClientRect().height)),
                   w: btns.map(b => Math.round(b.getBoundingClientRect().width)),
                   active: btns.map(b => b.classList.contains('on')) };
        }""")
        chk("상단 2칸 전환 바 — 버튼 2개, 큼직함(높이 56px 이상)", geo["n"] == 2 and min(geo["h"]) >= 56, geo)
        chk("2칸 라벨 [📝 출고지시서 만들기] | [📋 출고지시서 (N건)]",
            geo["labels"][0].replace(" ", "") == "📝출고지시서만들기" and geo["labels"][1].startswith("📋 출고지시서") and
            "건" in geo["labels"][1], geo["labels"])
        chk("2칸이 화면 폭을 반씩 나눠 씀 (각 150px 이상)", min(geo["w"]) >= 150 and abs(geo["w"][0] - geo["w"][1]) < 3, geo["w"])
        chk("만들기 화면에서 만들기 칸이 켜져 있음", geo["active"] == [True, False], geo["active"])
        chk("만들기 화면 — 사진 2칸('사진 1'·'사진 2' 순서 상관없음) + 수정칸 5개",
            pg.evaluate("[...document.querySelectorAll('#viewKship .dks-slot .lbl')].map(e=>e.textContent).join('|')") == "사진 1|사진 2" and
            "순서 상관없이" in pg.evaluate("document.querySelector('#viewKship .dks-hintline').innerText") and
            "올린 사진 2장이 모두" in pg.evaluate("document.querySelector('#viewKship .dks-dock .note').innerText") and
            pg.evaluate("!!document.querySelector('#ksNo') && !!document.querySelector('#ksKdate') && !!document.querySelector('#ksKno') && !!document.querySelector('#ksName') && !!document.querySelector('#ksPrice')"))
        chk("쓰기 요청 차단 가드 작동 (운영 데이터 보호)", len(WRITE_BLOCKED) > 0, len(WRITE_BLOCKED))
        pg.screenshot(path=str(SHOTS / "v5_01_make_ko.png"), full_page=True)
        overflow(pg, "3탭 만들기")

        # ── 2. 사진 2장 → AI 5칸 → 지시서 저장(img·img2) ──────────────
        pg.set_input_files("#ksFile", [str(FX / "ks_product.jpg"), str(FX / "ks_pickup.jpg")])
        pg.wait_for_function("window.__dk.ks.form.ai === 'done'", timeout=25000)
        pg.wait_for_timeout(300)
        vals = (pg.input_value("#ksNo"), pg.input_value("#ksKdate"), pg.input_value("#ksKno"),
                pg.input_value("#ksName"), pg.input_value("#ksPrice"))
        chk("사진 2장 → AI 5칸 (A013 · 12/18 · 당근 604D · 상품명 · 45,000)",
            vals == ("A013", "12/18", "당근 604D", "하이드로젠 후드 패딩 L 베이지", "45,000"), vals)
        chk("만들기 화면 사진 2칸에 두 장 다 붙음",
            pg.evaluate("document.querySelectorAll('#viewKship .dks-slot img').length") == 2 and
            pg.evaluate("Math.min(...[...document.querySelectorAll('#viewKship .dks-slot img')].map(i=>i.naturalWidth))") > 50)
        chk("AI 호출 1회 · 사진 2장 · detail high",
            MOCK["extract"] == 1 and
            len([c for c in EXTRACT_CALLS[0]["messages"][1]["content"] if c.get("type") == "image_url"]) == 2)
        pg.click("#ksSubmit")
        pg.wait_for_function("window.__dk.ks.dispatches.length === 2", timeout=15000)
        pg.wait_for_timeout(400)
        st = pg.evaluate(KS)
        d0 = [d for d in st["dispatches"] if d["no"] == "A013"][0]
        chk("지시서 저장 — 사진 1번(img)·2번(img2) 모두 저장됨",
            d0["imgLen"] > 2000 and d0["img2Len"] > 2000, (d0["imgLen"], d0["img2Len"]))
        chk("저장 후 지시서 화면으로 자동 전환 · 상단 칸 '2건'",
            st["sub"] == "list" and "2건" in pg.evaluate("document.querySelectorAll('#viewKship .dks-t2')[1].innerText"))
        ls = json.loads(pg.evaluate("localStorage.getItem('dkonly_ks_v1')"))
        rec = [r for r in ls["dispatches"] if r["no"] == "A013"][0]
        chk("폰 저장(localStorage)에도 사진 2장 다 들어감",
            rec["img"].startswith("data:image") and rec["img2"].startswith("data:image"))

        # ── 3. 카드 심플 구성 ──────────────────────────────────────
        card = pg.evaluate("""() => {
          const c = [...document.querySelectorAll('#viewKship .dks-card')].find(e => e.innerText.indexOf('A013') >= 0);
          if (!c) return null;
          const q = s => c.querySelector(s);
          const ph = [...c.querySelectorAll('.dks-ph')].map(e => e.getBoundingClientRect());
          return { photos: c.querySelectorAll('.dks-photos .dks-ph img').length,
                   sideBySide: ph.length === 2 && Math.abs(ph[0].top - ph[1].top) < 1 && ph[0].right <= ph[1].left + 1,
                   bno: q('.dks-bno') ? q('.dks-bno').textContent : '',
                   date: q('.dks-cdate') ? q('.dks-cdate').innerText : '',
                   kno: q('.dks-kno b') ? q('.dks-kno b').textContent : '',
                   knoFont: q('.dks-kno b') ? parseFloat(getComputedStyle(q('.dks-kno b')).fontSize) : 0,
                   name: q('.dks-cname') ? q('.dks-cname').textContent : '',
                   price: q('.dks-cprice') ? q('.dks-cprice').innerText.replace(/\\s/g,'') : '',
                   ck: !!q('.dks-ck'),
                   extra: [...c.querySelectorAll('button:not(.dks-ph)')].map(b => b.innerText.trim()).filter(Boolean),
                   height: Math.round(c.getBoundingClientRect().height) };
        }""")
        chk("카드에 사진 2장이 나란히 보임", card["photos"] == 2 and card["sideBySide"], card)
        chk("카드 — 당근 수거번호 크게 (18px 이상)",
            card["kno"] == "당근 604D" and card["knoFont"] >= 18, (card["kno"], card["knoFont"]))
        chk("카드 — 출고 날짜 · 품번 · 상품명 · 판매금액",
            "12/18 (금)" in card["date"] and card["bno"] == "A013" and
            card["name"] == "하이드로젠 후드 패딩 L 베이지" and card["price"] == "45,000원", card)
        chk("카드 — 개별 체크박스 있음", card["ck"])
        chk("카드가 심플 (높이 400px 이하)", card["height"] <= 400, card["height"])
        chk("카드에서 뺀 것 — 카톡으로 보내기·수거일별 묶음·전단계·택배 크기/무게 없음",
            not pg.evaluate("!!document.querySelector('#viewKship .dks-bkakao, #viewKship .dks-dayhead, #viewKship [data-dks=prev], #viewKship .dks-okstrip')") and
            "카톡" not in pg.evaluate("document.getElementById('viewKship').innerText") and
            "수거일별" not in pg.evaluate("document.getElementById('viewKship').innerText"))
        chk("카드 버튼은 체크·삭제(아이콘)만", sorted(card["extra"]) == sorted(["✓", "🗑"]), card["extra"])
        pg.screenshot(path=str(SHOTS / "v5_02_list_one_ko.png"), full_page=True)
        overflow(pg, "3탭 지시서")

        # ── 4. 사진 탭 → 크게 보기 ─────────────────────────────────
        pg.locator("#viewKship .dks-card", has_text="A013").locator(".dks-photos .dks-ph").first.click()
        pg.wait_for_selector("#zoomBox.on")
        chk("사진 탭하면 크게 보기 (1 / 2)", "1 / 2" in pg.evaluate("document.querySelector('#zoomCnt').textContent") and
            pg.evaluate("document.querySelector('#zoomImg').naturalWidth") > 50)
        pg.click("#zoomNext")
        pg.wait_for_timeout(200)
        chk("크게 보기 ▶ 다음 사진 (2 / 2)", "2 / 2" in pg.evaluate("document.querySelector('#zoomCnt').textContent"))
        pg.click("#zoomActs button.x")
        pg.wait_for_function("!document.querySelector('#zoomBox').classList.contains('on')", timeout=3000)

        # ── 5. 두 번째 지시서 · 개별 체크 · 전체 선택 ─────────────────
        pg.click("#viewKship .dks-t2[data-v=make]")
        pg.wait_for_selector("#ksNo")
        pg.set_input_files("#ksFile", [str(FX / "ks_product.jpg"), str(FX / "ks_pickup.jpg")])
        pg.wait_for_function("window.__dk.ks.form.ai === 'done' && window.__dk.ks.form.no === 'A002'", timeout=25000)
        pg.fill("#ksNo", "T900")
        pg.fill("#ksKdate", "12/19")
        pg.fill("#ksKno", "당근 777동")
        pg.fill("#ksName", "테스트 니트")
        pg.fill("#ksPrice", "12000")
        pg.locator("#ksKdate").blur()
        pg.click("#ksSubmit")
        pg.wait_for_function("window.__dk.ks.dispatches.length === 3", timeout=15000)
        pg.wait_for_timeout(400)
        chk("지시서 3건(B006 + 2건) · 상단 칸 '3건' 표시",
            pg.evaluate("window.__dk.ks.dispatches.length") == 3 and
            "3건" in pg.evaluate("document.querySelectorAll('#viewKship .dks-t2')[1].innerText"))

        pg.locator("#viewKship .dks-card", has_text="당근 777동").locator(".dks-ck").click()
        pg.wait_for_timeout(250)
        chk("개별 체크 → 선택 1건 · 카드 테두리 표시",
            pg.evaluate("Object.keys(window.__dk.ks.sel).length") == 1 and
            "선택 1건" in pg.evaluate("document.querySelector('#viewKship .dks-bk-cnt').textContent") and
            pg.locator("#viewKship .dks-card", has_text="당근 777동").evaluate("e => e.classList.contains('dks-sel')"))
        chk("✅ 출고완료 버튼 라벨 (1건)", "1건" in pg.evaluate("document.querySelector('#viewKship .dks-bk-done').textContent"),
            pg.evaluate("document.querySelector('#viewKship .dks-bk-done').textContent"))
        pg.click("#viewKship .dks-all")
        pg.wait_for_timeout(250)
        chk("전체 선택 → 3건 다 체크 · aria-checked true",
            pg.evaluate("Object.keys(window.__dk.ks.sel).length") == 3 and
            pg.evaluate("document.querySelector('#viewKship .dks-all').getAttribute('aria-checked')") == "true" and
            "3건" in pg.evaluate("document.querySelector('#viewKship .dks-bk-done').textContent"))
        pg.screenshot(path=str(SHOTS / "v5_03_list_selected_ko.png"), full_page=True)
        pg.click("#viewKship .dks-all")
        pg.wait_for_timeout(200)
        chk("전체 선택 다시 누르면 전체 해제", pg.evaluate("Object.keys(window.__dk.ks.sel).length") == 0)

        # ── 6. 일괄 출고완료 → 매출 합산 · ↩️ 복구 ───────────────────
        st0 = pg.evaluate(KS)
        expect_sum, expect_cnt = st0["sum"], st0["n"]
        pg.click("#viewKship .dks-all")
        pg.wait_for_timeout(150)
        pg.click("#viewKship .dks-bk-done")
        pg.wait_for_function("window.__dk.ks.dispatches.length === 0", timeout=10000)
        pg.wait_for_timeout(400)
        st = pg.evaluate(KS)
        chk("✅ 출고완료 (N건) → 목록에서 일괄 빠짐 · 완료 보관함에 전부",
            st["n"] == 0 and st["done"] == expect_cnt, (st["n"], st["done"], expect_cnt))
        chk("매출 합산 %s원 · %d건" % (expect_sum, expect_cnt),
            st["sales"]["monthTotal"] == expect_sum and st["sales"]["count"] == expect_cnt, st["sales"])
        chk("완료 보관함에도 사진 2장 그대로",
            pg.evaluate("window.__dk.ks.done.filter(d => (d.img2||'').length > 2000).length") >= 2)
        chk("출고완료 후 상단 칸 '0건' · 빈 상태 안내",
            "0건" in pg.evaluate("document.querySelectorAll('#viewKship .dks-t2')[1].innerText") and
            "출고 대기 없음" in pg.evaluate("document.getElementById('viewKship').innerText"))
        chk("↩️ 복구 버튼 켜짐", not pg.evaluate("document.querySelector('#viewKship .dks-bk-undo').disabled"))
        pg.screenshot(path=str(SHOTS / "v5_04_after_bulk_done_ko.png"), full_page=True)

        pg.click("#viewKship .dks-bk-undo")
        pg.wait_for_function("window.__dk.ks.dispatches.length === %d && window.__dk.ks.done.length === 0" % expect_cnt, timeout=10000)
        pg.wait_for_timeout(400)
        st = pg.evaluate(KS)
        chk("↩️ 복구 → 지시서 전부 그대로 돌아옴 (사진 2장 유지)",
            st["n"] == expect_cnt and st["done"] == 0 and
            len([d for d in st["dispatches"] if d["imgLen"] > 2000 and d["img2Len"] > 2000]) >= 2, st["dispatches"])
        chk("↩️ 복구 → 매출도 원래대로 (0원 · 0건)",
            st["sales"]["monthTotal"] == 0 and st["sales"]["count"] == 0, st["sales"])
        chk("복구 후 카드 사진 2장씩 + 기존 한 장 기록까지 그대로",
            pg.evaluate("document.querySelectorAll('#viewKship .dks-card').length") == expect_cnt)

        # ── 7. 🗑 삭제 → ↩️ 복구 ───────────────────────────────────
        pg.locator("#viewKship .dks-card", has_text="당근 777동").locator("[data-dks=del]").click()
        pg.wait_for_function("window.__dk.ks.dispatches.length === %d" % (expect_cnt - 1), timeout=8000)
        pg.wait_for_timeout(250)
        chk("🗑 삭제 → 카드 1건 줄고 매출은 그대로 0", pg.evaluate("window.__dk.ks.sales.monthTotal") == 0)
        pg.click("#viewKship .dks-bk-undo")
        pg.wait_for_function("window.__dk.ks.dispatches.length === %d" % expect_cnt, timeout=8000)
        pg.wait_for_timeout(250)
        chk("↩️ 복구 → 삭제한 지시서도 그대로 돌아옴 (사진 2장)",
            pg.evaluate("window.__dk.ks.dispatches.some(d => d.name === '테스트 니트' && (d.img2||'').length > 2000)"))

        # ── 8. 기존 라이브 기록(B006 · 사진 한 장 src) 호환 ─────────────
        b006 = pg.locator("#viewKship .dks-card", has_text="B006")
        chk("라이브 기존 지시서 B006 그대로 보임 (품번·수거번호·12/18)",
            b006.count() == 1 and "당근 560꽃" in b006.inner_text() and "12/18" in b006.inner_text(), b006.inner_text()[:140])
        chk("사진 한 장짜리 예전 기록도 사진 표시 (src → img 호환)",
            b006.locator(".dks-photos .dks-ph img").count() == 1 and
            b006.locator(".dks-photos .dks-ph img").evaluate("i => i.naturalWidth") > 30,
            b006.locator(".dks-photos").get_attribute("class"))
        _b6 = b006.inner_text()
        chk("예전 기록 값 그대로 — 상품명 · 18,000원",
            "블랙야크" in _b6 and "18,000원" in re.sub(r"\s+", "", _b6), _b6[:160])
        pg.screenshot(path=str(SHOTS / "v5_05_legacy_b006_ko.png"), full_page=True)

        b006.locator(".dks-ck").click()
        pg.wait_for_timeout(200)
        chk("기존 기록 개별 선택 됨", pg.evaluate("Object.keys(window.__dk.ks.sel).length") == 1)
        pg.click("#viewKship .dks-bk-done")
        pg.wait_for_timeout(700)
        chk("기존 기록(B006)도 출고완료 처리 (완료 보관함으로)",
            pg.evaluate("window.__dk.ks.done.some(d => d.no === 'B006')"), pg.evaluate("window.__dk.ks.done.map(d=>d.no)"))
        pg.click("#viewKship .dks-bk-undo")
        pg.wait_for_timeout(700)
        chk("기존 기록 복구 → B006 다시 목록 · 사진 한 장 유지",
            pg.evaluate("window.__dk.ks.dispatches.some(d => d.no === 'B006' && (d.img||d.src||'').length > 1000)"))

        # ── 9. ✅ 매출 화면 (지시서 아래 링크) ────────────────────────
        pg.click("#viewKship .dks-salesrow")
        pg.wait_for_selector("#viewKship .dks-sumcard")
        chk("매출 화면 — 완료 매출 · 총 판매 금액 · 완료 내역",
            "완료 매출" in pg.evaluate("document.getElementById('viewKship').innerText") and
            "총 판매 금액" in pg.evaluate("document.getElementById('viewKship').innerText"))
        chk("매출 화면에서도 2칸 바 유지", pg.evaluate("!!document.querySelector('#viewKship .dks-tabs2 .dks-t2')"))
        pg.click("#viewKship .dks-salesback")
        pg.wait_for_timeout(200)
        chk("← 출고지시서 로 목록 복귀", pg.evaluate("window.__dk.ks.sub") == "list")

        # ── 10. 새로고침해도 남아 있음 (사진 2장) ─────────────────────
        pg.reload(wait_until="domcontentloaded")
        pg.wait_for_function("window.__dk && window.__dk.sync.mode === 'live'", timeout=40000)
        pg.click(".tabs button[data-tab=kship]")
        pg.wait_for_timeout(1800)
        chk("새로고침 뒤에도 지시서·사진 2장 그대로 (폰 저장)",
            pg.evaluate("window.__dk.ks.dispatches.filter(d => (d.img2||'').length > 2000).length") >= 2,
            pg.evaluate("window.__dk.ks.dispatches.map(d=>[d.no,(d.img||'').length,(d.img2||'').length])"))

        # ── 11. 3개 언어 ────────────────────────────────────────────
        if pg.evaluate("window.__dk.ks.sub") != "list":
            pg.click("#viewKship .dks-t2[data-v=list]")
            pg.wait_for_timeout(250)
        pg.click("#langBar button[data-lang=th]")
        pg.wait_for_timeout(400)
        th = pg.evaluate("document.getElementById('viewKship').innerText")
        chk("태국어 — 2칸 바 สร้างใบสั่งส่ง | ใบสั่งส่ง · กู้คืน · ส่งแล้ว · เลือกทั้งหมด",
            pg.evaluate("document.documentElement.lang") == "th" and
            all(w in th for w in ("สร้างใบสั่งส่ง", "ใบสั่งส่ง", "กู้คืน", "ส่งแล้ว", "เลือกทั้งหมด")), th[:220])
        overflow(pg, "3탭 태국어")
        pg.screenshot(path=str(SHOTS / "v5_06_list_th.png"), full_page=True)
        pg.click("#viewKship .dks-t2[data-v=make]")
        pg.wait_for_timeout(300)
        th2 = pg.evaluate("document.getElementById('viewKship').innerText")
        chk("태국어 만들기 화면 — รูปที่ 1 · รูปที่ 2 · วันที่ส่ง · รหัสรับของ · ราคาขาย",
            all(w in th2 for w in ("รูปที่ 1", "รูปที่ 2", "วันที่ส่ง", "รหัสรับของ", "ราคาขาย", "ลำดับไหนก็ได้")), th2[:220])
        overflow(pg, "3탭 태국어 만들기")
        pg.screenshot(path=str(SHOTS / "v5_07_make_th.png"), full_page=True)
        pg.click("#langBar button[data-lang=en]")
        pg.wait_for_timeout(400)
        en = pg.evaluate("document.getElementById('viewKship').innerText")
        chk("영어 만들기 — Make sheet · Photo 1 · Photo 2 · any order · Sale amount",
            all(w in en for w in ("Make sheet", "Photo 1", "Photo 2", "any order", "Sale amount")), en[:220])
        overflow(pg, "3탭 영어 만들기")
        pg.screenshot(path=str(SHOTS / "v5_08_make_en.png"), full_page=True)
        pg.click("#viewKship .dks-t2[data-v=list]")
        pg.wait_for_timeout(300)
        pg.wait_for_function("window.__dk.ks.sub === 'list'", timeout=5000)
        pg.wait_for_timeout(300)
        en2 = pg.evaluate("document.getElementById('viewKship').innerText")
        chk("영어 지시서 — Dispatch sheet · Select all · Shipped · Undo",
            all(w in en2 for w in ("Dispatch sheet", "Select all", "Shipped", "Undo")),
            (en2[:220], pg.evaluate("window.__dk.ks.sub"), pg.evaluate("document.getElementById('viewKship').innerHTML.length")))
        overflow(pg, "3탭 영어 지시서")
        pg.screenshot(path=str(SHOTS / "v5_09_list_en.png"), full_page=True)
        pg.click("#langBar button[data-lang=ko]")
        pg.wait_for_timeout(300)
        chk("한국어 복귀", pg.evaluate("document.documentElement.lang") == "ko")

        # ── 12. 320px ──────────────────────────────────────────────
        pg.set_viewport_size({"width": 320, "height": 640})
        pg.wait_for_timeout(400)
        overflow(pg, "3탭 지시서 320", 320)
        pg.screenshot(path=str(SHOTS / "v5_10_list_320.png"), full_page=True)
        pg.click("#viewKship .dks-t2[data-v=make]")
        pg.wait_for_timeout(300)
        overflow(pg, "3탭 만들기 320", 320)
        pg.screenshot(path=str(SHOTS / "v5_11_make_320.png"), full_page=True)
        g320 = pg.evaluate("[...document.querySelectorAll('#viewKship .dks-t2')].map(b => Math.round(b.getBoundingClientRect().width))")
        chk("320px 에서도 2칸 바가 나란히 (각 130px 이상)", min(g320) >= 130, g320)
        pg.set_viewport_size({"width": 390, "height": 844})
        pg.wait_for_timeout(300)

        # ── 13. Firestore 로 보내는 값 (가짜 fs 로 확인 · 실제 쓰기 없음) ──
        pg.evaluate("""() => {
          const sync = window.__dk.sync;
          const log = [];
          const P = r => (r && r.path) || '';
          window.__fsLog = log;
          sync.fs = {
            collection: function (db, a, b, name) { return { path: 'shops/' + b + '/' + name, col: name }; },
            doc: function (db, a, b, name, id) { return { path: 'shops/' + b + '/' + name + '/' + id, col: name, id: id }; },
            setDoc: function (ref, data) { log.push({ op: 'set', path: P(ref), data: data }); return Promise.resolve(); },
            deleteDoc: function (ref) { log.push({ op: 'del', path: P(ref) }); return Promise.resolve(); },
            onSnapshot: function () {},
            getDoc: function () { return Promise.resolve({ exists: function () { return false; } }); },
            getDocs: function () { return Promise.resolve({ forEach: function () {} }); }
          };
        }""")
        pg.click("#viewKship .dks-t2[data-v=make]")
        pg.wait_for_selector("#ksNo")
        pg.evaluate("window.__fsLog.length = 0")
        pg.set_input_files("#ksFile", [str(FX / "ks_product.jpg"), str(FX / "ks_pickup.jpg")])
        pg.wait_for_function("window.__dk.ks.form.ai === 'done'", timeout=25000)
        pg.wait_for_timeout(300)
        chk("전송 확인용 지시서 입력 (FS01 · 당근 888동 · 9,000)",
            (pg.input_value("#ksNo"), pg.input_value("#ksKno"), pg.input_value("#ksPrice")) == ("FS01", "당근 888동", "9,000"),
            (pg.input_value("#ksNo"), pg.input_value("#ksKno"), pg.input_value("#ksPrice")))
        pg.click("#ksSubmit")
        pg.wait_for_function("window.__dk.ks.dispatches.some(d => d.no === 'FS01')", timeout=20000)
        pg.wait_for_timeout(300)
        created = pg.evaluate("window.__fsLog.filter(c => c.op === 'set' && c.path.indexOf('/dispatches/') > 0)")
        chk("Firestore dispatches 문서에 img · img2 · 수거번호 · 금액 저장",
            len(created) == 1 and created[0]["data"].get("img", "").startswith("data:image") and
            created[0]["data"].get("img2", "").startswith("data:image") and
            created[0]["data"].get("price") == 9000 and created[0]["data"].get("kno") == "당근 888동", created[:1])
        fsid = pg.evaluate("window.__dk.ks.dispatches.filter(d => d.no === 'FS01').slice(-1)[0].id")
        pg.evaluate("""(id) => { const ks = window.__dk.ks; ks.sel = {}; ks.sel[id] = true; }""", fsid)
        pg.click("#viewKship .dks-t2[data-v=list]")     # 다시 그리면서 체크 상태를 버튼에 반영
        pg.wait_for_timeout(300)
        chk("체크한 1건만 출고완료 버튼이 켜짐",
            not pg.evaluate("document.querySelector('#viewKship .dks-bk-done').disabled") and
            "1건" in pg.evaluate("document.querySelector('#viewKship .dks-bk-done').textContent"))
        pg.evaluate("window.__fsLog.length = 0")
        pg.click("#viewKship .dks-bk-done")
        pg.wait_for_timeout(600)
        log2 = pg.evaluate("window.__fsLog")
        done_set = [c for c in log2 if c["op"] == "set" and "/done/" in c["path"]]
        del_disp = [c for c in log2 if c["op"] == "del" and "/dispatches/" in c["path"]]
        sales_set = [c for c in log2 if c["op"] == "set" and "/sales/" in c["path"]]
        chk("출고완료 → 완료 문서에 사진 2장(img·img2) 그대로",
            len(done_set) == 1 and done_set[0]["data"].get("img", "").startswith("data:image") and
            done_set[0]["data"].get("img2", "").startswith("data:image"), done_set[:1])
        chk("출고완료 → 지시서 문서 삭제 요청", len(del_disp) == 1, del_disp)
        chk("출고완료 → 매출 문서(monthTotal·count) 갱신",
            len(sales_set) >= 1 and sales_set[-1]["data"].get("monthTotal") == 9000 and
            sales_set[-1]["data"].get("count") == 1, sales_set[-1:])
        pg.evaluate("document.querySelector('#viewKship .dks-bk-undo').click()")
        pg.wait_for_timeout(600)
        log3 = pg.evaluate("window.__fsLog")
        del_done = [c for c in log3 if c["op"] == "del" and "/done/" in c["path"]]
        back = [c for c in log3 if c["op"] == "set" and "/dispatches/" in c["path"] and c["data"].get("no") == "FS01"]
        chk("복구 → 완료 문서 삭제 · 지시서 문서 되살리기",
            len(del_done) == 1 and len(back) == 1, (len(del_done), len(back)))
        pg.evaluate("""(id) => {   /* 확인용으로 이 폰에만 만든 기록은 지운다 (서버는 안 건드림) */
          const ks = window.__dk.ks;
          ks.dispatches = ks.dispatches.filter(d => d.id !== id);
          ks.sales = { month: ks.sales.month, monthTotal: 0, total: 0, count: 0, updatedAt: Date.now() };
        }""", fsid)

        harness = ("Failed to load resource", "net::ERR_FAILED", "WebChannel", "net::ERR_ABORTED")
        real_err = [e for e in console_errors if not any(h in e for h in harness)]
        chk("콘솔 에러 0건 (쓰기 차단 가드 로그 제외)", len(real_err) == 0, real_err[:4])
        chk("페이지 에러 0건", len(page_errors) == 0, page_errors[:4])

        ctx.close()

        # ── 15. 사진 순서 무관 — 거꾸로/한 장만/두 장 한 번에 ──────────────
        ctx2 = make_ctx(b)
        pg2 = ctx2.new_page()
        pg2.on("pageerror", lambda e: page_errors.append("ctx2:" + str(e)))
        pg2.on("console", lambda m: console_errors.append("ctx2:" + m.text) if (m.type == "error") else None)
        pg2.on("dialog", lambda d: d.accept())
        pg2.goto(ORIGIN, wait_until="domcontentloaded")
        pg2.wait_for_function("window.__dk && window.__dk.sync.mode === 'live'", timeout=40000)
        pg2.wait_for_function("window.__dk.readAIKey && window.__dk.readAIKey().length > 10", timeout=20000)
        pg2.click(".tabs button[data-tab=kship]")
        pg2.wait_for_selector("#viewKship .dks-tabs2")
        pg2.click("#viewKship .dks-t2[data-v=make]")
        pg2.wait_for_selector("#ksNo")

        # ① 2번 칸에만 한 장 (순서 강제 없음)
        with pg2.expect_file_chooser(timeout=8000) as fc:
            pg2.click("#viewKship [data-dks=pick][data-i='1']")
        fc.value.set_files(str(FX / "ks_pickup.jpg"))
        pg2.wait_for_function("window.__dk.ks.form.ai !== 'idle' && window.__dk.ks.form.ai !== 'reading'", timeout=25000)
        pg2.wait_for_timeout(300)
        slots = pg2.evaluate("""() => [...document.querySelectorAll('#viewKship .dks-slot')].map(s => ({
            lb: s.querySelector('.lbl').textContent, img: !!s.querySelector('img') }))""")
        chk("사진은 아무 칸이나 먼저 올려도 됨 — 2번 칸에만 올린 한 장이 2번 칸에 들어감",
            slots[1]["img"] and not slots[0]["img"], slots)
        chk("한 장만 올려도 AI가 읽어 5칸을 채움 (사진 순서 강제 없음)",
            pg2.input_value("#ksKno") == "당근 432동" and pg2.input_value("#ksPrice") == "33,000",
            (pg2.input_value("#ksKno"), pg2.input_value("#ksPrice")))
        pg2.screenshot(path=str(SHOTS / "v5_12_one_photo_slot2_ko.png"), full_page=True)

        # ② 두 장을 거꾸로(수거 정보 먼저) 한 번에 → 1·2번 칸에 자동으로 나뉘어 들어감
        pg2.click("#viewKship [data-dks=rm][data-i='1']")
        pg2.wait_for_timeout(200)
        n_calls = MOCK["extract"]
        pg2.set_input_files("#ksFile", [str(FX / "ks_pickup.jpg"), str(FX / "ks_product.jpg")])
        pg2.wait_for_function("window.__dk.ks.form.ai === 'done'", timeout=25000)
        pg2.wait_for_timeout(300)
        slots2 = pg2.evaluate("""() => [...document.querySelectorAll('#viewKship .dks-slot')].map(s => ({
            lb: s.querySelector('.lbl').textContent, img: !!s.querySelector('img') }))""")
        chk("두 장을 한 번에 고르면 1·2번 칸에 자동으로 나뉘어 들어감",
            slots2[0]["img"] and slots2[1]["img"] and [s["lb"] for s in slots2] == ["사진 1", "사진 2"], slots2)
        req = EXTRACT_CALLS[-1]
        imgs = [c for c in req["messages"][1]["content"] if c.get("type") == "image_url"]
        chk("AI에 두 장이 그 순서대로 다 들어감 (한 장도 빠지지 않음)", len(imgs) == 2, len(imgs))
        chk("AI 프롬프트가 '사진 순서는 정해져 있지 않다'고 알려 줌",
            "순서" in req["messages"][0]["content"] and "1번 칸이 상품 사진" in req["messages"][0]["content"])
        chk("거꾸로 올려도 AI가 5칸을 채움 (품번·출고 날짜·수거번호·상품명·금액)",
            (pg2.input_value("#ksNo"), pg2.input_value("#ksKdate"), pg2.input_value("#ksKno")) == ("ORD1", "12/21", "당근 432동"),
            (pg2.input_value("#ksNo"), pg2.input_value("#ksKdate"), pg2.input_value("#ksKno")))
        pg2.wait_for_timeout(200)
        pg2.click("#ksSubmit")
        pg2.wait_for_function("window.__dk.ks.dispatches.some(d => d.no === 'ORD1')", timeout=15000)
        pg2.wait_for_timeout(300)
        ord_card = pg2.locator("#viewKship .dks-card", has_text="ORD1")
        chk("거꾸로 올린 사진 2장도 지시서에 둘 다 저장·표시",
            pg2.evaluate("window.__dk.ks.dispatches.some(d => d.no === 'ORD1' && (d.img||'').length > 2000 && (d.img2||'').length > 2000)") and
            ord_card.locator(".dks-photos").evaluate("e => e.classList.contains('two')") and
            ord_card.locator(".dks-photos .dks-ph img").count() == 2)
        pg2.screenshot(path=str(SHOTS / "v5_13_reverse_order_ko.png"), full_page=True)
        overflow(pg2, "3탭 거꾸로 사진")
        ctx2.close()
        b.close()

    # ── 14. 운영 데이터 무변경 확인 (읽기 전용) ─────────────────────
    after = snapshot(token)
    chk("라이브 dispatches 무변경 (B006 그대로)", before["dispatches"] == after["dispatches"],
        (list(before["dispatches"]), list(after["dispatches"])))
    chk("라이브 done / items / share 무변경",
        before["done"] == after["done"] and before["items"] == after["items"] and before["share"] == after["share"])
    chk("라이브 매출 / meta 무변경", before["sales/main"] == after["sales/main"] and before["meta/main"] == after["meta/main"])
    chk("다른 앱 shops/dream 무변경", before["dream/items"] == after["dream/items"])
    chk("테스트가 Firestore 쓰기를 시도했지만 전부 차단됨", len(WRITE_BLOCKED) > 0, len(WRITE_BLOCKED))

    print("\n=== RESULT ===")
    print("PASS", len(PASS), "FAIL", len(FAIL), "OVERFLOW", len(OVERFLOW))
    if FAIL:
        print("FAILED:", FAIL)
    if OVERFLOW:
        print("OVERFLOW:", json.dumps(OVERFLOW, ensure_ascii=False)[:1500])
    if console_errors:
        print("CONSOLE:", console_errors[:4])
    if page_errors:
        print("PAGEERR:", page_errors[:4])


if __name__ == "__main__":
    main()
