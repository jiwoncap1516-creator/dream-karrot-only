"""🥕 드림 당근셀러 v14 — 라이브 읽기 전용 검증 (390×844 · 320px · 로그인 화면 · 다중 셀러)

   · GitHub Pages 에 실제로 올라간 파일(index.html · sw.js)이 로컬과 같은지 md5 로 맞춰 본다.
   · Firestore 쓰기 채널(/Write/channel · Commit · batchWrite)은 전부 막아 운영 데이터를 절대 건드리지 않는다(읽기만).
   · 확인: sw 캐시 dream-karrot-only-v14 · 라이브 로그인 화면(시안 문구 · 금지 문구 0 · 넘침 0 · 390/320 스크린샷) ·
           입장 전 Firestore 요청 0 · 읽기 전용 로그인(김민태 · 4545) 시도 →
           성공하면 앱(김민태 · dream-karrot-only · shops/dream-karrot-only) 표시 확인 · 실패(연결 제한)하면 오류 안내만 확인 ·
           운영 데이터 앞뒤 동일 · 페이지 쓰기 통과 0 · 콘솔·페이지 오류 0

   실행: LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu \\
         python3 work/dream-karrot-only-pwa/_test/live_v14_readonly.py
"""
import hashlib
import json
import os
import pathlib
import re
import time
import urllib.request
import urllib.error
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
SHOTS = ROOT / "_test" / "shots"
SHOTS.mkdir(exist_ok=True)

URL = "https://jiwoncap1516-creator.github.io/dream-karrot-only/"
SW_VER = "dream-karrot-only-v14"
PROJECT = "dream-karrot-shop"
SHOP = "dream-karrot-only"
REG_DOC = "shops/dream-karrot-only/config/sellers"
BAN = re.compile("번장|번개장터|번개|피클|pickle", re.I)
FB_CONF = {
    "apiKey": "AIzaSyBCHp7YWGhFD3lV7tHjDM5MMXDvDSv_nP4",
    "authDomain": "dream-karrot-shop.firebaseapp.com",
    "projectId": "dream-karrot-shop",
    "storageBucket": "dream-karrot-shop.firebasestorage.app",
    "messagingSenderId": "388518468471",
    "appId": "1:388518468471:web:f8d5f901ca38d6f3369f72",
}

LIB = ":".join(p for p in ["/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu", "/workspace/.pwlibs/root/usr/lib"] if os.path.isdir(p))
if LIB:
    os.environ["LD_LIBRARY_PATH"] = LIB

WRITE_SEEN = []
FS_SEEN = []
PASS, FAIL = [], []


def chk(name, ok, extra=""):
    if ok:
        PASS.append(name)
        print("OK   " + name)
    else:
        FAIL.append(name)
        print("FAIL " + name + (" :: " + str(extra)[:400] if extra else ""))


def http(url):
    try:
        with urllib.request.urlopen(url + ("&" if "?" in url else "?") + "cb=%d" % int(time.time() * 1000), timeout=30) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, b""


def fs_guard(route):
    u = route.request.url
    is_write = ("/Write/channel" in u or "Commit" in u or "batchWrite" in u or ":commit" in u
                or "google.firestore.v1.Firestore/Write" in u)
    FS_SEEN.append((route.request.method, u[:90], is_write))
    if is_write:
        WRITE_SEEN.append(u[:110])
        return route.abort()
    return route.continue_()


READ_JS = """(async () => {
  try {
    const appM = await import('https://www.gstatic.com/firebasejs/11.10.0/firebase-app.js');
    const authM = await import('https://www.gstatic.com/firebasejs/11.10.0/firebase-auth.js');
    const fsM = await import('https://www.gstatic.com/firebasejs/11.10.0/firebase-firestore.js');
    const app = (appM.getApps && appM.getApps().length) ? appM.getApp() : appM.initializeApp(%s);
    const auth = authM.getAuth(app);
    try { if (!auth.currentUser) await authM.signInAnonymously(auth); } catch (e) {}
    const db = fsM.getFirestore(app);
    const out = {ok: true};
    const md = await fsM.getDoc(fsM.doc(db,'shops','dream-karrot-only','meta','main'));
    out.meta = md.exists() ? md.data() : null;
    const sd = await fsM.getDoc(fsM.doc(db,'shops','dream-karrot-only','config','sellers'));
    out.sellers = sd.exists() ? sd.data() : null;
    for (const col of ['items', 'share', 'dispatches', 'done']) {
      const qs = await fsM.getDocs(fsM.collection(db,'shops','dream-karrot-only',col));
      out[col] = qs.size;
    }
    const items = [];
    const qs2 = await fsM.getDocs(fsM.collection(db,'shops','dream-karrot-only','items'));
    qs2.forEach(d => { const o = d.data(); items.push({id: d.id, no: o.no, name: o.name, updatedAt: o.updatedAt}); });
    out.itemList = items;
    return out;
  } catch (e) { return {ok: false, err: String(e)}; }
})()""" % json.dumps(FB_CONF)


