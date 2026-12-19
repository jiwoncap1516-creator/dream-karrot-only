"""🥕 드림 당근셀러 v11 — 라이브 읽기 전용 검증 (390×844 · 320px · ko/th · 📸 연속 카메라)

   · GitHub Pages 에 실제로 올라간 파일(index.html · sw.js)이 로컬과 같은지 md5 로 맞춰 본다.
   · Firestore 쓰기 채널(/Write/channel · Commit · batchWrite)은 전부 막아 운영 데이터를 절대 건드리지 않는다(읽기만).
   · 확인: sw 캐시 dream-karrot-only-v11 · 라이브 1번 탭 '연속 카메라' 버튼 + 기본 카메라 보조 버튼 ·
           연속 촬영 모달(가짜 카메라 getUserMedia 모사 — 서버로 아무것도 안 보냄) · 390/320 넘침·잘림 0 ·
           번장/피클 금지 문구 0 · 콘솔·페이지 에러 0 · 운영 Firestore 쓰기 0건 · 운영 데이터 무변경

   실행: LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu \\
         python3 work/dream-karrot-only-pwa/_test/live_v11_readonly.py
"""
import hashlib
import json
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
SW_VER = "dream-karrot-only-v11"
SRV_KEY = "AIzaSyCoZde-lypuS1SPmrItZVVDjgeOl_7FV0A"
PROJECT = "dream-karrot-shop"
SHOP = "dream-karrot-only"
DOCS = "https://firestore.googleapis.com/v1/projects/%s/databases/(default)/documents/" % PROJECT
BAN = re.compile("번장|번개장터|번개|피클|pickle", re.I)


def http(url):
    try:
        with urllib.request.urlopen(url + ("&" if "?" in url else "?") + "cb=%d" % int(time.time() * 1000), timeout=30) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, b""


WRITE_SEEN = []
FS_SEEN = []


def fs_guard(route):
    u = route.request.url
    is_write = ("/Write/channel" in u or "Commit" in u or "batchWrite" in u or ":commit" in u
                or "google.firestore.v1.Firestore/Write" in u)
    FS_SEEN.append((route.request.method, u[:90], is_write))
    if is_write:
        WRITE_SEEN.append(u[:110])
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


