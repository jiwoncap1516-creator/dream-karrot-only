"""🥕 드림 당근셀러 — 라이브 URL 읽기 전용 검증 (390×844)
   실행: LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu python3 work/dream-karrot-only-pwa/_test/live_check.py
   — 작업 데이터를 만들지 않는다. 앱을 열면 생기는 기기 등록(meta/main)만 확인 후 지운다.
"""
import hashlib
import json
import pathlib
import urllib.request
import urllib.error
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
SHOTS = ROOT / "_test" / "shots"
SHOTS.mkdir(exist_ok=True)
URL = "https://jiwoncap1516-creator.github.io/dream-karrot-only/"
BANNED = ["\ubc88\uc7a5", "\ubc88\uac1c\uc7a5\ud130", "\ubc88\uac1c", "bun" + "jang", "Bun" + "jang", "\ud53c\ud074"]

PASS, FAIL = [], []

SRV_KEY = "AIzaSyCoZde-lypuS1SPmrItZVVDjgeOl_7FV0A"
PROJECT = "dream-karrot-shop"
SHOP = "dream-karrot-only"
DOCS = "https://firestore.googleapis.com/v1/projects/%s/databases/(default)/documents/" % PROJECT


def chk(name, ok, extra=""):
    if ok:
        PASS.append(name)
        print("OK   " + name)
    else:
        FAIL.append(name)
        print("FAIL " + name + (" :: " + str(extra)[:300] if extra else ""))


def http(url, method="GET"):
    req = urllib.request.Request(url, method=method)
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, {}, b""