def read_snapshot(b):
    ctx = b.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR", service_workers="block")
    pg = ctx.new_page()
    pg.goto(URL + "?v=14", wait_until="domcontentloaded")
    pg.wait_for_timeout(700)
    res = pg.evaluate(READ_JS)
    ctx.close()
    return res


def overflow(pg):
    return pg.evaluate("""() => {
      const de = document.documentElement, vw = window.innerWidth, off = [], tight = [];
      document.querySelectorAll('body *').forEach(el => {
        if (!(el instanceof HTMLElement)) return;
        if (el.closest('#camModal') || el.closest('#zoomBox')) return;
        const cs = getComputedStyle(el);
        if (cs.display === 'none' || cs.visibility === 'hidden') return;
        const r = el.getBoundingClientRect();
        if (r.width === 0 || r.height === 0) return;
        if (r.right > vw + 0.5 || r.left < -0.5) off.push({cls: (el.className || el.tagName).toString().slice(0, 40), l: Math.round(r.left), rr: Math.round(r.right)});
        if (el.children.length === 0 && (el.textContent || '').trim() && el.scrollWidth > el.clientWidth + 1 && cs.overflow !== 'visible' && cs.whiteSpace === 'nowrap')
          tight.push({c: String(el.className || el.tagName).slice(0, 34), sw: el.scrollWidth, cw: el.clientWidth});
      });
      return {vw, scrollW: de.scrollWidth, bodyW: document.body.scrollWidth, off: off.slice(0, 6), tight: tight.slice(0, 6)};
    }""")


def ov(pg, label, w):
    r = overflow(pg)
    chk("라이브 가로 넘침 0 (%s · %dpx)" % (label, w), r["scrollW"] <= w and r["bodyW"] <= w and not r["off"], r)
    chk("라이브 글자 잘림 0 (%s · %dpx)" % (label, w), not r["tight"], r["tight"])


