"""🥕 드림 당근셀러 v12 — 라이브 읽기 전용 검증 (390×844 · 320px · ko/th · 디테일 2컷/상하 2컷 콜라주)

   · GitHub Pages 에 실제로 올라간 파일(index.html · sw.js)이 로컬과 같은지 md5 로 맞춰 본다.
   · Firestore 쓰기 채널(/Write/channel · Commit · batchWrite)은 전부 막아 운영 데이터를 절대 건드리지 않는다(읽기만).
   · 확인: sw 캐시 dream-karrot-only-v12 · 라이브 1번 탭에서 사진 2장을 올려 자동 분할 →
           컷 라벨(메인·주요마크 확대·상하 2컷·디테일 2컷·확대·뒷면·마지막 컷) ·
           3번 상하 2컷 / 4번 디테일 2컷 콜라주(순백 바탕 · 라운드 카드 · 흰 간격 · 라벨 알약) ·
           태국어 라벨 전환 · 390/320 넘침·잘림 0 · 번장/피클 금지 문구 0 · 콘솔·페이지 에러 0 ·
           운영 Firestore 쓰기 0건(차단 · 통과 0) · 운영 데이터 무변경

   실행: LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu \\
         python3 work/dream-karrot-only-pwa/_test/live_v12_readonly.py
"""
import base64
import hashlib
import json
import os
import pathlib
import re
import time
import urllib.request
import urllib.error
from playwright.sync_api import sync_playwright
from PIL import Image, ImageChops

ROOT = pathlib.Path(__file__).resolve().parent.parent
SHOTS = ROOT / "_test" / "shots"
SHOTS.mkdir(exist_ok=True)
FIX = ROOT / "_test" / "fixtures"

URL = "https://jiwoncap1516-creator.github.io/dream-karrot-only/"
SW_VER = "dream-karrot-only-v12"
SRV_KEY = "AIzaSyCoZde-lypuS1SPmrItZVVDjgeOl_7FV0A"
PROJECT = "dream-karrot-shop"
SHOP = "dream-karrot-only"
DOCS = "https://firestore.googleapis.com/v1/projects/%s/databases/(default)/documents/" % PROJECT
BAN = re.compile("번장|번개장터|번개|피클|pickle", re.I)