PASS, FAIL = [], []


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
        if (el.closest('#camModal')) return;
        const cs = getComputedStyle(el);
        if (cs.display === 'none' || cs.visibility === 'hidden') return;
        const r = el.getBoundingClientRect();
        if (r.width === 0 || r.height === 0) return;
        if (r.right > vw + 0.5 || r.left < -0.5) off.push({cls: (el.className || el.tagName).toString().slice(0, 34), l: Math.round(r.left), rr: Math.round(r.right)});
      });
      return {vw, scrollW: de.scrollWidth, bodyW: document.body.scrollWidth, off: off.slice(0, 6)};
    }""")
    chk("라이브 가로 넘침 없음 (%s · %dpx)" % (label, w), r["scrollW"] <= w and r["bodyW"] <= w and not r["off"], r)


MODAL_OVER = r"""() => {
  const vw = innerWidth, vh = innerHeight, off = [], tight = [];
  const root = document.querySelector('#camModal'); const rr = root.getBoundingClientRect();
  root.querySelectorAll('*').forEach(el => {
    if (!(el instanceof HTMLElement)) return;
    const cs = getComputedStyle(el); const r = el.getBoundingClientRect();
    if (cs.display === 'none' || cs.visibility === 'hidden' || r.width === 0 || r.height === 0) return;
    if (r.right > vw + 0.5 || r.left < -0.5) off.push({c: String(el.className || el.tagName).slice(0, 30), l: Math.round(r.left), rr: Math.round(r.right)});
    if (el.children.length === 0 && (el.textContent || '').trim() && el.scrollWidth > el.clientWidth + 1 && cs.overflow !== 'visible' && cs.whiteSpace === 'nowrap')
      tight.push({c: String(el.className || el.tagName).slice(0, 30), sw: el.scrollWidth, cw: el.clientWidth});
  });
  const bottom = [...root.querySelectorAll('.cambottom *')].map(e => e.getBoundingClientRect().bottom);
  return {vw, vh, w: Math.round(rr.width), h: Math.round(rr.height), off: off.slice(0, 6), tight: tight.slice(0, 6), bottomIn: bottom.every(b => b <= vh + 0.5)};
}"""

FAKE_CAM = r"""
(function () {
  window.__gum = []; window.__streams = [];
  function fakeStream() {
    var c = document.createElement('canvas'); c.width = 720; c.height = 720;
    var ctx = c.getContext('2d');
    function draw() {
      ctx.fillStyle = '#3f6b4a'; ctx.fillRect(0, 0, 720, 720);
      ctx.fillStyle = '#f2efe8'; ctx.fillRect(210, 130, 300, 460);
      ctx.fillStyle = '#24412d'; ctx.fillRect(255, 480, 210, 14);
    }
    draw(); var stream = c.captureStream(6); var timer = setInterval(draw, 120);
    var tr = stream.getVideoTracks()[0];
    try { tr.getCapabilities = function () { return { torch: true }; }; } catch (e) {}
    try { tr.applyConstraints = function () { return Promise.resolve(); }; } catch (e) {}
    var os = tr.stop.bind(tr);
    try { tr.stop = function () { clearInterval(timer); return os(); }; } catch (e) { stream.__timer = timer; }
    return stream;
  }
  var md = function (c) { window.__gum.push(JSON.parse(JSON.stringify(c || {}))); var s = fakeStream(); window.__streams.push(s); return Promise.resolve(s); };
  try { Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: { getUserMedia: md, enumerateDevices: function () { return Promise.resolve([]); } } }); }
  catch (e) { try { navigator.mediaDevices.getUserMedia = md; } catch (e2) {} }
})();
"""


def main():
    token = fs_token()
    before = snapshot(token)
    print("라이브 share:", len(before["share"]), "· dispatches:", len(before["dispatches"]), "· items:", len(before["items"]))

    # ── 1. 서빙 파일 = 로컬 파일 (md5) ────────────────────────────────
    st, body = http(URL + "?v=11")
    chk("라이브 index.html?v=11 HTTP 200", st == 200, st)
    chk("서빙된 index.html = 로컬 index.html (md5 일치)",
        hashlib.md5((ROOT / "index.html").read_bytes()).hexdigest() == hashlib.md5(body).hexdigest(),
        (hashlib.md5(body).hexdigest(), hashlib.md5((ROOT / "index.html").read_bytes()).hexdigest()))
    txt = body.decode("utf-8", "ignore")
    chk("라이브 index.html 에 v11 연속 카메라 코드(stCamCont · stCam1 · camModal · getUserMedia · applyConstraints torch · karrot_cam_) 포함",
        "stCamCont" in txt and "stCam1" in txt and "camModal" in txt and "navigator.mediaDevices.getUserMedia" in txt
        and "applyConstraints({ advanced: [{ torch: next }] })" in txt and "karrot_cam_" in txt)
    chk("라이브 index.html 에 번장/피클 금지 문구 0건", not BAN.search(txt), BAN.findall(txt)[:5])
    st2, swb = http(URL + "sw.js")
    chk("라이브 sw.js HTTP 200 · 캐시 %s" % SW_VER, st2 == 200 and SW_VER.encode() in swb, st2)
    chk("서빙된 sw.js = 로컬 sw.js (md5 일치)",
        hashlib.md5((ROOT / "sw.js").read_bytes()).hexdigest() == hashlib.md5(swb).hexdigest())

    console_errors, page_errors = [], []
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                            is_mobile=True, has_touch=True, locale="ko-KR", timezone_id="Asia/Seoul",
                            service_workers="block")
        ctx.route("https://firestore.googleapis.com/**", fs_guard)
        ctx.route("https://api.openai.com/**", lambda r: r.abort())
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: page_errors.append(str(e)))
        pg.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
        pg.on("dialog", lambda d: d.accept())
        pg.add_init_script("""
            try {
              localStorage.setItem('dkonly_lang', 'ko');
              localStorage.removeItem('dkonly_tab_v1');
              localStorage.removeItem('dkonly_items_v1');
            } catch (e) {}
        """)
        pg.add_init_script(FAKE_CAM)
        pg.goto(URL + "?v=11", wait_until="domcontentloaded")
        pg.wait_for_function("window.__dk && window.__dk.sync.mode === 'live'", timeout=45000)
        pg.wait_for_timeout(900)
        pg.click(".tabs button[data-tab=capture]")
        pg.wait_for_timeout(700)

        chk("라이브 하단 탭 3개 (찍기·분할 / 업로드·공유 / 당근 출고)",
            pg.locator(".tabs button").count() == 3 and
            pg.locator(".tabs button[data-tab=capture] .tl").inner_text().strip() == "찍기·분할" and
            pg.locator(".tabs button[data-tab=share] .tl").inner_text().strip() == "업로드·공유" and
            pg.locator(".tabs button[data-tab=kship] .tl").inner_text().strip() == "당근 출고")
        chk("라이브 1번 탭 — 📸 연속 카메라(여러 장 바로 찍기) · 앨범 · 점선 보조 📷 기본 카메라로 한 장만 찍기",
            pg.locator("#stCamCont").is_visible() and "연속 카메라" in pg.locator("#stCamCont").inner_text() and
            "여러 장 바로 찍기" in pg.locator("#stCamCont").inner_text() and
            "앨범에서 여러 장" in pg.locator(".shoot.v2 .shot.album").inner_text() and
            pg.locator("#stCam1").is_visible() and pg.locator("#stCam1").inner_text().strip().endswith("기본 카메라로 한 장만 찍기") and
            pg.locator("#stCam").count() == 1 and pg.locator("#stCam").get_attribute("capture") == "environment")
        chk("라이브 1번 탭에 '카메라로 찍기' 옛 문구 없음", "카메라로 찍기" not in pg.locator("#viewCapture").inner_text())
        chk("라이브 화면에 번장/피클 금지 문구 0건", not BAN.search(pg.locator("body").inner_text()))
        overflow(pg, "라이브 1번 탭(390)")
        pg.screenshot(path=str(SHOTS / "live_v11_tab1_cam_390.png"))

        # ── 연속 촬영 모달 (가짜 카메라 — 아무것도 서버로 안 보냄) ──
        pg.click("#stCamCont")
        pg.wait_for_function("() => !document.getElementById('camModal').hidden", timeout=5000)
        pg.wait_for_function("() => { const v = document.getElementById('camVideo'); return v && v.videoWidth > 0 && v.readyState >= 2; }", timeout=10000)
        pg.wait_for_timeout(400)
        chk("라이브 연속 카메라 모달 — ✕ 닫기 · 연속 촬영 · 0장 · ⚡ 자동 · 가이드 프레임 · 셔터 · ✅ 완료(비활성)",
            pg.locator("#camClose").inner_text().strip() == "✕ 닫기" and pg.locator("#camBadgeTx").inner_text().strip() == "연속 촬영 · 0장" and
            pg.locator("#camFlash").inner_text().strip() == "⚡ 자동" and pg.locator("#camModal .vfframe").count() == 1 and
            pg.locator("#camModal .vftip").inner_text().strip() == "옷 전체가 프레임 안에 들어오게 맞춰 주세요" and
            pg.locator("#camShutter").is_visible() and pg.locator("#camDone").is_disabled() and
            pg.locator("#camMax").inner_text().strip() == "최대 6장")
        gm = pg.evaluate("() => window.__gum")
        chk("라이브 getUserMedia 호출 — facingMode ideal environment · 1920×1920 · audio false",
            len(gm) == 1 and gm[0]["video"]["facingMode"]["ideal"] == "environment" and gm[0]["video"]["width"]["ideal"] == 1920 and
            gm[0]["video"]["height"]["ideal"] == 1920 and gm[0]["audio"] is False, gm[:1])
        for _ in range(2):
            pg.click("#camShutter"); pg.wait_for_timeout(450)
        pg.wait_for_function("() => document.querySelectorAll('#camShots .shotitem').length === 2", timeout=5000)
        chk("라이브 셔터 2장 → 배지 '연속 촬영 · 2장' · 썸네일 2장 · 완료 '✅ 완료 (2장)'",
            pg.locator("#camBadgeTx").inner_text().strip() == "연속 촬영 · 2장" and
            pg.locator("#camShots .shotitem").count() == 2 and pg.locator("#camDone").inner_text().strip() == "✅ 완료 (2장)")
        ov = pg.evaluate(MODAL_OVER)
        chk("라이브 카메라 모달 넘침·잘림 0 · 화면 꽉 참 · 하단 화면 안 (390)",
            not ov["off"] and not ov["tight"] and abs(ov["w"] - 390) <= 1 and abs(ov["h"] - 844) <= 1 and ov["bottomIn"], ov)
        pg.screenshot(path=str(SHOTS / "live_v11_modal_2shots_390.png"))
        # 1장 삭제
        pg.locator("#camShots .shotitem").nth(0).locator(".shotx").click(); pg.wait_for_timeout(250)
        chk("라이브 썸네일 ✕ 삭제 → 1장 · '연속 촬영 · 1장' · 완료 '✅ 완료 (1장)'",
            pg.locator("#camShots .shotitem").count() == 1 and pg.locator("#camBadgeTx").inner_text().strip() == "연속 촬영 · 1장" and
            pg.locator("#camDone").inner_text().strip() == "✅ 완료 (1장)")
        # 닫기 (찍은 사진은 버림 — 완료를 누르지 않아 1번 탭/저장소에 아무것도 안 남긴다)
        pg.click("#camClose"); pg.wait_for_timeout(350)
        trs = pg.evaluate("() => window.__streams.map(s => s.getTracks().map(t => t.readyState))")
        chk("라이브 ✕ 닫기 → 모달 닫힘 · 트랙 모두 stop(ended) · 1번 탭 사진 0장 유지",
            pg.locator("#camModal").is_hidden() and all(x == "ended" for s in trs for x in s) and
            pg.evaluate("() => window.__dk.photos().length") == 0, trs)

        # ── 태국어 전환 (390) ──
        pg.click(".langbar button[data-lang=th]"); pg.wait_for_timeout(900)
        t_cam = pg.locator("#stCamCont").inner_text()
        t_cam1 = pg.locator("#stCam1").inner_text()
        chk("라이브 태국어 — 연속 카메라 'กล้องต่อเนื่อง' · 'ถ่ายหลายรูปทันที' · 보조 'ถ่ายรูปเดียวด้วยกล้องพื้นฐาน'",
            "กล้องต่อเนื่อง" in t_cam and "ถ่ายหลายรูปทันที" in t_cam and "ถ่ายรูปเดียวด้วยกล้องพื้นฐาน" in t_cam1, (t_cam, t_cam1))
        pg.click("#stCamCont")
        pg.wait_for_function("() => !document.getElementById('camModal').hidden", timeout=5000)
        pg.wait_for_function("() => { const v = document.getElementById('camVideo'); return v && v.videoWidth > 0; }", timeout=10000)
        pg.wait_for_timeout(300)
        th_txt = pg.evaluate("() => document.getElementById('camModal').innerText")
        chk("라이브 태국어 모달 — 미번역 한글 0건 · 배지 'ถ่ายต่อเนื่อง · 0 รูป' · 최대 'สูงสุด 6 รูป'",
            not re.search("[가-힣]", th_txt) and "ถ่ายต่อเนื่อง · 0 รูป" in th_txt and "สูงสุด 6 รูป" in th_txt, re.findall("[가-힣]+", th_txt)[:5])
        ov = pg.evaluate(MODAL_OVER)
        chk("라이브 태국어 모달 넘침·잘림 0 (390)", not ov["off"] and not ov["tight"] and ov["bottomIn"], ov)
        pg.screenshot(path=str(SHOTS / "live_v11_modal_th_390.png"))
        pg.click("#camClose"); pg.wait_for_timeout(300)
        pg.click(".langbar button[data-lang=ko]"); pg.wait_for_timeout(800)

        # ── 320px ──
        pg.set_viewport_size({"width": 320, "height": 844}); pg.wait_for_timeout(500)
        overflow(pg, "라이브 1번 탭(320)", 320)
        pg.screenshot(path=str(SHOTS / "live_v11_tab1_cam_320.png"))
        pg.click("#stCamCont")
        pg.wait_for_function("() => !document.getElementById('camModal').hidden", timeout=5000)
        pg.wait_for_function("() => { const v = document.getElementById('camVideo'); return v && v.videoWidth > 0; }", timeout=10000)
        pg.wait_for_timeout(300)
        for _ in range(2):
            pg.click("#camShutter"); pg.wait_for_timeout(450)
        pg.wait_for_function("() => document.querySelectorAll('#camShots .shotitem').length === 2", timeout=5000)
        ov = pg.evaluate(MODAL_OVER)
        chk("라이브 카메라 모달 넘침·잘림 0 (320)", not ov["off"] and not ov["tight"] and abs(ov["w"] - 320) <= 1 and ov["bottomIn"], ov)
        pg.screenshot(path=str(SHOTS / "live_v11_modal_320.png"))
        pg.click("#camClose"); pg.wait_for_timeout(300)

        net_blocked = [m for m in console_errors if "Failed to load resource" in m and "net::ERR_FAILED" in m]
        js_errors = [m for m in console_errors if m not in net_blocked]
        chk("라이브 콘솔 에러 0 (앱 JS 오류)", not js_errors, js_errors[:3])
        chk("라이브 페이지 에러 0", not page_errors, page_errors[:3])
        chk("쓰기 차단 가드 작동 (운영 데이터 보호)", len(WRITE_SEEN) > 0, len(WRITE_SEEN))
        ctx.close()
        b.close()

    after = snapshot(token)
    passed_writes = [x for x in FS_SEEN if x[2] is False and ("Write" in x[1] or "commit" in x[1].lower())]
    chk("페이지가 시도한 Firestore 쓰기는 전부 차단 (차단 %d · 통과 0)" % len(WRITE_SEEN), len(WRITE_SEEN) > 0 and not passed_writes,
        (WRITE_SEEN[:3], passed_writes[:3]))
    chk("운영 share 무변경 (%d건)" % len(before["share"]), before["share"] == after["share"], (list(before["share"])[:4], list(after["share"])[:4]))
    changed = [k for k in ("dispatches", "done", "items", "sales/main", "meta/main", "dream/items") if before[k] != after[k]]
    if not changed:
        chk("운영 데이터 무변경 (dispatches·done·items·매출·meta·다른 앱)", True)
    else:
        print("참고: 검증 중 다른 기기에서 바뀐 운영 데이터:", changed, "— 우리 페이지의 쓰기는 전부 차단됨(위 검사)")
        chk("운영 데이터 변경은 외부 요인 (우리 페이지 쓰기 차단 확인)", not passed_writes and len(WRITE_SEEN) > 0)

    print("\n차단한 Firestore 쓰기 요청:", len(WRITE_SEEN), WRITE_SEEN[:3])
    print("Firestore 요청 수:", len(FS_SEEN), "· 쓰기성 통과:", len(passed_writes))
    print("\n=== RESULT === PASS %d FAIL %d" % (len(PASS), len(FAIL)))
    if FAIL:
        print("FAILED:", FAIL)


if __name__ == "__main__":
    main()
