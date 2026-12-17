"""🥕 드림 당근셀러 — 로컬 Playwright 검증 (390×844)
   v29 엔진 기반 재구축본(v4) 검증: 1번 촬영·분할(4→7·5→8·6→9컷) → 2번 상품 다운(복사·다운·공유) →
   3번 당근 출고 v2(사진 2장 → AI 5칸: 품번 A013·출고 날짜 12/18·수거번호·상품명·판매금액 →
   📋 출고지시서 → 📤 카톡으로 보내기 → ✅ 출고 완료 매출·비움), 타사 거래처 문구 0건, 넘침·에러 0건.
   로컬 파일을 배포 주소(https://jiwoncap1516-creator.github.io/dream-karrot-only/) 그대로 서빙하고
   Firestore(shops/dream-karrot-only)는 실제로 연결, OpenAI만 목으로 응답한다.
   실행: LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu python3 work/dream-karrot-only-pwa/_test/test_app.py
"""
import base64
import io
import json
import pathlib
import re
import time
import urllib.request
import urllib.error
from playwright.sync_api import sync_playwright
from PIL import Image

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
SHOP = "dream-karrot-only"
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


def fs_list(path, token):
    """path: 'items' | 'share' | 'share/<id>/photos' | 'dream/items' ..."""
    out, page = [], ""
    while True:
        p = "shops/%s?pageSize=300" % path + (("&pageToken=" + page) if page else "")
        d = fs_req("GET", p, token)
        out += d.get("documents", [])
        page = d.get("nextPageToken", "")
        if not page:
            break
    return out


def fs_cleanup(token):
    n = 0
    for sd in fs_list(SHOP + "/share", token):
        sid = sd["name"].split("/")[-1]
        for pd in fs_list(SHOP + "/share/%s/photos" % sid, token):
            name = pd["name"].split("/documents/")[1]
            fs_req("DELETE", name, token)
            n += 1
    for col in ("items", "share", "dispatches", "done"):
        for d in fs_list(SHOP + "/" + col, token):
            name = d["name"].split("/documents/")[1]
            fs_req("DELETE", name, token)
            n += 1
    for p in ("shops/%s/sales/main" % SHOP, "shops/%s/meta/main" % SHOP):
        r = fs_req("DELETE", p, token)
        if "__error" not in r:
            n += 1
    return n