def main():
    # ── 1. 서빙 파일 = 로컬 파일 (md5) ────────────────────────────────
    st, body = http(URL + "?v=14")
    chk("라이브 index.html?v=14 HTTP 200", st == 200, st)
    chk("서빙된 index.html = 로컬 index.html (md5 일치)",
        hashlib.md5((ROOT / "index.html").read_bytes()).hexdigest() == hashlib.md5(body).hexdigest(),
        (hashlib.md5(body).hexdigest(), hashlib.md5((ROOT / "index.html").read_bytes()).hexdigest()))
    txt = body.decode("utf-8", "ignore")
    chk("라이브 index.html 에 v14 코드 포함 (loginScreen · sellerMgr · DICT_V14 · ensureFb · OWNER_PIN · seller_)",
        "id=\"loginScreen\"" in txt and "id=\"sellerMgr\"" in txt and "DICT_V14" in txt and "function ensureFb()" in txt
        and "var OWNER_PIN = '3535'" in txt and "'seller_' + prefix.toLowerCase()" in txt and "bootV14" in txt)
    chk("라이브 index.html 에 번장/피클 금지 문구 0건", not BAN.search(txt), BAN.findall(txt)[:5])
    st2, swb = http(URL + "sw.js")
    chk("라이브 sw.js HTTP 200 · 캐시 %s" % SW_VER, st2 == 200 and SW_VER.encode() in swb, st2)
    chk("서빙된 sw.js = 로컬 sw.js (md5 일치)",
        hashlib.md5((ROOT / "sw.js").read_bytes()).hexdigest() == hashlib.md5(swb).hexdigest())

    console_errors, page_errors = [], []
    login_result = {}
    before = None
    after = None

    with sync_playwright() as p:
        b = p.chromium.launch()

        # ── 2. 운영 데이터 앞 스냅샷 (읽기 전용 JS SDK) ──
        before = read_snapshot(b)
        chk("운영 스냅샷 읽기(읽기 전용 SDK) — meta/items 확인", bool(before.get("ok")), before.get("err"))
        print("   운영: meta=%s items=%s share=%s dispatches=%s done=%s sellers=%s" % (
            (before.get("meta") or {}).get("nextNo"), before.get("items"), before.get("share"),
            before.get("dispatches"), before.get("done"), bool(before.get("sellers"))))

        # ── 3. 라이브 로그인 화면 ──
        ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                            is_mobile=True, has_touch=True, locale="ko-KR", timezone_id="Asia/Seoul",
                            service_workers="block")
        ctx.route("https://firestore.googleapis.com/**", fs_guard)
        ctx.route("https://api.openai.com/**", lambda r: r.abort())
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: page_errors.append(str(e)))
        pg.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
        pg.on("dialog", lambda d: d.accept())
        pg.add_init_script("try{localStorage.setItem('dkonly_lang','ko');}catch(e){}")
        pg.goto(URL + "?v=14", wait_until="domcontentloaded")
        pg.wait_for_function("() => { const el=document.getElementById('loginScreen'); return !!el && !el.hidden && document.body.classList.contains('auth-lock'); }", timeout=30000)
        pg.wait_for_timeout(600)
        chk("라이브 로그인 화면 표시 · 앱 헤더 숨김",
            pg.evaluate("() => getComputedStyle(document.querySelector('header.top')).display") == "none")
        lt = pg.locator("#loginScreen").inner_text()
        chk("라이브 로그인 시안 문구 — 드림 당근셀러 · 🔒 셀러 전용 · 내 장부 열기 · ① 셀러 이름 또는 ID · ② 전용 비밀번호 4~8자리 · 열기",
            "드림 당근셀러" in lt and "🔒 셀러 전용" in lt and "내 장부 열기" in lt and "셀러 이름 또는 ID" in lt
            and "전용 비밀번호" in lt and "4~8자리" in lt and "열기" in lt)
        chk("라이브 로그인 화면에 3535/4545/김민태/7788 미노출", not any(w in (pg.evaluate("() => document.body.innerText") or "") for w in ("3535", "4545", "김민태", "7788")))
        chk("라이브 비번 칸 maxlength=8 · inputmode=numeric · type=password",
            pg.evaluate("() => { const i=document.getElementById('lgPw'); return i.getAttribute('maxlength')==='8' && i.getAttribute('inputmode')==='numeric' && i.type==='password'; }"))
        chk("라이브 로그인 화면 진입 시 Firestore 요청 0 · 쓰기 0", len(FS_SEEN) == 0 and len(WRITE_SEEN) == 0, (len(FS_SEEN), len(WRITE_SEEN)))
        ov(pg, "라이브 로그인 화면", 390)
        chk("라이브 로그인 화면 높이 844에 정확히 맞음", pg.evaluate("() => document.documentElement.scrollHeight") == 844, pg.evaluate("() => document.documentElement.scrollHeight"))
        pg.screenshot(path=str(SHOTS / "live_v14_login_390.png"), full_page=True)
        pg.set_viewport_size({"width": 320, "height": 700})
        pg.wait_for_timeout(300)
        ov(pg, "라이브 로그인 화면", 320)
        pg.screenshot(path=str(SHOTS / "live_v14_login_320.png"), full_page=True)
        pg.set_viewport_size({"width": 390, "height": 844})
        pg.wait_for_timeout(300)

        # ── 4. 읽기 전용 로그인 시도 (김민태 / 4545) — 쓰기는 전부 차단 ──
        pg.fill("#lgName", "김민태")
        pg.fill("#lgPw", "4545")
        pg.click("#lgOpen")
        try:
            pg.wait_for_function(
                "() => (window.__dk && window.__dk.sync && window.__dk.sync.mode === 'live') || (() => { const e=document.getElementById('lgErr'); return e && !e.hidden && e.textContent.length > 0; })()",
                timeout=30000)
        except Exception:
            pass
        pg.wait_for_timeout(2500)
        state = pg.evaluate("() => ({ dk: !!(window.__dk && window.__dk.sync), mode: window.__dk && window.__dk.sync && window.__dk.sync.mode, sess: window.__dk && window.__dk.session ? window.__dk.session() : null, err: (document.getElementById('lgErr') && !document.getElementById('lgErr').hidden) ? document.getElementById('lgErr').textContent : '' })")
        if state["dk"] and state["mode"] == "live" and state["sess"]:
            login_result = {"ok": True, "state": state}
            s = state["sess"]
            chk("라이브 읽기 전용 로그인 — 김민태 세션 · shopId dream-karrot-only",
                s.get("role") == "seller" and s.get("name") == "김민태" and s.get("shopId") == "dream-karrot-only" and pg.evaluate("() => __dk.shopId()") == "dream-karrot-only", s)
            pg.wait_for_timeout(1500)
            items_n = pg.evaluate("() => __dk.items().length")
            chk("라이브 김민태 장부 — 운영 상품 %s건 로드" % before.get("items"), before.get("items") in (None, 0) or items_n == before.get("items"), items_n)
            bt = pg.evaluate("() => document.body.innerText") or ""
            chk("라이브 셀러 화면에 사장님 PIN(3535)·타 셀러 미노출", "3535" not in bt and "7788" not in bt)
            chk("라이브 셀러 화면 헤더에 김민태 표시", "김민태" in (pg.evaluate("() => document.getElementById('brandSub').textContent") or ""))
            chk("라이브 앱 헤더 표시 · 로그인 화면 숨김", pg.evaluate("() => getComputedStyle(document.querySelector('header.top')).display") != "none" and pg.locator("#loginScreen").is_hidden())
            ov(pg, "라이브 김민태 앱(1번 탭)", 390)
            pg.screenshot(path=str(SHOTS / "live_v14_seller_390.png"), full_page=True)
            pg.set_viewport_size({"width": 320, "height": 844})
            pg.wait_for_timeout(400)
            ov(pg, "라이브 김민태 앱(1번 탭)", 320)
            pg.screenshot(path=str(SHOTS / "live_v14_seller_320.png"), full_page=True)
            pg.set_viewport_size({"width": 390, "height": 844})
            pg.wait_for_timeout(300)
            # 더보기 메뉴 — 나가기 버튼 · 타 셀러 없음
            pg.click("#btnMore")
            pg.wait_for_timeout(500)
            more = pg.locator("#moreSheet").inner_text()
            chk("라이브 더보기 메뉴 — 나가기 · 다른 셀러 로그인 (타 셀러/사장님 PIN 없음)", "나가기" in more and "김민태" not in more and "3535" not in more)
            pg.click("#moreSheet [data-close=moreSheet]")
            pg.wait_for_timeout(200)
            # 3개 탭 순회 — 런타임 오류 없는지
            for tb in ("share", "kship", "capture"):
                pg.click(".tabs button[data-tab=%s]" % tb)
                pg.wait_for_timeout(700)
            ov(pg, "라이브 김민태 앱(탭 순회 후)", 390)
            chk("라이브 3개 탭 모두 전환됨(업로드·출고·찍기)", pg.evaluate("() => __dk.state.tab") == "capture")
        else:
            login_result = {"ok": False, "state": state}
            chk("라이브 읽기 전용 로그인 시도 — 연결 제한 시 로그인 화면에 안내 표시", bool(state.get("err")), state)
            pg.screenshot(path=str(SHOTS / "live_v14_login_error_390.png"), full_page=True)

        net_blocked = [m for m in console_errors if ("Failed to load resource" in m or "net::ERR" in m or "WebChannel" in m or "firestore" in m.lower())]
        js_errors = [m for m in console_errors if m not in net_blocked]
        chk("라이브 콘솔 에러 0 (앱 JS 오류 · 네트워크/연결 차단 메시지 제외)", not js_errors, js_errors[:3])
        chk("라이브 페이지 에러 0", not page_errors, page_errors[:3])
        ctx.close()

        # ── 5. 운영 데이터 뒤 스냅샷 ──
        after = read_snapshot(b)
        b.close()

    passed_writes = [x for x in FS_SEEN if x[2] is False and ("Write" in x[1] or "commit" in x[1].lower())]
    chk("페이지가 시도한 Firestore 쓰기 전부 차단 (차단 %d · 통과 0)" % len(WRITE_SEEN), not passed_writes, (WRITE_SEEN[:3], passed_writes[:3]))
    chk("로그인 화면·입장 중 시도된 Firestore 쓰기 0건", len(WRITE_SEEN) == 0, WRITE_SEEN[:3])
    if before.get("ok") and after and after.get("ok"):
        changed = [k for k in ("meta", "items", "share", "dispatches", "done", "sellers", "itemList") if before.get(k) != after.get(k)]
        chk("운영 데이터 무변경 (meta·items·share·dispatches·done·sellers)", not changed, changed)
    else:
        print("참고: 운영 스냅샷 대조 생략 (SDK 읽기 %r / %r)" % (before.get("ok"), (after or {}).get("ok")))

    print("\n방식: 읽기 전용 로그인 시도 =", "성공(앱 표시 확인)" if login_result.get("ok") else "연결 제한 → 로그인 화면 안내만 확인")
    print("차단한 Firestore 쓰기 요청:", len(WRITE_SEEN), WRITE_SEEN[:3])
    print("Firestore 요청 수:", len(FS_SEEN), "· 쓰기성 통과:", len(passed_writes))
    print("\n=== LIVE RESULT === PASS %d FAIL %d" % (len(PASS), len(FAIL)))
    if FAIL:
        print("FAILED:", FAIL)


if __name__ == "__main__":
    main()
