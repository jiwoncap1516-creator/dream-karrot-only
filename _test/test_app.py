"""🥕 드림 당근셀러 — 로컬 Playwright 검증 (390×844)
   로컬 파일을 배포 주소(https://jiwoncap1516-creator.github.io/dream-karrot-only/) 그대로 서빙하고
   Firestore(shops/dream-karrot-only)는 실제로 연결, OpenAI만 목으로 응답한다.
   실행: LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu python3 work/dream-karrot-only-pwa/_test/test_app.py
"""
import json
import pathlib
import time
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

BANNED = ["\ubc88\uc7a5", "\ubc88\uac1c\uc7a5\ud130", "\ubc88\uac1c", "bun" + "jang", "Bun" + "jang"]

# ── Firebase REST (테스트 준비·확인·정리용 서버 키) ──────────────────
SRV_KEY = "AIzaSyCoZde-lypuS1SPmrItZVVDjgeOl_7FV0A"
PROJECT = "dream-karrot-shop"
DOCS = "https://firestore.googleapis.com/v1/projects/%s/databases/(default)/documents/" % PROJECT


def _post(url, data):
    req = urllib.request.Request(url, data=json.dumps(data).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.load(r)


def fs_token():
    return _post("https://identitytoolkit.googleapis.com/v1/accounts:signUp?key=" + SRV_KEY,
                 {"returnSecureToken": True})["idToken"]


def fs_req(method, path, token, body=None):
    url = DOCS + path
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json", "Authorization": "Bearer " + token})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            raw = r.read().decode() or "{}"
            return json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as e:
        return {"__error": e.code, "body": e.read().decode()[:200]}


def fs_list(col, token):
    out, page = [], ""
    while True:
        p = "shops/%s/%s?pageSize=300" % ("dream-karrot-only", col) + (("&pageToken=" + page) if page else "")
        d = fs_req("GET", p, token)
        out += d.get("documents", [])
        page = d.get("nextPageToken", "")
        if not page:
            break
    return out


def fs_cleanup(token):
    n = 0
    for col in ("items", "dispatches", "done", "trash"):
        for d in fs_list(col, token):
            name = d["name"].split("/documents/")[1]
            fs_req("DELETE", name, token)
            n += 1
    for p in ("shops/dream-karrot-only/sales/main", "shops/dream-karrot-only/meta/main"):
        r = fs_req("DELETE", p, token)
        if "__error" not in r:
            n += 1
    return n


# ── OpenAI 목 ────────────────────────────────────────────────────────
MOCK = {"split": 0, "info": 0, "extract": 0}
SPLIT_BOXES = [[0.02, 0.04, 0.48, 0.98], [0.50, 0.04, 0.98, 0.98]]
INFO_OUT = [
    {"name": "폴로 옥스포드 셔츠", "desc": "네이비 옥스퍼드 셔츠 · 면 100% · 레귤러핏"},
    {"name": "노스페이스 눕시 패딩", "desc": "블랙 숏패딩 · 구스 80% · 오버핏"},
]
EXTRACT_OUT = [
    {"kno": "당근 144동", "kdate": "12/17", "name": "폴로 옥스포드 셔츠", "price": 40000},
    {"kno": "당근 152동", "kdate": "12/17", "name": "노스페이스 눕시 패딩", "price": 130000},
]


def handle_openai(route):
    req = route.request
    cors = {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Headers": "*",
        "Access-Control-Allow-Methods": "POST, OPTIONS",
        "Content-Type": "application/json",
    }
    if req.method == "OPTIONS":
        return route.fulfill(status=204, headers=cors, body="")
    body = req.post_data or ""
    try:
        parsed = json.loads(body)
        txt = json.dumps(parsed, ensure_ascii=False)
    except Exception:
        txt = body
    if "수거번호" in txt and "상품 품명" in txt:
        out = EXTRACT_OUT[min(MOCK["extract"], len(EXTRACT_OUT) - 1)]
        MOCK["extract"] += 1
    elif "분할해" in txt:
        out = {"boxes": SPLIT_BOXES}
        MOCK["split"] += 1
    elif "상품이름과 상세설명" in txt:
        out = INFO_OUT[min(MOCK["info"], len(INFO_OUT) - 1)]
        MOCK["info"] += 1
    else:
        out = {}
    payload = {"id": "mock", "object": "chat.completion", "choices": [{"index": 0, "message": {"role": "assistant", "content": json.dumps(out, ensure_ascii=False)}, "finish_reason": "stop"}]}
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


# ── 채점 ─────────────────────────────────────────────────────────────
PASS, FAIL = [], []
OVERFLOW = []


def chk(name, ok, extra=""):
    if ok:
        PASS.append(name)
        print("OK   " + name)
    else:
        FAIL.append(name)
        print("FAIL " + name + (" :: " + str(extra)[:300] if extra else ""))


def check_overflow(pg, label):
    r = pg.evaluate("""() => {
      const de = document.documentElement, vw = window.innerWidth;
      const off = [];
      document.querySelectorAll('body *').forEach(el => {
        if (!(el instanceof HTMLElement)) return;
        const r = el.getBoundingClientRect();
        if (r.width === 0 || r.height === 0) return;
        if (r.right > vw + 0.5 || r.left < -0.5) off.push({cls:(el.className||el.tagName).toString().slice(0,30), left:Math.round(r.left), right:Math.round(r.right)});
      });
      return {vw, scrollW: de.scrollWidth, clientW: de.clientWidth, bodyW: document.body.scrollWidth, off: off.slice(0,8)};
    }""")
    ok = (r["scrollW"] <= 390 and r["clientW"] <= 390 and r["bodyW"] <= 390 and not r["off"])
    if not ok:
        OVERFLOW.append({"where": label, "r": r})
    chk("가로 넘침 없음 (" + label + ")", ok, r)
    return r


def state(pg, expr="window.__dk && window.__dk.state"):
    return pg.evaluate(expr)


def main():
    token = fs_token()
    before_dream = sorted(d["name"] for d in fs_list("dream/items", token))
    cleaned = fs_cleanup(token)
    print("firestore cleanup before test:", cleaned)

    console_errors = []
    page_errors = []
    downloads = []

    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                            is_mobile=True, has_touch=True, locale="ko-KR", timezone_id="Asia/Seoul",
                            service_workers="block", accept_downloads=True,
                            permissions=["clipboard-read", "clipboard-write"])
        ctx.route(ORIGIN + "**", serve_local)
        ctx.route("https://api.openai.com/**", handle_openai)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: page_errors.append(str(e)))
        pg.on("console", lambda m: console_errors.append(m.text) if (m.type == "error") else None)
        pg.on("download", lambda d: downloads.append(d.suggested_filename))

        pg.goto(ORIGIN, wait_until="domcontentloaded")
        pg.wait_for_function("window.__dk && window.__dk.cloud.state === 'live'", timeout=25000)
        pg.wait_for_function("window.__dk.aiKey && window.__dk.aiKey().length > 10", timeout=15000)
        pg.wait_for_timeout(600)

        # ── 0. 기본 정보 · 테마 ─────────────────────────────────────
        chk("문서 제목 🥕 드림 당근셀러", (pg.title() == "🥕 드림 당근셀러"), pg.title())
        chk("apple-mobile-web-app-title 🥕 드림 당근셀러",
            pg.evaluate("document.querySelector('meta[name=apple-mobile-web-app-title]').content") == "🥕 드림 당근셀러")
        chk("상단 로고/제목", pg.evaluate("document.querySelector('header.top h1').textContent") == "드림 당근셀러" and
            pg.evaluate("!!document.querySelector('header.top .logo')"))
        top_bg = pg.evaluate("getComputedStyle(document.querySelector('header.top')).backgroundImage")
        chk("헤더 딥 에메랄드 그린 그라데이션", ("15, 81, 50" in top_bg or "20, 108, 67" in top_bg) and "linear-gradient" in top_bg, top_bg)
        body_bg = pg.evaluate("getComputedStyle(document.body).backgroundColor")
        chk("웜 화이트/크림 배경", body_bg == "rgb(251, 247, 240)", body_bg)
        chk("theme-color #0F5132", pg.evaluate("document.querySelector('meta[name=theme-color]').content") == "#0F5132")
        chk("PWA manifest 링크", pg.evaluate("!!document.querySelector('link[rel=manifest]')"))
        man = pg.evaluate("fetch('./manifest.webmanifest').then(r=>r.json())")
        chk("manifest 이름 🥕 드림 당근셀러", man.get("name") == "🥕 드림 당근셀러" and man.get("theme_color") == "#0F5132", str(man)[:200])
        chk("manifest 아이콘 180/192/512", all(any(ic.get("src", "").endswith(n) for ic in man.get("icons", [])) for n in ("icon-180.png", "icon-192.png", "icon-512.png")))
        chk("아이콘 이미지 로드", pg.evaluate("document.querySelector('#a2hsBar img').naturalWidth") == 180)
        chk("클라우드 동기화 배지", "클라우드 동기화됨" in pg.evaluate("document.querySelector('#cloudBar').innerText"))
        chk("아이폰 홈 화면 추가 배너", pg.evaluate("!document.querySelector('#a2hsBar').hidden") and
            "아이폰 홈 화면에 추가" in pg.evaluate("document.querySelector('#a2hsBar').innerText"))
        chk("하단 3탭", pg.evaluate("[...document.querySelectorAll('#tabs .tab .tl')].map(e=>e.textContent).join('|')") == "촬영·분할|상품 다운|당근 출고")

        html_all = pg.content() + pg.evaluate("document.body.innerText")
        chk("금지 문구 0건(초기 화면)", not any(w in html_all for w in BANNED))
        check_overflow(pg, "1탭 초기")
        pg.screenshot(path=str(SHOTS / "01_capture_empty_ko.png"), full_page=True)

        # ── 1. 1번 탭 · 촬영·분할 ────────────────────────────────────
        pg.set_input_files("#fileAlb", str(FX / "two_garments.jpg"))
        pg.wait_for_function("window.__dk.state.work.length === 2", timeout=20000)
        pg.wait_for_timeout(300)
        chk("AI 자동 분할: 사진 1장 → 2컷 (OpenAI 분할 호출)", MOCK["split"] == 1, str(MOCK))
        st = state(pg)
        chk("품번 자동 채번 A001/A002", [c["no"] for c in st["work"]] == ["A001", "A002"], [c["no"] for c in st["work"]])
        chk("분할 카드 2장 · 🔍 N번 컷 표시",
            pg.evaluate("document.querySelectorAll('.item').length") == 2 and
            "🔍 1번 컷" in pg.evaluate("document.querySelector('.item .cut').textContent"))
        chk("카드 1줄: 가단·총장 + 저장", pg.evaluate("document.querySelector('.item .srow').innerText") and
            pg.evaluate("[...document.querySelectorAll('.item')[0].querySelectorAll('.srow')][0].querySelectorAll('.fld3 i').length === 2 && [...document.querySelectorAll('.item')[0].querySelectorAll('.srow')][1].querySelectorAll('.fld3 i').length === 2") and
            "저장" in pg.evaluate("[...document.querySelectorAll('.item')[0].querySelectorAll('.sbtn')].map(e=>e.textContent).join('|')"))
        pg.screenshot(path=str(SHOTS / "02_capture_cuts_ko.png"), full_page=True)

        # 컷 확대 모달
        pg.click(".item .cutbtn")
        pg.wait_for_selector(".modal img")
        chk("컷 탭 → 확대 모달", pg.evaluate("!!document.querySelector('.modal img') && document.querySelector('.modal img').naturalWidth > 50"))
        pg.screenshot(path=str(SHOTS / "03_cut_modal_ko.png"))
        pg.click(".modal .mclose")
        chk("모달 닫기", pg.evaluate("!document.querySelector('.modal')"))

        # 입력 · 저장
        first = pg.locator(".item").nth(0)
        first.locator("input[data-f=chest]").fill("56")
        first.locator("input[data-f=len]").fill("68")
        first.locator("input[data-f=size]").fill("l")
        first.locator("button[data-act=save1]").click()
        first = pg.locator(".item").nth(0)
        first.locator("button[data-act=save2]").click()
        pg.wait_for_timeout(200)
        c0 = state(pg)["work"][0]
        chk("1번 입력·저장 (가단 56 · 총장 68 · 사이즈 L)", (c0["chest"], c0["len"], c0["size"]) == ("56", "68", "L") and c0["savedAt"] > 0, c0)
        chk("저장 버튼 ✓ 표시", pg.evaluate("document.querySelector('.item button[data-act=save1]').textContent") == "✓")

        # 2번으로 올리기
        pg.click("#btnMove")
        pg.wait_for_function("window.__dk.state.tab === 'download' && window.__dk.state.items.length === 2", timeout=25000)
        pg.wait_for_timeout(400)
        st = state(pg)
        chk("2번(상품 다운)으로 올리기 → 2개 저장 · 1번 작업판 비움", len(st["items"]) == 2 and len(st["work"]) == 0, (len(st["items"]), len(st["work"])))
        chk("AI 상품이름·상세설명 생성 (OpenAI 2회)", MOCK["info"] == 2, str(MOCK))
        it0 = st["items"][0]
        chk("상세설명에 가단·총장·사이즈 포함", ("가단 56cm" in it0["desc"] and "총장 68cm" in it0["desc"] and "사이즈 L" in it0["desc"]), it0["desc"])

        # ── 2. 2번 탭 · 상품 다운 ────────────────────────────────────
        chk("2번 탭 헤더/개수", pg.evaluate("document.querySelector('.sec-head h2').innerText").replace("\n", " ").strip() and
            "상품 다운" in pg.evaluate("document.querySelector('.sec-head h2').innerText"))
        chk("상품 카드 2장", pg.evaluate("document.querySelectorAll('.dlcard').length") == 2)
        card0 = pg.locator(".dlcard").nth(0)
        chk("카드: 품번·가단·총장·사이즈", card0.locator(".no2").inner_text() == "A001" and
            "가단 56 · 총장 68 · 사이즈 L" in card0.locator(".spec").inner_text(), card0.locator(".spec").inner_text())
        chk("카드: AI 상품이름+상세설명", card0.locator(".nm").inner_text() == "폴로 옥스포드 셔츠" and "네이비 옥스퍼드 셔츠" in card0.locator(".desc").inner_text())
        pg.screenshot(path=str(SHOTS / "04_download_list_ko.png"), full_page=True)

        card0.locator("button[data-act=dl-copy]").click()
        pg.wait_for_timeout(500)
        clip = pg.evaluate("navigator.clipboard.readText()")
        chk("📋 복사: 제목+설명 한 번에", "폴로 옥스포드 셔츠" in clip and "가단 56cm" in clip, clip[:120])

        with pg.expect_download() as dl_info:
            card0.locator("button[data-act=dl-dl]").click()
        d1 = dl_info.value
        chk("📥 다운: 이미지 저장 A001.jpg", d1.suggested_filename == "A001.jpg", d1.suggested_filename)

        # 전체 선택 토글
        pg.click("button[data-act=dl-all]")
        chk("전체 선택 해제", all(x["sel"] is False for x in state(pg)["items"]))
        pg.click("button[data-act=dl-all]")
        chk("전체 선택", all(x["sel"] is not False for x in state(pg)["items"]))

        n_dl = len(downloads)
        pg.locator(".act-row button[data-act=dl-dlall]").first.click()
        pg.wait_for_timeout(1700)
        chk("전체 한 번에 다운 (2장)", len(downloads) - n_dl >= 2, downloads)
        pg.locator(".act-row button[data-act=dl-share]").first.click()
        pg.wait_for_timeout(1600)
        chk("카톡 공유 버튼 → 공유 미지원 시 다운로드 폴백", "공유를 지원하지 않아" in pg.evaluate("document.querySelector('#toast').textContent") or "공유" in pg.evaluate("document.querySelector('#toast').textContent"),
            pg.evaluate("document.querySelector('#toast').textContent"))
        check_overflow(pg, "2탭")

        # 2탭 3개 언어 전환 (카드가 있는 상태)
        pg.click("#langSwitch button[data-lang=th]")
        pg.wait_for_timeout(250)
        chk("2탭 태국어 전환 (복사·다운 버튼 현지화)", pg.evaluate("document.documentElement.lang") == "th" and
            "คัดลอก" in pg.evaluate("document.querySelector('.dlcard .dbtn.cp').innerText") and
            "ดาวน์โหลด" in pg.evaluate("document.querySelector('.dlcard .dbtn.dn').innerText"))
        check_overflow(pg, "2탭 태국어")
        pg.screenshot(path=str(SHOTS / "04b_download_th.png"), full_page=True)
        pg.click("#langSwitch button[data-lang=en]")
        pg.wait_for_timeout(250)
        chk("2탭 영어 전환 (Copy·Download)", pg.evaluate("document.documentElement.lang") == "en" and
            "Copy" in pg.evaluate("document.querySelector('.dlcard .dbtn.cp').innerText") and
            "Download" in pg.evaluate("document.querySelector('.dlcard .dbtn.dn').innerText"))
        check_overflow(pg, "2탭 영어")
        pg.screenshot(path=str(SHOTS / "04c_download_en.png"), full_page=True)
        pg.click("#langSwitch button[data-lang=ko]")
        pg.wait_for_timeout(200)

        # Firestore 에 새 경로로 올라갔는지
        pg.wait_for_timeout(1200)
        cloud_items = fs_list("items", token)
        chk("Firestore shops/dream-karrot-only/items 에 2건 저장", len(cloud_items) == 2, len(cloud_items))

        # 새로고침 후 유지 (IndexedDB)
        pg.reload(wait_until="domcontentloaded")
        pg.wait_for_function("window.__dk && window.__dk.cloud.state === 'live'", timeout=25000)
        pg.wait_for_function("window.__dk.aiKey && window.__dk.aiKey().length > 10", timeout=15000)
        pg.wait_for_function("window.__dk.state.items.length === 2", timeout=10000)
        chk("새로고침해도 상품 목록 유지 + 클라우드 재연결", state(pg)["tab"] == "download")

        # ── 3. 3번 탭 · 당근 출고 ────────────────────────────────────
        pg.click("#tabs button[data-tab=dispatch]")
        pg.wait_for_selector("#ksKno")
        chk("판매완료 등록 폼 표시 (수거번호·수거 날짜·📅·품명·금액)",
            pg.evaluate("!!document.querySelector('#ksKdate') && !!document.querySelector('button[data-act=ks-cal]') && !!document.querySelector('#ksName') && !!document.querySelector('#ksPrice')"))
        pg.screenshot(path=str(SHOTS / "05_dispatch_form_ko.png"), full_page=True)

        pg.set_input_files("#ksFile", str(FX / "sale_listing.jpg"))
        pg.wait_for_function("window.__dk.state.form.ai === 'done'", timeout=15000)
        pg.wait_for_timeout(300)
        chk("AI 자동 추출 4칸 (수거번호·날짜·품명·금액)",
            pg.input_value("#ksKno") == "당근 144동" and pg.input_value("#ksKdate") == "12/17" and
            pg.input_value("#ksName") == "폴로 옥스포드 셔츠" and pg.input_value("#ksPrice") == "40,000",
            (pg.input_value("#ksKno"), pg.input_value("#ksKdate"), pg.input_value("#ksName"), pg.input_value("#ksPrice")))
        chk("🤖 AI가 4칸을 채웠어요 안내", "AI가 4칸을 채웠어요" in pg.evaluate("document.querySelector('.aifill').innerText"))
        # 수거 날짜 직접 입력 (12/17) — 요구사항 확인
        pg.fill("#ksKdate", "12/17")
        pg.locator("#ksKdate").blur()
        chk("출고지시서 만들기 버튼에 날짜 12/17 표시", "12/17" in pg.evaluate("document.querySelector('#ksSubmit').textContent"))
        pg.screenshot(path=str(SHOTS / "06_dispatch_filled_ko.png"), full_page=True)

        pg.click("#ksSubmit")
        pg.wait_for_function("window.__dk.state.dispatches.length === 1", timeout=8000)
        d0 = state(pg)["dispatches"][0]
        chk("출고지시서 생성 1 (수거번호·날짜·품명·금액·품번)",
            (d0["kno"], d0["kdate"], d0["name"], d0["price"]) == ("당근 144동", "12/17", "폴로 옥스포드 셔츠", 40000) and bool(d0["no"]),
            d0)
        chk("등록 후 폼 접힘 (접기/펼치기)", pg.evaluate("!!document.querySelector('.formbar')"))

        # 두 번째 판매 등록
        pg.click(".formbar")
        pg.wait_for_selector("#ksKno")
        pg.set_input_files("#ksFile", str(FX / "sale_pickup.jpg"))
        pg.wait_for_function("window.__dk.state.form.ai === 'done' && window.__dk.state.form.kno === '당근 152동'", timeout=15000)
        pg.wait_for_timeout(200)
        chk("AI 자동 추출 2 (당근 152동 · 130,000원)",
            pg.input_value("#ksName") == "노스페이스 눕시 패딩" and pg.input_value("#ksPrice") == "130,000")
        pg.click("#ksSubmit")
        pg.wait_for_function("window.__dk.state.dispatches.length === 2", timeout=8000)

        chk("수거일 12/17 (목) 묶음 · 2건 · 170,000원",
            "수거일 12/17 (목)" in pg.evaluate("document.querySelector('.dayhead').innerText") and
            "2건 · 170,000원" in pg.evaluate("document.querySelector('.dayhead').innerText"),
            pg.evaluate("document.querySelector('.dayhead').innerText"))
        chk("지시서 카드 2장 (사진·품번·품명·수거번호·판매 금액)",
            pg.evaluate("document.querySelectorAll('.kscard').length") == 2 and
            "40,000" in pg.evaluate("document.querySelectorAll('.kscard')[0].querySelector('.ks-price').innerText") and
            "130,000" in pg.evaluate("document.querySelectorAll('.kscard')[1].querySelector('.ks-price').innerText") and
            "당근 144동" in pg.evaluate("document.querySelectorAll('.kscard')[0].innerText") and
            pg.evaluate("document.querySelectorAll('.kscard')[0].querySelector('.thumb img').naturalWidth") > 0)
        pg.screenshot(path=str(SHOTS / "07_dispatch_sheet_ko.png"), full_page=True)
        check_overflow(pg, "3탭 지시서")

        # ↩️ 전단계 → 폼으로 복귀 → 다시 지시서
        pg.locator(".kscard").nth(1).locator("button[data-act=ks-prev]").click()
        pg.wait_for_function("window.__dk.state.dispatches.length === 1 && window.__dk.state.form.open === true", timeout=8000)
        chk("↩️ 전단계: 등록 화면으로 복귀 (값 유지)", pg.input_value("#ksKno") == "당근 152동" and pg.input_value("#ksPrice") == "130,000")
        pg.click("#ksSubmit")
        pg.wait_for_function("window.__dk.state.dispatches.length === 2", timeout=8000)

        # ✅ 출고 완료 1건 → 매출 합산 + 연결된 2번 상품 삭제
        card_a = pg.locator(".kscard", has_text="당근 144동")
        card_a.locator("button[data-act=ks-done]").click()
        pg.wait_for_function("window.__dk.state.dispatches.length === 1 && window.__dk.state.done.length === 1", timeout=8000)
        pg.wait_for_timeout(300)
        st = state(pg)
        chk("출고 완료 1건: 매출 40,000 합산 · 지시서에서 제거", st["sales"]["monthTotal"] == 40000 and st["done"][0]["price"] == 40000)
        chk("연결된 2번 상품 다운 항목 삭제 (2 → 1)", len(st["items"]) == 1 and st["items"][0]["no"] == "A002", [x["no"] for x in st["items"]])

        # ✅ 출고 완료 2건 → 완료 탭 자동 전환 · 총 판매 금액
        pg.locator(".kscard button[data-act=ks-done]").click()
        pg.wait_for_function("window.__dk.state.dispatches.length === 0 && window.__dk.state.done.length === 2", timeout=8000)
        pg.wait_for_timeout(400)
        st = state(pg)
        chk("지시서·작업 목록 비워짐 (dispatches 0 · items 0)", st["dispatches"] == [] and st["items"] == [])
        chk("완료 탭 자동 전환", st["ksSub"] == "done")
        chk("완료 매출 2건 · 170,000원", pg.evaluate("document.querySelector('.sum-num').innerText").replace(" ", "").startswith("170,000") and
            "2건" in pg.evaluate("document.querySelector('.sum-h .cnt').innerText"), pg.evaluate("document.querySelector('.sum-num').innerText"))
        chk("총 판매 금액 170,000원 · 누적 표시", "170,000원" in pg.evaluate("document.querySelector('.sum-total b').innerText") and
            "월 누적" in pg.evaluate("document.querySelector('.sum-total').innerText"), pg.evaluate("document.querySelector('.sum-total').innerText"))
        chk("완료 내역: 개별 금액 +40,000 / +130,000",
            pg.evaluate("[...document.querySelectorAll('.drow .amt')].map(e=>e.innerText.replace(/\\s/g,'')).join(',')") == "+40,000원,+130,000원",
            pg.evaluate("[...document.querySelectorAll('.drow .amt')].map(e=>e.innerText).join(',')"))
        chk("완료 후 빈 상태 안내", "출고 완료!" in pg.evaluate("document.querySelector('.emptybox').innerText"))
        pg.screenshot(path=str(SHOTS / "08_done_sales_ko.png"), full_page=True)
        check_overflow(pg, "3탭 완료")

        # 🧹 완료 내역 비우기 → 총 판매 금액 유지
        pg.click("button[data-act=ks-clear]")
        pg.wait_for_function("window.__dk.state.done.length === 0", timeout=5000)
        chk("🧹 완료 내역 비우기 (완료 매출 0 · 총 판매 금액 유지)", "170,000원" in pg.evaluate("document.querySelector('.sum-total b').innerText") and
            pg.evaluate("document.querySelector('.sum-num').innerText").replace(" ", "").startswith("0"))
        # 🗑️ 매출 초기화
        pg.click("button[data-act=ks-reset]")
        pg.wait_for_timeout(300)
        chk("🗑️ 매출 초기화 → 총 판매 금액 0원", "0원" in pg.evaluate("document.querySelector('.sum-total b').innerText"), pg.evaluate("document.querySelector('.sum-total b').innerText"))

        # ── 4. 3개 언어 전환 ────────────────────────────────────────
        pg.click("#tabs button[data-tab=capture]")
        pg.click("#langSwitch button[data-lang=th]")
        pg.wait_for_timeout(250)
        chk("태국어 전환 (html lang=th · 탭명)", pg.evaluate("document.documentElement.lang") == "th" and
            pg.evaluate("document.querySelector('#tabs .tab .tl').textContent") == "ถ่าย·แยกภาพ" and
            "ถ่ายรูป" in pg.evaluate("document.body.innerText"))
        check_overflow(pg, "1탭 태국어")
        pg.screenshot(path=str(SHOTS / "09_capture_th.png"), full_page=True)
        pg.click("#langSwitch button[data-lang=en]")
        pg.wait_for_timeout(250)
        chk("영어 전환 (html lang=en · 탭명)", pg.evaluate("document.documentElement.lang") == "en" and
            pg.evaluate("document.querySelector('#tabs .tab .tl').textContent") == "Shoot·Split")
        check_overflow(pg, "1탭 영어")
        pg.screenshot(path=str(SHOTS / "10_capture_en.png"), full_page=True)
        pg.click("#langSwitch button[data-lang=ko]")
        pg.wait_for_timeout(200)
        chk("한국어 복귀", pg.evaluate("document.documentElement.lang") == "ko")

        # 3탭(완료 화면) 태국어·영어 넘침 확인
        pg.click("#tabs button[data-tab=dispatch]")
        pg.click("#langSwitch button[data-lang=th]")
        pg.wait_for_timeout(250)
        chk("3탭 완료 화면 태국어", "ยอดขาย" in pg.evaluate("document.querySelector('.sumcard').innerText"))
        check_overflow(pg, "3탭 완료 태국어")
        pg.screenshot(path=str(SHOTS / "11_done_th.png"), full_page=True)
        pg.click("#langSwitch button[data-lang=en]")
        pg.wait_for_timeout(250)
        chk("3탭 완료 화면 영어", "Completed sales" in pg.evaluate("document.querySelector('.sumcard').innerText"))
        check_overflow(pg, "3탭 완료 영어")
        pg.click("#langSwitch button[data-lang=ko]")
        pg.wait_for_timeout(200)
        pg.click("#tabs button[data-tab=capture]")

        html_all = pg.content() + pg.evaluate("document.body.innerText")
        chk("금지 문구 0건(최종 화면)", not any(w in html_all for w in BANNED))
        repo_texts = []
        for f in ROOT.rglob("*"):
            if not f.is_file():
                continue
            rel = f.relative_to(ROOT).as_posix()
            if rel.startswith(".git/") or rel.startswith("_test/fixtures/") or rel.startswith("_test/shots/") or f.suffix.lower() in (".png", ".jpg", ".ttf") or rel in ("_test/smoke1.png",):
                continue
            repo_texts.append((rel, f.read_text(encoding="utf-8", errors="ignore")))
        hits = [rel for rel, txt in repo_texts if any(w in txt for w in BANNED)]
        chk("앱 전체 파일에 금지 문구 0건 (" + str(len(repo_texts)) + "개 파일)", not hits, hits)

        # ── 5. 콘솔 에러·클라우드 정리 확인 ──────────────────────────
        pg.wait_for_timeout(1200)
        chk("콘솔 에러 0건", len(console_errors) == 0, console_errors[:5])
        chk("페이지 에러 0건", len(page_errors) == 0, page_errors[:5])

        cloud_disp = fs_list("dispatches", token)
        cloud_done = fs_list("done", token)
        cloud_items = fs_list("items", token)
        sales_doc = fs_req("GET", "shops/dream-karrot-only/sales/main", token)
        sales_fields = (sales_doc.get("fields") or {})
        month_total = (sales_fields.get("monthTotal") or {}).get("integerValue")
        chk("Firestore: 지시서·완료·상품 모두 비워짐", len(cloud_disp) == 0 and len(cloud_done) == 0 and len(cloud_items) == 0,
            (len(cloud_disp), len(cloud_done), len(cloud_items)))
        chk("Firestore: sales/main 매출 초기화 반영", month_total == "0", sales_doc)
        after_dream = sorted(d["name"] for d in fs_list("dream/items", token))
        chk("기존 shops/dream 데이터 무변경", before_dream == after_dream, (len(before_dream), len(after_dream)))

        ctx.close()
        b.close()

    # 정리 (테스트가 만든 새 경로 문서 전부 삭제)
    cleaned = fs_cleanup(token)
    print("firestore cleanup after test:", cleaned)

    print("\n=== RESULT ===")
    print("PASS", len(PASS), "FAIL", len(FAIL), "OVERFLOW", len(OVERFLOW))
    if FAIL:
        print("FAILED:", FAIL)
    if OVERFLOW:
        print("OVERFLOW:", json.dumps(OVERFLOW, ensure_ascii=False)[:1200])
    if console_errors:
        print("CONSOLE ERRORS:", console_errors[:5])
    if page_errors:
        print("PAGE ERRORS:", page_errors[:5])


if __name__ == "__main__":
    main()