# ── OpenAI 목 ────────────────────────────────────────────────────────
MOCK = {"analyze": 0, "extract": 0}
AI_CALLS = []
EXTRACT_CALLS = []
ANALYZE_OUT = [
    {"title": "폴로 옥스포드 셔츠", "summary": "네이비 옥스퍼드 셔츠 · 코튼 · 레귤러핏", "size": "L",
     "note": "폴로 랄프로렌 옥스포드 셔츠입니다.\n깔끔한 네이비 컬러로 어디에나 잘 어울려요.\n가슴단면·총장 실측은 아래에 적어 두었어요."},
    {"title": "노스페이스 눕시 패딩", "summary": "블랙 숏패딩 · 구스 80% · 오버핏", "size": "XL",
     "note": "노스페이스 눕시 패딩입니다.\n보온성이 좋은 블랙 컬러예요.\n가슴단면·총장 실측은 아래에 적어 두었어요."},
]
EXTRACT_OUT = [
    {"no": "A013", "kno": "당근 604D", "kdate": "12/18", "name": "하이드로젠 후드 패딩 L 베이지", "price": 45000},
    {"no": "A002", "kno": "당근 152동", "kdate": "12/18", "name": "노스페이스 눕시 패딩", "price": 130000},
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
        parsed = {}
        txt = body
    if "품번" in txt and "수거번호" in txt:
        EXTRACT_CALLS.append(parsed)
        out = EXTRACT_OUT[min(MOCK["extract"], len(EXTRACT_OUT) - 1)]
        MOCK["extract"] += 1
    elif "판매 멘트를 만들어 줘" in txt:
        AI_CALLS.append(parsed)
        out = ANALYZE_OUT[min(MOCK["analyze"], len(ANALYZE_OUT) - 1)]
        MOCK["analyze"] += 1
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
        if (el.closest('.sstrip')) return;      /* 가로 스크롤 줄은 안쪽에서만 넘침 */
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
        ctx.add_init_script("""
          window.__shared = [];
          window.__sharedText = [];
          try {
            navigator.canShare = function (d) { return !!(d && d.files && d.files.length && d.files.length <= 10); };
            navigator.share = function (d) {
              window.__shared.push((d.files || []).map(function (f) { return f.name; }));
              window.__sharedText.push(String(d.text || ''));
              return Promise.resolve();
            };
          } catch (e) {}
        """)
        ctx.route(ORIGIN + "**", serve_local)
        ctx.route("https://api.openai.com/**", handle_openai)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: page_errors.append(str(e)))
        pg.on("console", lambda m: console_errors.append(m.text) if (m.type == "error") else None)
        pg.on("download", lambda d: downloads.append(d.suggested_filename))

        pg.goto(ORIGIN, wait_until="domcontentloaded")
        pg.wait_for_function("window.__dk && window.__dk.sync.mode === 'live'", timeout=30000)
        pg.wait_for_function("window.__dk.readAIKey && window.__dk.readAIKey().length > 10", timeout=15000)
        pg.wait_for_timeout(600)

        # ── 0. 기본 정보 · 테마 ─────────────────────────────────────
        chk("문서 제목 🥕 드림 당근셀러", pg.title() == "🥕 드림 당근셀러", pg.title())
        chk("apple-mobile-web-app-title 🥕 드림 당근셀러",
            pg.evaluate("document.querySelector('meta[name=apple-mobile-web-app-title]').content") == "🥕 드림 당근셀러")
        chk("상단 로고/제목", pg.evaluate("document.querySelector('header.top h1').textContent") == "🥕 드림 당근셀러" and
            pg.evaluate("!!document.querySelector('header.top .logo')"))
        top_bg = pg.evaluate("getComputedStyle(document.querySelector('header.top')).backgroundImage")
        chk("헤더 딥 에메랄드 그린 그라데이션", ("15, 81, 50" in top_bg or "20, 108, 67" in top_bg) and "linear-gradient" in top_bg, top_bg)
        body_bg = pg.evaluate("getComputedStyle(document.body).backgroundColor")
        chk("웜 화이트/크림 배경", body_bg == "rgb(251, 247, 240)", body_bg)
        chk("theme-color #0F5132", pg.evaluate("document.querySelector('meta[name=theme-color]').content") == "#0F5132")
        man = pg.evaluate("fetch('./manifest.webmanifest').then(r=>r.json())")
        chk("manifest 이름 🥕 드림 당근셀러 · theme #0F5132", man.get("name") == "🥕 드림 당근셀러" and man.get("theme_color") == "#0F5132")
        chk("하단 3탭 (촬영·분할 | 상품 다운 | 당근 출고)",
            pg.evaluate("[...document.querySelectorAll('.tabs button .tl')].map(e=>e.textContent).join('|')") == "촬영·분할|상품 다운|당근 출고")
        html_all = pg.content() + pg.evaluate("document.body.innerText")
        chk("금지 문구 0건(초기 화면)", not any(w in html_all for w in BANNED))
        heads = pg.evaluate("[...document.querySelectorAll('#viewCapture .card-head h2')].map(e=>e.textContent).join('|')")
        chk("1번 탭 단계 축소 — ① 사진 | ② 가단 · 총장 · 사이즈 · 품번 | ③ 상품 다운으로 올리기",
            heads == "① 사진|② 가단 · 총장 · 사이즈 · 품번|③ 상품 다운으로 올리기", heads)
        chk("1번 탭: 1초 자동분할·화질·누끼·품번 스위치 화면에서 사라짐",
            pg.evaluate("""() => {
              const vis = el => { if (!el) return false; const r = el.getBoundingClientRect(); return r.width > 1 && r.height > 1; };
              return !vis(document.querySelector('#stSplit')) && !vis(document.querySelector('#stQuality')) &&
                     !vis(document.querySelector('#stNukki')) && !vis(document.querySelector('#stStampNo')) &&
                     !document.querySelector('#viewCapture .split-top') && !document.querySelector('#viewCapture .splitmini') &&
                     !document.querySelector('#viewCapture .switch-row') &&
                     !!document.querySelector('#viewCapture .splittools[hidden]');
            }"""))
        check_overflow(pg, "1탭 초기")
        pg.screenshot(path=str(SHOTS / "01_capture_empty_ko.png"), full_page=True)

        # ── 1. 1번 탭 · 4→7 · 5→8 · 6→9 컷 분할 ─────────────────────
        pg.set_input_files("#stAlbum", [str(FX / ("g%d.jpg" % i)) for i in (1, 2, 3, 4)])
        pg.wait_for_function("window.__dk.cuts().length === 7", timeout=15000)
        chk("사진 4장 → 7컷 (v29 cutTarget 그대로)", pg.evaluate("window.__dk.cuts().length") == 7 and
            pg.evaluate("document.querySelectorAll('#stRGrid .rcard').length") == 7)
        _st7 = pg.evaluate("document.querySelector('#stSplitStatus').textContent")
        chk("사진만 올리면 조용히 자동 분할 (버튼 없이) · 상태 '7컷 완성 · 마지막 컷에 A001'",
            _st7 == "7컷 완성 · 마지막 컷에 A001", _st7)
        pg.click("#stClear")
        pg.wait_for_function("window.__dk.cuts().length === 0", timeout=5000)

        pg.set_input_files("#stAlbum", [str(FX / ("g%d.jpg" % i)) for i in (1, 2, 3, 4, 5)])
        pg.wait_for_function("window.__dk.cuts().length === 8 && window.__dk.photos().length === 5", timeout=20000)
        pg.wait_for_timeout(300)
        chk("사진 5장 → 8컷 분할 (분할 그리드 8장)", pg.evaluate("document.querySelectorAll('#stRGrid .rcard').length") == 8)
        chk("마지막 컷에 품번 스탬프 표시", "A001" in pg.evaluate("document.querySelector('#stRGrid .rcard:last-child').innerText"))
        chk("컷 수 라벨 8컷", "8컷" in pg.evaluate("document.querySelector('#stCutsCnt').textContent"))
        pg.screenshot(path=str(SHOTS / "02_capture_8cuts_ko.png"), full_page=True)
        check_overflow(pg, "1탭 분할 후")

        # 가단·총장만 입력 (사이즈는 AI가 라벨에서 L로 읽어 채움)
        pg.fill("#stChest", "56")
        pg.fill("#stLen", "68")
        pg.dispatch_event("#stChest", "input")
        pg.dispatch_event("#stLen", "input")
        chk("가단·총장 inch 자동 표시", "22.0" in pg.evaluate("document.querySelector('#stChestIn').textContent") and
            "26.8" in pg.evaluate("document.querySelector('#stLenIn').textContent"),
            (pg.evaluate("document.querySelector('#stChestIn').textContent"), pg.evaluate("document.querySelector('#stLenIn').textContent")))

        # 저장 → AI 분석 → 2번 상품 다운
        pg.click("#stSave")
        pg.wait_for_function("window.__dk.state.tab === 'share' && window.__dk.share.items.length === 1", timeout=40000)
        pg.wait_for_timeout(500)
        chk("저장 → AI 분석 1회 호출", MOCK["analyze"] == 1, MOCK)
        chk("저장 후 1번 작업판 비움 (다음 품번 A002)", pg.evaluate("window.__dk.photos().length === 0 && window.__dk.cuts().length === 0") and
            pg.evaluate("document.getElementById('stNoInput').value") == "A002")

        # AI 요청 검증 — 대표 3컷 · 1024px 이하 · 라벨/디테일 detail:'high'
        req = AI_CALLS[0]
        content = req["messages"][1]["content"]
        imgs = [c for c in content if c.get("type") == "image_url"]
        details = [c["image_url"].get("detail") for c in imgs]
        chk("AI 요청: 대표 3컷 (전체 1 + 라벨·디테일 2)", len(imgs) == 3, len(imgs))
        chk("AI 요청: 라벨·디테일 컷 detail:'high' 포함", details.count("high") >= 2, details)
        sizes = []
        for c in imgs:
            u = c["image_url"]["url"]
            b64 = u.split(",", 1)[1]
            im = Image.open(io.BytesIO(base64.b64decode(b64)))
            sizes.append(max(im.size))
        chk("AI 요청: 이미지 최대 변 1024px 이하", all(s <= 1024 for s in sizes), sizes)
        chk("AI 요청: 실측은 이미 적었다는 힌트 포함", "실측은 이미 적어 두었으니" in content[0]["text"])

        it1 = pg.evaluate("window.__dk.share.items[0]")
        chk("공유함(상품 다운)에 1건 · 품번 A001 · 8컷", it1["no"] == "A001" and it1["n"] == 8, (it1.get("no"), it1.get("n")))
        chk("AI 상품명 = 폴로 옥스포드 셔츠", it1["name"] == "폴로 옥스포드 셔츠", it1.get("name"))
        chk("AI가 읽은 라벨 사이즈 L 자동 저장", it1["size"] == "L", it1.get("size"))
        chk("가단 56 · 총장 68 저장", (it1["chest"], it1["len"]) == ("56", "68"), (it1.get("chest"), it1.get("len")))
        desc = it1["desc"]
        chk("상세설명: AI 요약·멘트 + 가단·총장·사이즈 실측 포함",
            "네이비 옥스퍼드 셔츠" in desc and "폴로 랄프로렌 옥스포드 셔츠입니다" in desc and
            "가슴단면 56cm (22.0\")" in desc and "총장 68cm (26.8\")" in desc and "표기사이즈 L" in desc, desc)

        # ── 2. 2번 탭 · 상품 다운 ────────────────────────────────────
        pg.wait_for_function("(function(){var x=window.__dk.share.items[0];return x && (window.__dk.share.rows[x.id]||[]).length===8;})()", timeout=20000)
        pg.wait_for_timeout(300)
        chk("카드: 품번 A001 · 상품명 한 줄", pg.evaluate("document.querySelector('.scard .sno').textContent") == "A001" and
            pg.evaluate("document.querySelector('.scard .sname').textContent") == "폴로 옥스포드 셔츠")
        chk("카드: 가단 56cm · 총장 68cm · L 한 줄",
            pg.evaluate("document.querySelector('.scard .sspec').textContent") == "가단 56cm · 총장 68cm · L",
            pg.evaluate("document.querySelector('.scard .sspec') ? document.querySelector('.scard .sspec').textContent : ''"))
        chk("카드: 긴 AI 상세설명 덩어리 없음 (.sbody 제거)", pg.evaluate("!document.querySelector('.scard .sbody')"))
        chk("카드: 분할 사진 8장 스트립 (작은 썸네일)", pg.evaluate("document.querySelectorAll('.scard .sstrip .sth img').length") == 8 and
            pg.evaluate("document.querySelector('.scard .sstrip .sth').getBoundingClientRect().height") <= 70)
        _btns = pg.evaluate("[...document.querySelectorAll('.scard .sacts button')].map(e=>e.textContent.trim()).join('|')")
        chk("카드 버튼: 📋 복사 | ⬇️ 다운 | 📤 카톡 공유", _btns == "📋 복사|⬇️ 다운|📤 카톡 공유", _btns)
        _h = pg.evaluate("document.querySelector('.scard').getBoundingClientRect().height")
        chk("카드 높이 콤팩트 (190px 이하)", _h <= 190, _h)
        pg.screenshot(path=str(SHOTS / "03_share_card_ko.png"), full_page=True)

        # 확대 보기
        pg.click(".scard .sstrip .sth")
        pg.wait_for_selector("#zoomBox.on")
        chk("사진 탭 → 크게 보기 (1 / 8)", "1 / 8" in pg.evaluate("document.querySelector('#zoomCnt').textContent") and
            pg.evaluate("document.querySelector('#zoomImg').naturalWidth") > 50)
        pg.click("#zoomActs button.x")
        pg.wait_for_function("!document.querySelector('#zoomBox').classList.contains('on')", timeout=3000)

        # 📋 복사
        pg.click(".scard .sact.copy")
        pg.wait_for_timeout(400)
        clip = pg.evaluate("navigator.clipboard.readText()")
        chk("📋 복사: 품번 · 상품명 · 가단 · 총장 · 사이즈 짧게",
            clip.startswith("A001\n폴로 옥스포드 셔츠\n") and "가단 56cm (22.0\")" in clip and
            "총장 68cm (26.8\")" in clip and "사이즈 L" in clip and "네이비" not in clip, clip[:160])

        # 카드 ⬇️ 전체 저장 (8장 한 번에 · 650ms 간격)
        n0 = len(downloads)
        pg.click(".scard .sact.save")
        for _ in range(24):
            if len(downloads) - n0 >= 8:
                break
            pg.wait_for_timeout(500)
        names = downloads[n0:n0 + 8]
        chk("⬇️ 전체 저장: 분할컷 8장 다운로드", len(names) == 8, names)
        chk("다운로드 파일명 A001_cut_01~08_시분초.jpg",
            all(re.match(r"^A001_cut_0%d_\d{6}(-\d+)?\.jpg$" % i, names[i - 1] or "") for i in range(1, 9)), names)

        # 전체 선택 체크 표시
        pg.click(".scard .ckc")
        pg.wait_for_timeout(200)
        chk("카드 체크 → 선택 표시", pg.evaluate("document.querySelector('.scard').classList.contains('picked')") and
            "선택 1개" in pg.evaluate("document.querySelector('#shCount').textContent"))
        pg.click(".scard .ckc")
        pg.wait_for_timeout(150)

        # 상단 💬 카톡 공유 — 8장 파일 공유 (stub)
        pg.click("#shShareAll")
        pg.wait_for_timeout(500)
        shared = pg.evaluate("window.__shared")
        chk("💬 카톡 공유: 8장 파일 공유 호출", len(shared) == 1 and len(shared[0]) == 8 and shared[0][0].startswith("A001_cut_01_"), shared)

        # 상단 📥 전체 한 번에 다운
        n1 = len(downloads)
        pg.click("#shDlAll")
        for _ in range(24):
            if len(downloads) - n1 >= 8:
                break
            pg.wait_for_timeout(500)
        chk("📥 전체 한 번에 다운 (8장)", len(downloads) - n1 >= 8, downloads[n1:n1 + 10])

        check_overflow(pg, "2탭")
        pg.wait_for_timeout(800)
        cloud_items = fs_list(SHOP + "/items", token)
        cloud_share = fs_list(SHOP + "/share", token)
        chk("Firestore shops/dream-karrot-only/items 1건 · share 1건", len(cloud_items) == 1 and len(cloud_share) == 1,
            (len(cloud_items), len(cloud_share)))

        # ── 1번 탭 다시: 6장 → 9컷, 두 번째 상품 ─────────────────────
        pg.click(".tabs button[data-tab=capture]")
        pg.wait_for_timeout(250)
        pg.set_input_files("#stAlbum", [str(FX / ("g%d.jpg" % i)) for i in (1, 2, 3, 4, 5, 6)])
        pg.wait_for_function("window.__dk.cuts().length === 9 && window.__dk.photos().length === 6", timeout=20000)
        chk("사진 6장 → 9컷 분할", pg.evaluate("document.querySelectorAll('#stRGrid .rcard').length") == 9)
        chk("다음 품번 자동 A002", pg.evaluate("document.getElementById('stNoInput').value") == "A002")
        pg.fill("#stChest", "60")
        pg.fill("#stLen", "70")
        pg.fill("#stSize", "XL")
        pg.dispatch_event("#stSize", "input")
        pg.click("#stSave")
        pg.wait_for_function("window.__dk.state.tab === 'share' && window.__dk.share.items.length === 2", timeout=40000)
        pg.wait_for_timeout(700)
        it2 = [x for x in pg.evaluate("window.__dk.share.items") if x["no"] == "A002"][0]
        chk("2번째 상품: A002 · 9컷 · AI 상품명 노스페이스 눕시 패딩 · 사이즈 XL 유지",
            it2["n"] == 9 and it2["name"] == "노스페이스 눕시 패딩" and it2["size"] == "XL", (it2.get("n"), it2.get("name"), it2.get("size")))
        chk("2번째 카드 2장 표시", pg.evaluate("document.querySelectorAll('.scard').length") == 2)
        pg.screenshot(path=str(SHOTS / "03b_share_two_ko.png"), full_page=True)

        # ── 3. 3번 탭 · 🚚 당근 출고 v2 (사진 2장 → AI 5칸 → 출고지시서 → 완료·매출) ──
        pg.click(".tabs button[data-tab=kship]")
        pg.wait_for_selector("#ksNo")
        chk("시안 그대로 — 사진 2칸(① 상품 사진 · ② 수거 정보) + 번호 배지 1·2",
            pg.evaluate("document.querySelectorAll('#viewKship .dks-slot').length") == 2 and
            pg.evaluate("[...document.querySelectorAll('#viewKship .dks-slot .lbl')].map(e=>e.textContent).join('|')") == "상품 사진|수거 정보" and
            pg.evaluate("[...document.querySelectorAll('#viewKship .dks-slot .n')].map(e=>e.textContent).join('|')") == "1|2")
        chk("수정칸 5개 (품번 · 출고 날짜 · 수거번호 · 상품명 · 판매금액)",
            pg.evaluate("!!document.querySelector('#ksNo') && !!document.querySelector('#ksKdate') && !!document.querySelector('#ksDatePick') && !!document.querySelector('#ksKno') && !!document.querySelector('#ksName') && !!document.querySelector('#ksPrice')"))
        chk("AI 배지 4개(품번·수거번호·상품명·판매금액) · 🤖 자동으로 채움",
            pg.evaluate("document.querySelectorAll('#viewKship .dks-fld i.ai').length") == 4 and
            "자동으로 채움" in pg.evaluate("document.querySelector('.dks-ech').innerText"))
        chk("섹션 머리 🚚 당근 출고 · 오른쪽 '사진 2장 → 지시서' · 안내 한 줄",
            pg.evaluate("document.querySelector('.dks-sechead h2').textContent") == "🚚 당근 출고" and
            pg.evaluate("document.querySelector('.dks-sechead .right').textContent") == "사진 2장 → 지시서")
        # 📅 달력 — SVG 아이콘 + 버튼 위에 진짜 date 칸을 투명하게 덮었는지 (모바일에서 100% 열리게)
        geo = pg.evaluate("""() => {
          const cal = document.querySelector('.dks-cal');
          const inp = document.querySelector('#ksDatePick');
          if (!cal || !inp) return null;
          const a = cal.getBoundingClientRect(), b = inp.getBoundingClientRect();
          const st = getComputedStyle(inp), sc = getComputedStyle(cal);
          const w = Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left));
          const h = Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top));
          return { calW: Math.round(a.width), calH: Math.round(a.height), inpW: Math.round(b.width), inpH: Math.round(b.height),
                   cover: Math.round((w * h) / (a.width * a.height) * 100),
                   opacity: st.opacity, posInp: st.position, posCal: sc.position, type: inp.type, tag: cal.tagName,
                   inside: cal.contains(inp), svg: !!cal.querySelector('.dks-cal-ic svg'),
                   emoji: cal.textContent.indexOf('📅') >= 0 };
        }""")
        chk("📅 달력은 SVG 아이콘 (기기마다 다른 이모지 날짜 그림 아님)",
            geo is not None and geo["svg"] and not geo["emoji"], geo)
        chk("📅 버튼 위에 진짜 date 칸을 투명하게 덮음 (100% 덮음 · opacity 0 · absolute)",
            geo is not None and geo["type"] == "date" and geo["cover"] >= 98 and geo["opacity"] == "0" and
            geo["posCal"] == "relative" and geo["posInp"] == "absolute" and geo["inside"] and
            geo["calW"] >= 36 and geo["calH"] >= 38, geo)
        chk("📅 투명 달력 칸이 버튼 전체를 덮음 (탭 영역 100%)",
            geo is not None and geo["inpW"] >= geo["calW"] and geo["inpH"] >= geo["calH"], geo)
        _hit = pg.evaluate("""() => {
          const cal = document.querySelector('.dks-cal'); const a = cal.getBoundingClientRect();
          const el = document.elementFromPoint(a.left + a.width / 2, a.top + a.height / 2);
          return el ? (el.id || el.tagName) : '';
        }""")
        chk("📅 가운데를 누르면 투명 달력 칸이 탭을 받음 (elementFromPoint)", _hit == "ksDatePick", _hit)

        # 달력에서 고른 값 → #ksKdate 에 MM/DD 로 바로 반영
        pg.fill("#ksDatePick", "2026-12-20")
        pg.wait_for_timeout(350)
        chk("달력 입력 fill('2026-12-20') → #ksKdate 12/20",
            pg.input_value("#ksKdate") == "12/20", pg.input_value("#ksKdate"))
        pg.click("[data-dks=cal]")
        pg.wait_for_timeout(200)
        pg.fill("#ksKdate", "")
        pg.locator("#ksKdate").blur()
        pg.wait_for_timeout(150)
        pg.screenshot(path=str(SHOTS / "04_kship_form_ko.png"), full_page=True)
        check_overflow(pg, "3탭 폼")

        # 사진 2장(① 상품 사진 · ② 수거 정보) → AI 5칸 (품번까지)
        pg.set_input_files("#ksFile", [str(FX / "ks_product.jpg"), str(FX / "ks_pickup.jpg")])
        pg.wait_for_function("window.__dk.ks.form.ai === 'done'", timeout=20000)
        pg.wait_for_timeout(300)
        vals = (pg.input_value("#ksNo"), pg.input_value("#ksKdate"), pg.input_value("#ksKno"),
                pg.input_value("#ksName"), pg.input_value("#ksPrice"))
        chk("사진 2장 → AI 5칸: 품번 A013 · 12/18 · 당근 604D · 상품명 · 45,000",
            vals == ("A013", "12/18", "당근 604D", "하이드로젠 후드 패딩 L 베이지", "45,000"), vals)
        chk("🤖 AI가 사진 2장을 읽었어요 안내", "AI가 사진 2장을 읽었어요" in pg.evaluate("document.querySelector('.dks-aifill').innerText"),
            pg.evaluate("document.querySelector('.dks-aifill').innerText"))
        chk("두 사진이 1·2번 칸에 썸네일로 붙음",
            pg.evaluate("document.querySelectorAll('#viewKship .dks-slot img').length") == 2 and
            pg.evaluate("Math.min(...[...document.querySelectorAll('#viewKship .dks-slot img')].map(i=>i.naturalWidth))") > 50)
        chk("AI 호출 1회 · 사진 2장 · detail high",
            MOCK["extract"] == 1 and len([c for c in EXTRACT_CALLS[0]["messages"][1]["content"] if c.get("type") == "image_url"]) == 2 and
            all(c["image_url"].get("detail") == "high" for c in EXTRACT_CALLS[0]["messages"][1]["content"] if c.get("type") == "image_url"),
            MOCK)
        chk("AI 요청에 품번·출고 날짜·상품명·판매금액 지시 포함",
            all(s in EXTRACT_CALLS[0]["messages"][0]["content"] for s in ("no:", "kdate:", "kno:", "name:", "price:")), )
        chk("지시서 버튼 '📋 출고지시서 만들기' · 아래 안내 한 줄",
            pg.evaluate("document.querySelector('#ksSubmit').textContent") == "📋 출고지시서 만들기" and
            "1번(상품 사진)" in pg.evaluate("document.querySelector('.dks-dock .note').textContent"))
        # 수거 날짜 직접 입력 정리 (1218 → 12/18)
        pg.fill("#ksKdate", "1218")
        pg.locator("#ksKdate").blur()
        pg.wait_for_timeout(120)
        chk("출고 날짜 직접 입력 정리: 1218 → 12/18", pg.input_value("#ksKdate") == "12/18", pg.input_value("#ksKdate"))
        pg.fill("#ksKdate", "")
        pg.fill("#ksKdate", "12/18")
        pg.locator("#ksKdate").blur()
        pg.screenshot(path=str(SHOTS / "05_kship_filled_ko.png"), full_page=True)
        check_overflow(pg, "3탭 AI 채움")

        # 📋 출고지시서 만들기
        pg.click("#ksSubmit")
        pg.wait_for_function("window.__dk.ks.dispatches.length === 1", timeout=10000)
        pg.wait_for_timeout(250)
        d0 = pg.evaluate("window.__dk.ks.dispatches[0]")
        chk("출고지시서 1 생성 (품번 A013 · 당근 604D · 12/18 · 하이드로젠 · 45,000)",
            (d0["no"], d0["kno"], d0["kdate"], d0["name"], d0["price"]) ==
            ("A013", "당근 604D", "12/18", "하이드로젠 후드 패딩 L 베이지", 45000), d0)
        chk("등록 후 폼 접힘 (＋ 판매완료 등록 바)", pg.evaluate("!!document.querySelector('.dks-formbar')"))
        chk("지시서 카드 — 사진 썸네일·품번·상품명·판매금액·수거번호·출고 날짜·✅ 출고 완료·📤 카톡으로 보내기",
            pg.evaluate("!!document.querySelector('.dks-doc .dks-docphoto img')") and
            pg.evaluate("document.querySelector('.dks-doc .dks-bno').textContent") == "A013" and
            pg.evaluate("document.querySelector('.dks-doc .dks-docnm').textContent") == "하이드로젠 후드 패딩 L 베이지" and
            "45,000" in pg.evaluate("document.querySelector('.dks-doc .dks-docprice').innerText") and
            pg.evaluate("document.querySelector('.dks-doc .dks-dockno b').textContent") == "당근 604D" and
            "박스에 써주세요" in pg.evaluate("document.querySelector('.dks-doc .dks-dockno').innerText") and
            "12/18 (금)" in pg.evaluate("document.querySelector('.dks-doc .dks-cell').innerText") and
            pg.evaluate("document.querySelector('.dks-doc .dks-bdone').textContent") == "✅ 출고 완료" and
            pg.evaluate("document.querySelector('.dks-doc .dks-bkakao').textContent") == "📤 카톡으로 보내기")
        chk("지시서 카드 사진 = 1번(상품 사진)",
            pg.evaluate("(document.querySelector('.dks-doc .dks-docphoto img').getAttribute('src')||'').indexOf('data:image') === 0"))
        chk("수거번호가 카드에서 가장 큰 글씨 (16.5px 이상)",
            pg.evaluate("parseFloat(getComputedStyle(document.querySelector('.dks-doc .dks-dockno b')).fontSize)") >= 16)
        day_txt = pg.evaluate("document.querySelector('.dks-dayhead').innerText")
        chk("수거일별 묶음 — 12/18 (금) · 1건 · 45,000원",
            "수거일별" in day_txt and "12/18 (금)" in day_txt and "1건 · 45,000원" in day_txt, day_txt)
        pg.screenshot(path=str(SHOTS / "06_kship_sheet_ko.png"), full_page=True)
        check_overflow(pg, "3탭 지시서")

        # 📤 카톡으로 보내기 — 지시서 글 + 1번 상품 사진
        n_share = pg.evaluate("window.__shared.length")
        pg.click(".dks-doc [data-dks=kakao]")
        pg.wait_for_timeout(600)
        _txt = pg.evaluate("window.__sharedText[window.__sharedText.length-1] || ''")
        _files = pg.evaluate("JSON.stringify(window.__shared[window.__shared.length-1] || [])")
        chk("📤 카톡으로 보내기 — 상품 사진 1장 + 지시서 글(A013·당근 604D·45,000원)",
            pg.evaluate("window.__shared.length") == n_share + 1 and _files.count(".jpg") == 1 and
            "A013" in _txt and "당근 604D" in _txt and "45,000" in _txt, (_files, _txt))

        # 두 번째 판매 등록 (12/18 · A002 · 당근 152동)
        pg.click(".dks-formbar")
        pg.wait_for_selector("#ksNo")
        pg.set_input_files("#ksFile", [str(FX / "ks_product.jpg"), str(FX / "ks_pickup.jpg")])
        pg.wait_for_function("window.__dk.ks.form.ai === 'done' && window.__dk.ks.form.no === 'A002'", timeout=20000)
        pg.wait_for_timeout(200)
        chk("AI 자동 추출 2: A002 · 당근 152동 · 노스페이스 눕시 패딩 · 130,000",
            (pg.input_value("#ksNo"), pg.input_value("#ksKno"), pg.input_value("#ksName"), pg.input_value("#ksPrice")) ==
            ("A002", "당근 152동", "노스페이스 눕시 패딩", "130,000"),
            (pg.input_value("#ksNo"), pg.input_value("#ksKno"), pg.input_value("#ksName"), pg.input_value("#ksPrice")))
        pg.click("#ksSubmit")
        pg.wait_for_function("window.__dk.ks.dispatches.length === 2", timeout=10000)
        pg.wait_for_timeout(300)

        day_txt = pg.evaluate("document.querySelector('.dks-dayhead').innerText")
        chk("수거일 12/18 (금) 묶음 · 2건 · 175,000원", "2건 · 175,000원" in day_txt, day_txt)
        chk("지시서 카드 2장", pg.evaluate("document.querySelectorAll('.dks-doc').length") == 2)
        d1 = [x for x in pg.evaluate("window.__dk.ks.dispatches") if x["no"] == "A002"][0]
        chk("2번째 지시서가 2번 상품 다운 A002 와 연결(itemId)", d1.get("itemId") == it2["id"], (d1.get("itemId"), it2["id"]))

        # ↩️ 전단계 → 폼 복귀 값 유지 → 다시 지시서
        pg.locator(".dks-doc", has_text="당근 152동").locator("[data-dks=prev]").click()
        pg.wait_for_function("window.__dk.ks.dispatches.length === 1 && window.__dk.ks.form.open === true", timeout=8000)
        chk("↩️ 전단계: 등록 화면 복귀 (품번·수거번호·금액 유지)",
            pg.input_value("#ksNo") == "A002" and pg.input_value("#ksKno") == "당근 152동" and pg.input_value("#ksPrice") == "130,000")
        pg.click("#ksSubmit")
        pg.wait_for_function("window.__dk.ks.dispatches.length === 2", timeout=8000)
        pg.wait_for_timeout(250)

        # ✅ 출고 완료 1건 → 매출 합산 (2번 매칭 없는 A013 은 2번 탭 그대로)
        pg.locator(".dks-doc", has_text="당근 604D").locator("[data-dks=done]").click()
        pg.wait_for_function("window.__dk.ks.dispatches.length === 1 && window.__dk.ks.done.length === 1", timeout=8000)
        pg.wait_for_timeout(400)
        sales = pg.evaluate("window.__dk.ks.sales")
        chk("출고 완료 1건: 매출 45,000 합산 · 지시서에서 제거", sales["monthTotal"] == 45000 and
            pg.evaluate("window.__dk.ks.done[0].price") == 45000, sales)
        chk("A013 은 2번 상품과 매칭 없음 → 상품 다운 2건 유지", pg.evaluate("window.__dk.share.items.length") == 2,
            pg.evaluate("window.__dk.share.items.length"))

        # ✅ 출고 완료 2건 → 매출 175,000 · 연결된 2번 상품(A002) 비움 · 완료 탭 자동 전환
        pg.locator(".dks-doc [data-dks=done]").click()
        pg.wait_for_function("window.__dk.ks.dispatches.length === 0 && window.__dk.ks.done.length === 2", timeout=8000)
        pg.wait_for_timeout(500)
        pg.wait_for_function("window.__dk.share.items.length === 1 && window.__dk.share.items[0].no === 'A001'", timeout=15000)
        chk("연결된 2번 상품 다운 A002 비움 (A001만 남음)", pg.evaluate("window.__dk.share.items.length") == 1)
        chk("완료 탭 자동 전환", pg.evaluate("window.__dk.ks.sub") == "done")
        chk("완료 매출 175,000원 (2건)",
            pg.evaluate("document.querySelector('.dks-sumnum').innerText").replace(" ", "").startswith("175,000") and
            "2건" in pg.evaluate("document.querySelector('.dks-cnt').innerText"),
            pg.evaluate("document.querySelector('.dks-sumnum').innerText"))
        chk("총 판매 금액 175,000원 · 월 누적",
            "175,000원" in pg.evaluate("document.querySelector('.dks-sumtotal b').innerText") and
            "월 누적" in pg.evaluate("document.querySelector('.dks-sumtotal').innerText"))
        chk("완료 내역 개별 금액 +45,000원 / +130,000원",
            pg.evaluate("[...document.querySelectorAll('.dks-drow .dks-amt')].map(e=>e.innerText.replace(/\\s/g,'')).join(',')") == "+45,000원,+130,000원")
        chk("완료 후 빈 상태 안내 (출고 완료!)", "출고 완료!" in pg.evaluate("document.querySelector('.dks-empty').innerText"))
        pg.screenshot(path=str(SHOTS / "07_kship_done_ko.png"), full_page=True)
        check_overflow(pg, "3탭 완료")

        # 🧹 완료 내역 비우기 → 총 판매 금액 유지
        pg.click("[data-dks=clear]")
        pg.wait_for_function("window.__dk.ks.done.length === 0", timeout=5000)
        pg.wait_for_timeout(200)
        _sn = pg.evaluate("document.querySelector('.dks-sumnum') ? document.querySelector('.dks-sumnum').innerText : 'none'")
        _st = pg.evaluate("document.querySelector('.dks-sumtotal b') ? document.querySelector('.dks-sumtotal b').innerText : 'none'")
        chk("🧹 완료 내역 비우기 (완료 매출 0 · 총 판매 금액 유지 175,000원)",
            _sn.replace(" ", "").startswith("0") and "175,000원" in _st, (_sn, _st))
        # 🗑️ 매출 초기화
        pg.click("[data-dks=reset]")
        pg.wait_for_timeout(300)
        chk("🗑️ 매출 초기화 → 총 판매 금액 0원", "0원" in pg.evaluate("document.querySelector('.dks-sumtotal b').innerText"),
            pg.evaluate("document.querySelector('.dks-sumtotal b').innerText"))

        # 🗑 삭제 (수동 입력 1건 만들고 지우기)
        pg.click("[data-dks=sub][data-v=list]")
        pg.wait_for_timeout(200)
        if pg.evaluate("!!document.querySelector('.dks-formbar')"):
            pg.click(".dks-formbar")
        pg.wait_for_selector("#ksNo")
        chk("지시서가 비면 '출고 대기 없음' 안내", "출고 대기 없음" in pg.evaluate("document.querySelector('.dks-emptybox').innerText"))
        pg.fill("#ksNo", "A099")
        pg.fill("#ksKno", "당근 999동")
        pg.fill("#ksKdate", "12/19")
        pg.fill("#ksName", "수동 테스트 니트")
        pg.fill("#ksPrice", "5000")
        pg.click("#ksSubmit")
        pg.wait_for_function("window.__dk.ks.dispatches.length === 1", timeout=8000)
        chk("출고지시서 수동 등록 (12/19 · A099 · 5,000)",
            pg.evaluate("window.__dk.ks.dispatches[0].kdate") == "12/19" and
            pg.evaluate("window.__dk.ks.dispatches[0].no") == "A099" and
            pg.evaluate("window.__dk.ks.dispatches[0].price") == 5000)
        pg.locator(".dks-doc [data-dks=del]").click()
        pg.wait_for_function("window.__dk.ks.dispatches.length === 0", timeout=5000)
        chk("🗑 삭제 → 지시서 비움", pg.evaluate("window.__dk.ks.dispatches.length") == 0)

        # ── 4. 3개 언어 전환 ────────────────────────────────────────
        pg.click(".tabs button[data-tab=capture]")
        pg.click("#langBar button[data-lang=th]")
        pg.wait_for_timeout(300)
        chk("태국어 전환: 탭명 ถ่าย·แยกภาพ|ดาวน์โหลดสินค้า|ส่งของ",
            pg.evaluate("document.documentElement.lang") == "th" and
            pg.evaluate("[...document.querySelectorAll('.tabs button .tl')].map(e=>e.textContent).join('|')") == "ถ่าย·แยกภาพ|ดาวน์โหลดสินค้า|ส่งของ")
        chk("태국어 1탭 문구 (ถ่ายด้วยกล้อง)", "ถ่ายด้วยกล้อง" in pg.evaluate("document.body.innerText"))
        check_overflow(pg, "1탭 태국어")
        pg.screenshot(path=str(SHOTS / "08_capture_th.png"), full_page=True)
        pg.click("#langBar button[data-lang=en]")
        pg.wait_for_timeout(300)
        chk("영어 전환: 탭명 Shoot·Split|Downloads|Karrot Ship",
            pg.evaluate("document.documentElement.lang") == "en" and
            pg.evaluate("[...document.querySelectorAll('.tabs button .tl')].map(e=>e.textContent).join('|')") == "Shoot·Split|Downloads|Karrot Ship")
        check_overflow(pg, "1탭 영어")
        pg.screenshot(path=str(SHOTS / "09_capture_en.png"), full_page=True)
        pg.click("#langBar button[data-lang=ko]")
        pg.wait_for_timeout(250)
        chk("한국어 복귀", pg.evaluate("document.documentElement.lang") == "ko")

        pg.click(".tabs button[data-tab=kship]")
        pg.wait_for_timeout(200)
        if pg.evaluate("!document.querySelector('.dks-sumcard') && !!document.querySelector('[data-dks=sub][data-v=done]')"):
            pg.click("[data-dks=sub][data-v=done]")
            pg.wait_for_timeout(200)
        pg.click("#langBar button[data-lang=th]")
        pg.wait_for_timeout(300)
        chk("3탭 태국어 (ยอดขาย)", "ยอดขาย" in pg.evaluate("document.getElementById('viewKship').innerText"))
        check_overflow(pg, "3탭 태국어")
        pg.screenshot(path=str(SHOTS / "10_kship_th.png"), full_page=True)
        # 태국어 등록 폼 — 사진 칸·5칸·안내까지 번역 확인
        pg.click("[data-dks=sub][data-v=list]")
        pg.wait_for_timeout(200)
        if pg.evaluate("!!document.querySelector('.dks-formbar')"):
            pg.click(".dks-formbar")
        pg.wait_for_timeout(250)
        _th = pg.evaluate("document.getElementById('viewKship').innerText")
        chk("3탭 태국어 폼 — รูปสินค้า · ข้อมูลรับของ · รหัส · วันที่ส่ง · รหัสรับของ · ชื่อสินค้า · ราคาขาย + 안내 번역",
            all(w in _th for w in ("รูปสินค้า", "ข้อมูลรับของ", "รหัส", "วันที่ส่ง", "รหัสรับของ", "ชื่อสินค้า", "ราคาขาย",
                                   "แก้เฉพาะช่องที่ผิด", "AI จะเติม 5 ช่อง", "สร้างใบสั่งส่ง")), _th[:300])
        check_overflow(pg, "3탭 태국어 폼")
        pg.screenshot(path=str(SHOTS / "10b_kship_form_th.png"), full_page=True)
        pg.click("#langBar button[data-lang=en]")
        pg.wait_for_timeout(300)
        _en = pg.evaluate("document.getElementById('viewKship').innerText")
        chk("3탭 영어 폼 — Product photo · Pickup info · Sale amount · Create dispatch sheet",
            all(w in _en for w in ("Product photo", "Pickup info", "Sale amount", "Create dispatch sheet", "Fix only what is wrong")), _en[:300])
        pg.screenshot(path=str(SHOTS / "10c_kship_form_en.png"), full_page=True)
        check_overflow(pg, "3탭 영어")
        pg.click("#langBar button[data-lang=ko]")
        pg.wait_for_timeout(200)

        html_all = pg.content() + pg.evaluate("document.body.innerText")
        chk("금지 문구 0건(최종 화면)", not any(w in html_all for w in BANNED))

        # 앱 파일 전체에 금지 문구 0건 (문서·도구 포함)
        repo_texts = []
        for f in ROOT.rglob("*"):
            if not f.is_file():
                continue
            rel = f.relative_to(ROOT).as_posix()
            if rel.startswith(".git/") or rel.startswith("_test/fixtures/") or rel.startswith("_test/shots/") or \
                    rel.startswith("_test/_dl") or f.suffix.lower() in (".png", ".jpg", ".ttf") or rel == "_test/smoke1.png":
                continue
            repo_texts.append((rel, f.read_text(encoding="utf-8", errors="ignore")))
        hits = [rel for rel, txt in repo_texts if any(w in txt for w in BANNED)]
        chk("앱 전체 파일에 금지 문구 0건 (" + str(len(repo_texts)) + "개 파일)", not hits, hits)

        # ── 5. 콘솔 에러·Firestore 정리 확인 ─────────────────────────
        pg.wait_for_timeout(1000)
        chk("콘솔 에러 0건", len(console_errors) == 0, console_errors[:5])
        chk("페이지 에러 0건", len(page_errors) == 0, page_errors[:5])

        cloud_disp = fs_list(SHOP + "/dispatches", token)
        cloud_done = fs_list(SHOP + "/done", token)
        cloud_share = fs_list(SHOP + "/share", token)
        cloud_items = fs_list(SHOP + "/items", token)
        sales_doc = fs_req("GET", "shops/%s/sales/main" % SHOP, token)
        month_total = ((sales_doc.get("fields") or {}).get("monthTotal") or {}).get("integerValue")
        chk("Firestore: 지시서·완료 비워짐 · 상품 다운은 A001 1건", len(cloud_disp) == 0 and len(cloud_done) == 0 and len(cloud_share) == 1,
            (len(cloud_disp), len(cloud_done), len(cloud_share)))
        chk("Firestore: 품번 기록(items) 2건", len(cloud_items) == 2, len(cloud_items))
        chk("Firestore: sales/main 매출 초기화(0) 반영", str(month_total) == "0", sales_doc)
        after_dream = sorted(d["name"] for d in fs_list("dream/items", token))
        chk("기존 shops/dream 데이터 무변경", before_dream == after_dream, (len(before_dream), len(after_dream)))

        ctx.close()
        b.close()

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