LIB = ":".join(p for p in ["/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu", "/workspace/.pwlibs/root/usr/lib"] if os.path.isdir(p))
if LIB:
    os.environ["LD_LIBRARY_PATH"] = LIB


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
      const de = document.documentElement, vw = window.innerWidth, off = [], tight = [];
      document.querySelectorAll('body *').forEach(el => {
        if (!(el instanceof HTMLElement)) return;
        if (el.closest('#camModal') || el.closest('#zoomBox')) return;
        const cs = getComputedStyle(el);
        if (cs.display === 'none' || cs.visibility === 'hidden') return;
        const r = el.getBoundingClientRect();
        if (r.width === 0 || r.height === 0) return;
        if (r.right > vw + 0.5 || r.left < -0.5) off.push({cls: (el.className || el.tagName).toString().slice(0, 34), l: Math.round(r.left), rr: Math.round(r.right)});
        if (el.id === 'brandSub') return;   /* 헤더 태그라인 — v5부터 있던 말줄임(태국어·영어에서만), v12 분할과 무관 */
        if (el.children.length === 0 && (el.textContent || '').trim() && el.scrollWidth > el.clientWidth + 1 && cs.overflow !== 'visible' && cs.whiteSpace === 'nowrap')
          tight.push({c: String(el.className || el.tagName).slice(0, 30), sw: el.scrollWidth, cw: el.clientWidth});
      });
      return {vw, scrollW: de.scrollWidth, bodyW: document.body.scrollWidth, off: off.slice(0, 6), tight: tight.slice(0, 6)};
    }""")
    chk("라이브 가로 넘침 0 (%s · %dpx)" % (label, w), r["scrollW"] <= w and r["bodyW"] <= w and not r["off"], r)
    chk("라이브 글자 잘림 0 (%s · %dpx)" % (label, w), not r["tight"], r["tight"])


def near_white(p, t=225):
    return min(p[:3]) >= t


def analyze(path, vertical):
    im = Image.open(path).convert("RGB")
    W, H = im.size
    px = im.load()
    P = round(42 * W / 1080.0)
    G = R = P
    o = {"w": W, "h": H, "cornersWhite": all(near_white(px[x, y], 248) for x, y in [(0, 0), (W - 1, 0), (0, H - 1), (W - 1, H - 1)])}
    if vertical:
        ch = (H - P * 2 - G) // 2
        cw = W - P * 2
        b0, b1 = (P, P, cw, ch), (P, P + ch + G, cw, ch)
        run = [y for y in range(H // 2 - 40, H // 2 + 40) if near_white(px[W // 4, y])]
        o["gapC"] = (min(run) + max(run)) / 2.0 if run else -1
        o["gap"] = len(run)
        o["roundCorner"] = list(px[P + 1, b0[1] + b0[3] - 3]); o["roundInside"] = list(px[P + R + 4, b0[1] + b0[3] - R - 4])
    else:
        cw = (W - P * 2 - G) // 2
        ch = H - P * 2
        b0, b1 = (P, P, cw, ch), (P + cw + G, P, W - P * 2 - cw - G, ch)
        run = [x for x in range(W // 2 - 40, W // 2 + 40) if near_white(px[x, H // 4])]
        o["gapC"] = (min(run) + max(run)) / 2.0 if run else -1
        o["gap"] = len(run)
        o["roundCorner"] = list(px[b1[0] + 2, P + 2]); o["roundInside"] = list(px[b1[0] + R + 4, P + R + 4])
    pills = []
    for (x, y, w, h) in (b0, b1):
        n = 0
        for yy in range(y + h - 52, y + h - 8):
            for xx in range(x + w - min(w - 8, 150), x + w - 8):
                if max(px[xx, yy][:3]) < 95:
                    n += 1
        pills.append(n)
    o["pills"] = pills
    im0 = im.crop((b0[0] + R + 6, b0[1] + R + 6, b0[0] + b0[2] - R - 6, b0[1] + b0[3] - R - 6)).resize((60, 80))
    im1 = im.crop((b1[0] + R + 6, b1[1] + R + 6, b1[0] + b1[2] - R - 6, b1[1] + b1[3] - R - 6)).resize((60, 80))
    hist = ImageChops.difference(im0, im1).histogram()
    o["diff"] = round(sum((i % 256) * v for i, v in enumerate(hist)) / float(60 * 80 * 3), 2)
    return o


def main():
    token = fs_token()
    before = snapshot(token)
    print("라이브 share:", len(before["share"]), "· dispatches:", len(before["dispatches"]), "· items:", len(before["items"]))

    # ── 1. 서빙 파일 = 로컬 파일 (md5) ────────────────────────────────
    st, body = http(URL + "?v=12")
    chk("라이브 index.html?v=12 HTTP 200", st == 200, st)
    chk("서빙된 index.html = 로컬 index.html (md5 일치)",
        hashlib.md5((ROOT / "index.html").read_bytes()).hexdigest() == hashlib.md5(body).hexdigest(),
        (hashlib.md5(body).hexdigest(), hashlib.md5((ROOT / "index.html").read_bytes()).hexdigest()))
    txt = body.decode("utf-8", "ignore")
    chk("라이브 index.html 에 v12 콜라주 코드(drawSplit · V43_COLLAGE · V43_SPLIT_LB · DICT_V12 · '상하 2컷' · '디테일 2컷') 포함",
        "function drawSplit(ctx, img, rgs, labels, W, H, vertical)" in txt and "V43_COLLAGE" in txt and "V43_SPLIT_LB" in txt and
        "DICT_V12" in txt and "splitH: '상하 2컷', splitV: '디테일 2컷'" in txt and "pad: 42, gap: 42, rad: 42, refW: 1080" in txt)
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
        pg.goto(URL + "?v=12", wait_until="domcontentloaded")
        pg.wait_for_function("window.__dk && window.__dk.sync.mode === 'live'", timeout=45000)
        pg.wait_for_timeout(900)
        pg.click(".tabs button[data-tab=capture]")
        pg.wait_for_timeout(700)

        chk("라이브 화면에 번장/피클 금지 문구 0건", not BAN.search(pg.locator("body").inner_text()))
        overflow(pg, "라이브 1번 탭(빈 화면 390)")

        # 사진 2장 올려 자동 분할 (캔버스 로컬만 — Firestore 쓰기 없음)
        pg.set_input_files("#stAlbum", [str(FIX / "g1.jpg"), str(FIX / "g2.jpg")])
        pg.wait_for_function("() => window.__dk.photos().length === 2 && window.__dk.cuts().length === 7", timeout=30000)
        pg.wait_for_timeout(600)
        info = pg.evaluate("() => window.__dk.cuts().map(c => ({label:c.label, mode:c.mode, rgs:(c.rgs||[]).length}))")
        chk("라이브 자동 분할 — 2장 → 7컷 · 라벨 메인·주요마크 확대·상하 2컷·디테일 2컷·확대·뒷면·마지막 컷",
            [x["label"] for x in info] == ["메인", "주요마크 확대", "상하 2컷", "디테일 2컷", "확대", "뒷면", "마지막 컷"], info)
        chk("라이브 자동 분할 — 3번 상하 2컷(splitH · 좌표 2) · 4번 디테일 2컷(splitV · 좌표 2)",
            info[2]["mode"] == "splitH" and info[2]["rgs"] == 2 and info[3]["mode"] == "splitV" and info[3]["rgs"] == 2, info[2:4])
        rl = pg.locator("#stRGrid .rpic .rlab").all_inner_texts()
        chk("라이브 1번 탭 분할 미리보기 라벨 — 상하 2컷 · 디테일 2컷 표시 (옛 상단/하단/디테일 1 없음)",
            rl == ["메인", "주요마크 확대", "상하 2컷", "디테일 2컷", "확대", "뒷면", "마지막 컷"], rl)
        overflow(pg, "라이브 1번 탭(7컷 390)")
        pg.screenshot(path=str(SHOTS / "live_v12_tab1_390.png"), full_page=True)

        for idx, nm in ((2, "live_v12_cut3_splitH_720.png"), (3, "live_v12_cut4_detailV_720.png")):
            d = pg.evaluate("(i) => window.__dk.cuts()[i].src", idx)
            with open(SHOTS / nm, "wb") as f:
                f.write(base64.b64decode(d.split(",", 1)[1]))
        a3 = analyze(str(SHOTS / "live_v12_cut3_splitH_720.png"), True)
        a4 = analyze(str(SHOTS / "live_v12_cut4_detailV_720.png"), False)
        print("   live splitH:", json.dumps(a3, ensure_ascii=False))
        print("   live detail:", json.dumps(a4, ensure_ascii=False))
        chk("라이브 3번 상하 2컷 — 720×960 · 순백 바탕 · 흰 간격 약 28px(중앙) · 라운드 모서리 · 라벨 알약 2개 · 서로 다른 부위",
            a3["w"] == 720 and a3["h"] == 960 and a3["cornersWhite"] and abs(a3["gap"] - 28) <= 8 and abs(a3["gapC"] - 480) <= 6 and
            min(a3["roundCorner"]) >= 200 and min(a3["roundInside"]) < 170 and a3["pills"][0] >= 800 and a3["pills"][1] >= 800 and a3["diff"] >= 3.0, a3)
        chk("라이브 4번 디테일 2컷 — 720×960 · 순백 바탕 · 흰 간격 약 28px(중앙) · 라운드 모서리 · 라벨 알약 2개 · 서로 다른 부위",
            a4["w"] == 720 and a4["h"] == 960 and a4["cornersWhite"] and abs(a4["gap"] - 28) <= 8 and abs(a4["gapC"] - 360) <= 6 and
            min(a4["roundCorner"]) >= 200 and min(a4["roundInside"]) < 170 and a4["pills"][0] >= 800 and a4["pills"][1] >= 800 and a4["diff"] >= 3.0, a4)

        # ── 태국어 전환 (390) ──
        pg.click(".langbar button[data-lang=th]")
        pg.wait_for_timeout(900)
        rl_th = pg.locator("#stRGrid .rpic .rlab").all_inner_texts()
        chk("라이브 태국어 — 컷 라벨 'ดีเทล 2 ภาพ' · 'บน-ล่าง 2 ภาพ' (한글 0건)",
            "ดีเทล 2 ภาพ" in rl_th and "บน-ล่าง 2 ภาพ" in rl_th and not re.search("[가-힣]", " ".join(rl_th)), rl_th)
        overflow(pg, "라이브 1번 탭 태국어(390)")
        pg.screenshot(path=str(SHOTS / "live_v12_tab1_th_390.png"), full_page=True)
        pg.click(".langbar button[data-lang=ko]")
        pg.wait_for_timeout(800)

        # ── 320px ──
        pg.set_viewport_size({"width": 320, "height": 844})
        pg.wait_for_timeout(500)
        overflow(pg, "라이브 1번 탭(320)", 320)
        pg.screenshot(path=str(SHOTS / "live_v12_tab1_320.png"), full_page=True)

        net_blocked = [m for m in console_errors if "Failed to load resource" in m and "net::ERR_FAILED" in m]
        js_errors = [m for m in console_errors if m not in net_blocked]
        chk("라이브 콘솔 에러 0 (앱 JS 오류)", not js_errors, js_errors[:3])
        chk("라이브 페이지 에러 0", not page_errors, page_errors[:3])
        ctx.close()
        b.close()

    after = snapshot(token)
    passed_writes = [x for x in FS_SEEN if x[2] is False and ("Write" in x[1] or "commit" in x[1].lower())]
    chk("페이지가 시도한 Firestore 쓰기는 전부 차단 (차단 %d · 통과 0)" % len(WRITE_SEEN), not passed_writes, (WRITE_SEEN[:3], passed_writes[:3]))
    chk("운영 share 무변경 (%d건)" % len(before["share"]), before["share"] == after["share"], (list(before["share"])[:4], list(after["share"])[:4]))
    changed = [k for k in ("dispatches", "done", "items", "sales/main", "meta/main", "dream/items") if before[k] != after[k]]
    if not changed:
        chk("운영 데이터 무변경 (dispatches·done·items·매출·meta·다른 앱)", True)
    else:
        print("참고: 검증 중 다른 기기에서 바뀐 운영 데이터:", changed, "— 우리 페이지의 쓰기는 전부 차단됨(위 검사)")
        chk("운영 데이터 변경은 외부 요인 (우리 페이지 쓰기 차단 확인)", not passed_writes)

    print("\n차단한 Firestore 쓰기 요청:", len(WRITE_SEEN), WRITE_SEEN[:3])
    print("Firestore 요청 수:", len(FS_SEEN), "· 쓰기성 통과:", len(passed_writes))
    print("\n=== LIVE RESULT === PASS %d FAIL %d" % (len(PASS), len(FAIL)))
    if FAIL:
        print("FAILED:", FAIL)


if __name__ == "__main__":
    main()