def _post(url, data):
    req = urllib.request.Request(url, data=json.dumps(data).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.load(r)


def fs_token():
    return _post("https://identitytoolkit.googleapis.com/v1/accounts:signUp?key=" + SRV_KEY,
                 {"returnSecureToken": True})["idToken"]


def fs_list(path, token):
    out = []
    req = urllib.request.Request(DOCS + "shops/%s?pageSize=100" % path,
                                 headers={"Authorization": "Bearer " + token})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            out = json.load(r).get("documents", [])
    except urllib.error.HTTPError:
        pass
    return out


def fs_delete(path, token):
    req = urllib.request.Request(DOCS + path, method="DELETE",
                                 headers={"Authorization": "Bearer " + token})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


def main():
    st, _, body = http(URL)
    chk("라이브 index.html HTTP 200", st == 200, st)
    local_md5 = hashlib.md5((ROOT / "index.html").read_bytes()).hexdigest()
    live_md5 = hashlib.md5(body).hexdigest()
    chk("서빙된 index.html = 로컬과 동일(md5)", local_md5 == live_md5, (local_md5, live_md5))
    live_txt = body.decode("utf-8", "ignore")
    chk("라이브 index.html 타사 거래처 문구 0건", not any(w in live_txt for w in BANNED),
        [w for w in BANNED if w in live_txt])
    chk("라이브 index.html 에 v29 분할 엔진 포함 (planCuts·buildCuts·shareWrite·ksComplete)",
        all(s in live_txt for s in ("function planCuts(", "async function buildCuts(", "function shareWrite(", "function ksComplete(")))
    chk("라이브 index.html 에 단계축소·콤팩트·달력 수정 포함",
        all(s in live_txt for s in ("① 사진", "③ 상품 다운으로 올리기", "'scard compact'", "dks-datein", 'class="dks-cal"')))
    chk("라이브 index.html 에 당근 출고 v2 (사진 2장 → AI 5칸 → 지시서 · 카톡)",
        all(s in live_txt for s in ("dks-photocard", "dks-editcard", "dks-hintline", "ksKakao", "dks-dockno", "dks-bdone")))
    for f, ct in (("manifest.webmanifest", "manifest"), ("sw.js", "javascript"), ("icon-180.png", "image"),
                  ("icon-192.png", "image"), ("icon-512.png", "image"), ("NotoSansThai.ttf", "font")):
        s, h, b = http(URL + f)
        chk("라이브 %s HTTP 200 (%s)" % (f, ct), s == 200 and len(b) > 100, (s, h.get("Content-Type")))
    s, h, _ = http(URL + "manifest.webmanifest")
    man = json.loads((ROOT / "manifest.webmanifest").read_text())
    chk("manifest 이름 🥕 드림 당근셀러 · theme #0F5132", man["name"] == "🥕 드림 당근셀러" and man["theme_color"] == "#0F5132")
    s, _, swb = http(URL + "sw.js")
    chk("sw.js 캐시 버전 v4", b"dream-karrot-only-v4" in swb)

    console_errors, page_errors, overflow = [], [], []
    token = fs_token()
    before_dream = sorted(d["name"] for d in fs_list("dream/items", token))

    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                            is_mobile=True, has_touch=True, locale="ko-KR", timezone_id="Asia/Seoul")
        ctx.route("https://api.openai.com/**", lambda r: r.abort())
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: page_errors.append(str(e)))
        pg.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
        pg.goto(URL, wait_until="domcontentloaded")
        pg.wait_for_function("window.__dk && window.__dk.sync.mode === 'live'", timeout=30000)
        pg.wait_for_function("window.__dk.readAIKey && window.__dk.readAIKey().length > 10", timeout=15000)
        pg.wait_for_timeout(800)

        chk("라이브 제목 🥕 드림 당근셀러", pg.title() == "🥕 드림 당근셀러", pg.title())
        chk("라이브 상단 헤더/로고", pg.evaluate("document.querySelector('header.top h1').textContent") == "🥕 드림 당근셀러" and
            pg.evaluate("!!document.querySelector('header.top .logo')"))
        top_bg = pg.evaluate("getComputedStyle(document.querySelector('header.top')).backgroundImage")
        chk("라이브 딥 에메랄드 그린 테마", "15, 81, 50" in top_bg or "20, 108, 67" in top_bg, top_bg)
        chk("라이브 3탭", pg.evaluate("[...document.querySelectorAll('.tabs button .tl')].map(e=>e.textContent).join('|')") == "촬영·분할|상품 다운|당근 출고")
        chk("라이브 클라우드 연결 (shops/dream-karrot-only)", pg.evaluate("window.__dk.sync.mode") == "live")
        chk("공용 OpenAI 키 로드", pg.evaluate("window.__dk.readAIKey().length") > 10)
        chk("1번 탭: 4~5장→8컷 안내 · 가단·총장·사이즈·품번 칸",
            "5장 8컷" in pg.evaluate("document.getElementById('stPHint').textContent") and
            pg.evaluate("!!document.querySelector('#stChest') && !!document.querySelector('#stLen') && !!document.querySelector('#stSize') && !!document.querySelector('#stNoInput')"))
        _heads = pg.evaluate("[...document.querySelectorAll('#viewCapture .card-head h2')].map(e=>e.textContent).join('|')")
        chk("라이브 1번 탭 단계 3개 (① 사진 | ② 가단·총장·사이즈·품번 | ③ 상품 다운으로 올리기)",
            _heads == "① 사진|② 가단 · 총장 · 사이즈 · 품번|③ 상품 다운으로 올리기", _heads)
        chk("라이브 1번 탭: 1초 자동분할·화질·누끼·스위치 화면에 없음",
            pg.evaluate("""() => {
              const vis = el => { if (!el) return false; const r = el.getBoundingClientRect(); return r.width > 1 && r.height > 1; };
              return !vis(document.querySelector('#stSplit')) && !vis(document.querySelector('#stQuality')) &&
                     !vis(document.querySelector('#stNukki')) && !vis(document.querySelector('#stStampNo')) &&
                     !document.querySelector('#viewCapture .switch-row') && !!document.querySelector('#viewCapture .splittools[hidden]');
            }"""))
        chk("금지 문구 0건(라이브 1탭)", not any(w in (pg.content() + pg.evaluate("document.body.innerText")) for w in BANNED))
        overflow.append(pg.evaluate("document.documentElement.scrollWidth <= 390 && document.body.scrollWidth <= 390"))
        pg.screenshot(path=str(SHOTS / "live_01_capture_ko.png"), full_page=True)

        pg.click(".tabs button[data-tab=share]")
        pg.wait_for_timeout(500)
        chk("라이브 2탭 상품 다운 (전체 다운·카톡 공유·빈 상태)",
            pg.evaluate("!document.getElementById('viewShare').hidden") and
            "전체 한 번에 다운" in pg.evaluate("document.getElementById('viewShare').innerText") and
            "카톡 공유" in pg.evaluate("document.getElementById('viewShare').innerText"))
        overflow.append(pg.evaluate("document.documentElement.scrollWidth <= 390 && document.body.scrollWidth <= 390"))
        pg.screenshot(path=str(SHOTS / "live_02_share_ko.png"), full_page=True)

        pg.click(".tabs button[data-tab=kship]")
        pg.wait_for_timeout(500)
        chk("라이브 3탭 당근 출고 v2 — 사진 2칸(상품 사진·수거 정보) + 수정칸 5개",
            pg.evaluate("!document.getElementById('viewKship').hidden") and
            pg.evaluate("[...document.querySelectorAll('#viewKship .dks-slot .lbl')].map(e=>e.textContent).join('|')") == "상품 사진|수거 정보" and
            pg.evaluate("!!document.querySelector('#ksNo') && !!document.querySelector('#ksKno') && !!document.querySelector('#ksKdate') && !!document.querySelector('[data-dks=cal]') && !!document.querySelector('#ksName') && !!document.querySelector('#ksPrice')"))
        chk("라이브 3탭 — 안내 한 줄 · 📋 출고지시서 만들기 · AI 배지 4개",
            "AI가 5칸을 채워요" in pg.evaluate("document.querySelector('.dks-hintline').innerText") and
            pg.evaluate("document.querySelector('#ksSubmit').textContent") == "📋 출고지시서 만들기" and
            pg.evaluate("document.querySelectorAll('#viewKship .dks-fld i.ai').length") == 4)
        _geo = pg.evaluate("""() => {
          const cal = document.querySelector('.dks-cal'), inp = document.querySelector('#ksDatePick');
          if (!cal || !inp) return null;
          const a = cal.getBoundingClientRect(), b = inp.getBoundingClientRect(), st = getComputedStyle(inp);
          const w = Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left));
          const h = Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top));
          return { cover: Math.round((w * h) / (a.width * a.height) * 100), opacity: st.opacity, type: inp.type, calW: Math.round(a.width) };
        }""")
        chk("라이브 📅 달력: 진짜 date 칸이 버튼 전체를 투명하게 덮음",
            _geo is not None and _geo["type"] == "date" and _geo["cover"] >= 98 and _geo["opacity"] == "0" and _geo["calW"] >= 36, _geo)
        overflow.append(pg.evaluate("document.documentElement.scrollWidth <= 390 && document.body.scrollWidth <= 390"))
        chk("라이브 3탭 금지 문구 0건", not any(w in (pg.content() + pg.evaluate("document.body.innerText")) for w in BANNED))
        pg.screenshot(path=str(SHOTS / "live_03_kship_ko.png"), full_page=True)

        pg.click("#langBar button[data-lang=th]")
        pg.wait_for_timeout(300)
        chk("라이브 태국어 전환", pg.evaluate("document.documentElement.lang") == "th" and
            pg.evaluate("document.querySelector('.tabs button[data-tab=kship] .tl').textContent") == "ส่งของ")
        pg.click(".tabs button[data-tab=capture]")
        pg.wait_for_timeout(300)
        overflow.append(pg.evaluate("document.documentElement.scrollWidth <= 390 && document.body.scrollWidth <= 390"))
        pg.screenshot(path=str(SHOTS / "live_04_capture_th.png"), full_page=True)
        pg.click("#langBar button[data-lang=ko]")
        pg.wait_for_timeout(200)

        # 서비스워커 등록 (이미 등록된 경우 포함)
        try:
            sw_ok = pg.evaluate("""async () => {
              if (!('serviceWorker' in navigator)) return 'no-sw';
              const reg = await Promise.race([navigator.serviceWorker.ready, new Promise(r => setTimeout(() => r(null), 8000))]);
              if (!reg) return 'timeout';
              const keys = await caches.keys();
              return keys.join(',');
            }""")
            chk("서비스워커 등록 · 캐시 dream-karrot-only-v4", "dream-karrot-only-v4" in str(sw_ok), sw_ok)
        except Exception as e:
            chk("서비스워커 등록 · 캐시 dream-karrot-only-v4", False, str(e)[:120])

        chk("라이브 가로 넘침 0건", all(overflow), overflow)
        chk("라이브 콘솔 에러 0건", len(console_errors) == 0, console_errors[:5])
        chk("라이브 페이지 에러 0건", len(page_errors) == 0, page_errors[:5])

        # 작업 데이터가 생기지 않았는지
        chk("라이브에서 작업 데이터 생성 0건 (items/share/dispatches/done)",
            all(len(fs_list(SHOP + "/" + c, token)) == 0 for c in ("items", "share", "dispatches", "done")))
        after_dream = sorted(d["name"] for d in fs_list("dream/items", token))
        chk("기존 shops/dream 데이터 무변경", before_dream == after_dream, (len(before_dream), len(after_dream)))
        ctx.close()
        b.close()

    # 라이브 열기가 남긴 기기 등록(meta/main) 정리
    print("cleanup meta/main:", fs_delete("shops/%s/meta/main" % SHOP, token))

    print("\n=== RESULT ===")
    print("PASS", len(PASS), "FAIL", len(FAIL))
    if FAIL:
        print("FAILED:", FAIL)
    if console_errors:
        print("CONSOLE ERRORS:", console_errors[:5])
    if page_errors:
        print("PAGE ERRORS:", page_errors[:5])


if __name__ == "__main__":
    main()
