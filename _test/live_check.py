"""🥕 드림 당근셀러 — 라이브 URL 읽기 전용 검증 (390×844)
   실행: LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu python3 work/dream-karrot-only-pwa/_test/live_check.py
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
BANNED = ["\ubc88\uc7a5", "\ubc88\uac1c\uc7a5\ud130", "\ubc88\uac1c", "bun" + "jang", "Bun" + "jang"]

PASS, FAIL = [], []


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


def main():
    st, _, body = http(URL)
    chk("라이브 index.html HTTP 200", st == 200, st)
    local_md5 = hashlib.md5((ROOT / "index.html").read_bytes()).hexdigest()
    live_md5 = hashlib.md5(body).hexdigest()
    chk("서빙된 index.html = 로컬과 동일(md5)", local_md5 == live_md5, (local_md5, live_md5))
    for f, ct in (("manifest.webmanifest", "manifest"), ("sw.js", "javascript"), ("icon-180.png", "image"),
                  ("icon-192.png", "image"), ("icon-512.png", "image"), ("NotoSansThai.ttf", "font")):
        s, h, b = http(URL + f)
        chk("라이브 %s HTTP 200 (%s)" % (f, ct), s == 200 and len(b) > 100, (s, h.get("Content-Type")))
    s, h, _ = http(URL + "manifest.webmanifest")
    man = json.loads((ROOT / "manifest.webmanifest").read_text())
    chk("manifest name 🥕 드림 당근셀러 · theme #0F5132", man["name"] == "🥕 드림 당근셀러" and man["theme_color"] == "#0F5132")

    console_errors, page_errors = [], []
    overflow = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                            is_mobile=True, has_touch=True, locale="ko-KR", timezone_id="Asia/Seoul")
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: page_errors.append(str(e)))
        pg.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
        pg.goto(URL, wait_until="domcontentloaded")
        pg.wait_for_function("window.__dk && window.__dk.cloud.state === 'live'", timeout=30000)
        pg.wait_for_function("window.__dk.aiKey && window.__dk.aiKey().length > 10", timeout=15000)
        pg.wait_for_timeout(800)

        chk("라이브 제목 🥕 드림 당근셀러", pg.title() == "🥕 드림 당근셀러", pg.title())
        chk("라이브 상단 헤더/로고", pg.evaluate("document.querySelector('header.top h1').textContent") == "드림 당근셀러")
        top_bg = pg.evaluate("getComputedStyle(document.querySelector('header.top')).backgroundImage")
        chk("라이브 딥 에메랄드 그린 테마", "15, 81, 50" in top_bg or "20, 108, 67" in top_bg, top_bg)
        chk("라이브 클라우드 동기화 배지", "클라우드 동기화됨" in pg.evaluate("document.querySelector('#cloudBar').innerText"))
        chk("라이브 하단 3탭", pg.evaluate("[...document.querySelectorAll('#tabs .tab .tl')].map(e=>e.textContent).join('|')") == "촬영·분할|상품 다운|당근 출고")
        chk("라이브 아이폰 홈 화면 추가 배너", "아이폰 홈 화면에 추가" in pg.evaluate("document.querySelector('#a2hsBar').innerText"))

        # 서비스워커 등록 확인
        try:
            sw_ok = pg.evaluate("""async () => {
              if (!('serviceWorker' in navigator)) return 'no-sw';
              const reg = await Promise.race([navigator.serviceWorker.ready, new Promise(r => setTimeout(() => r(null), 8000))]);
              if (!reg) return 'timeout';
              const keys = await caches.keys();
              return keys.join(',');
            }""")
        except Exception as e:
            sw_ok = "err " + str(e)
        chk("서비스워커 등록 + 캐시 생성", "dream-karrot-only" in str(sw_ok), sw_ok)

        def ov(label):
            r = pg.evaluate("""() => { const de=document.documentElement; return {sw:de.scrollWidth, cw:de.clientWidth}; }""")
            ok = r["sw"] <= 390 and r["cw"] <= 390
            if not ok:
                overflow.append((label, r))
            chk("라이브 가로 넘침 없음 (" + label + ")", ok, r)

        ov("1탭")
        pg.screenshot(path=str(SHOTS / "live_01_capture_ko.png"), full_page=True)

        pg.click("#tabs button[data-tab=download]")
        pg.wait_for_timeout(250)
        chk("라이브 2탭 빈 상태", "아직 올린 상품이 없어요" in pg.evaluate("document.querySelector('#main').innerText"))
        ov("2탭")
        pg.screenshot(path=str(SHOTS / "live_02_download_ko.png"), full_page=True)

        pg.click("#tabs button[data-tab=dispatch]")
        pg.wait_for_timeout(250)
        chk("라이브 3탭 판매완료 등록 폼", pg.evaluate("!!document.querySelector('#ksKno') && !!document.querySelector('#ksKdate') && !!document.querySelector('button[data-act=ks-cal]')"))
        ov("3탭")
        pg.screenshot(path=str(SHOTS / "live_03_dispatch_ko.png"), full_page=True)

        pg.click("#langSwitch button[data-lang=th]")
        pg.wait_for_timeout(250)
        chk("라이브 태국어 전환", pg.evaluate("document.documentElement.lang") == "th")
        ov("3탭 태국어")
        pg.screenshot(path=str(SHOTS / "live_04_dispatch_th.png"), full_page=True)
        pg.click("#langSwitch button[data-lang=en]")
        pg.wait_for_timeout(250)
        chk("라이브 영어 전환", pg.evaluate("document.documentElement.lang") == "en")
        ov("3탭 영어")
        pg.click("#langSwitch button[data-lang=ko]")
        pg.wait_for_timeout(200)

        html_all = pg.content() + pg.evaluate("document.body.innerText")
        chk("라이브 금지 문구 0건", not any(w in html_all for w in BANNED))
        chk("라이브 콘솔 에러 0건", len(console_errors) == 0, console_errors[:5])
        chk("라이브 페이지 에러 0건", len(page_errors) == 0, page_errors[:5])

        # 데이터는 하나도 만들지 않았는지 확인 (읽기 전용)
        st = pg.evaluate("({items: window.__dk.state.items.length, work: window.__dk.state.work.length, disp: window.__dk.state.dispatches.length, done: window.__dk.state.done.length})")
        chk("라이브 읽기 전용 (작업 데이터 생성 0건)", st == {"items": 0, "work": 0, "disp": 0, "done": 0}, st)
        ctx.close()
        b.close()

    print("\n=== LIVE RESULT ===")
    print("PASS", len(PASS), "FAIL", len(FAIL))
    if FAIL:
        print("FAILED:", FAIL)
    if overflow:
        print("OVERFLOW:", overflow)


if __name__ == "__main__":
    main()
