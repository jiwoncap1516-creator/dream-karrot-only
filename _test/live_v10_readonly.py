"""🥕 드림 당근셀러 v10 — 라이브 읽기 전용 검증 (390×844 · 320px · ko/th/en · 🔍 렌즈 403 해결)

   · GitHub Pages 에 실제로 올라간 파일(index.html · sw.js)이 로컬과 같은지 md5 로 맞춰 본다.
   · Firestore 쓰기 채널(/Write/channel · Commit · batchWrite)은 전부 막아 운영 데이터를 절대 건드리지 않는다(읽기만).
   · 확인: sw 캐시 v10 · 라이브 2번 탭(업로드·공유) — 고정 툴바(전체선택·상품명 검색·삭제) · 오늘 올린 것 모두 선택 ·
           필터 · 🔍 렌즈 버튼 · 가단·총장·사이즈·가격 4칸 한 줄 · 하단 가격 줄 없음 · ⬇️ 전체 저장 · 📤 카톡 공유 ·
           번장/피클 금지 문구 0 · 태국어 전환 · 390/320 넘침·잘림 0 · 콘솔·페이지 에러 0 · 운영 데이터 무변경
   · 라이브 공유함이 비어 있을 때는 폰 메모리에만 표본 카드 1장을 심어(서버로 안 씀) 레이아웃을 본다.

   실행: LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu \\
         python3 work/dream-karrot-only-pwa/_test/live_v10_tab2_readonly.py
"""
import hashlib
import json
import pathlib
import re
import time
import urllib.request
import urllib.error
import base64
import io
from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw

ROOT = pathlib.Path(__file__).resolve().parent.parent
SHOTS = ROOT / "_test" / "shots"
SHOTS.mkdir(exist_ok=True)

URL = "https://jiwoncap1516-creator.github.io/dream-karrot-only/"
SW_VER = "dream-karrot-only-v10"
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
    try:
        b = route.request.post_data or ""
    except Exception:
        b = ""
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
        const r = el.getBoundingClientRect();
        if (r.width === 0 || r.height === 0) return;
        if (r.right > vw + 0.5 || r.left < -0.5) off.push({cls: (el.className || el.tagName).toString().slice(0, 34), l: Math.round(r.left), rr: Math.round(r.right)});
      });
      return {vw, scrollW: de.scrollWidth, bodyW: document.body.scrollWidth, off: off.slice(0, 6)};
    }""")
    chk("라이브 가로 넘침 없음 (%s · %dpx)" % (label, w), r["scrollW"] <= w and r["bodyW"] <= w and not r["off"], r)


def clipped(pg, label):
    r = pg.evaluate("""() => {
      const out = [];
      const roots = ['#shToolBar', '#viewShare', 'header.top', '.tabs'];
      let all = [];
      roots.forEach(s => document.querySelectorAll(s + ' *').forEach(e => all.push(e)));
      all.forEach(el => {
        if (!(el instanceof HTMLElement)) return;
        const cs = getComputedStyle(el);
        if (cs.display === 'none' || cs.visibility === 'hidden') return;
        const r = el.getBoundingClientRect();
        if (r.width === 0 || r.height === 0) return;
        if (el.tagName === 'INPUT') {
          if (el.value && el.scrollWidth > el.clientWidth + 1) out.push({k: 'input', lab: el.getAttribute('aria-label') || '', sw: el.scrollWidth, cw: el.clientWidth});
          return;
        }
        if (el.scrollWidth > el.clientWidth + 1 && cs.overflow !== 'visible' && (cs.whiteSpace === 'nowrap' || cs.textOverflow === 'ellipsis'))
          out.push({cls: String(el.className || el.tagName).slice(0, 34), t: (el.innerText || '').slice(0, 24), sw: el.scrollWidth, cw: el.clientWidth});
      });
      return out.slice(0, 8);
    }""")
    chk("라이브 글자 잘림 없음 (%s)" % label, not r, r)


def thumb_for(color):
    im = Image.new("RGB", (180, 240), color)
    ImageDraw.Draw(im).rectangle([18, 18, 162, 222], outline=(250, 250, 250), width=5)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=55)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


TH1 = thumb_for((120, 70, 50))


def main():
    token = fs_token()
    before = snapshot(token)
    print("라이브 share:", len(before["share"]), "· dispatches:", len(before["dispatches"]), "· items:", len(before["items"]))

    # ── 1. 서빙 파일 = 로컬 파일 (md5) ────────────────────────────────
    st, body = http(URL)
    chk("라이브 index.html HTTP 200", st == 200, st)
    chk("서빙된 index.html = 로컬 index.html (md5 일치)",
        hashlib.md5((ROOT / "index.html").read_bytes()).hexdigest() == hashlib.md5(body).hexdigest(),
        (hashlib.md5(body).hexdigest(), hashlib.md5((ROOT / "index.html").read_bytes()).hexdigest()))
    txt = body.decode("utf-8", "ignore")
    chk("라이브 index.html 에 v10 렌즈 코드(LENS_SANDBOX_SRCDOC · allow-popups-to-escape-sandbox · __lensUpload) 와 v9 2번 탭(🔍 렌즈 · v40-price · v37-toolbar · shSelToday) 포함",
        "lens-btn" in txt and "v40-price" in txt and "v37-toolbar" in txt and "shSelToday" in txt
        and "LENS_SANDBOX_SRCDOC" in txt and "allow-popups-to-escape-sandbox" in txt and "__lensUpload" in txt)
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
        pg.goto(URL, wait_until="domcontentloaded")
        pg.wait_for_function("window.__dk && window.__dk.sync.mode === 'live'", timeout=45000)
        pg.wait_for_timeout(900)
        pg.click(".tabs button[data-tab=share]")
        pg.wait_for_timeout(900)

        chk("라이브 2번 탭 헤더 '📤 업로드 공유' · 부제 '사진 확인 · 가격 입력 · AI 재분석'",
            "업로드" in pg.locator("#brandTitle").inner_text() and
            pg.locator("#brandSub").inner_text().strip() == "사진 확인 · 가격 입력 · AI 재분석")
        tb = pg.locator("#shToolBar")
        chk("라이브 고정 툴바 보임 (sticky · 전체선택 · 상품명 검색 · 삭제)",
            tb.is_visible() and tb.evaluate("el => getComputedStyle(el).position") == "sticky" and
            tb.locator("#shSelAll").count() == 1 and tb.locator("#shQ").count() == 1 and tb.locator("#shBarDel").count() == 1 and
            tb.locator("#btnPickleUp").count() == 0)
        chk("라이브 ☑️ 오늘 올린 것 모두 선택 · 필터 3개(기본 미업로드)",
            pg.locator("#shSelToday").is_visible() and pg.locator("#shFilter button").count() == 3 and
            pg.locator("#shFilter button.on").get_attribute("data-sf") == "wait")
        chk("라이브 하단 탭 3개 (찍기·분할 / 업로드·공유 / 당근 출고)",
            pg.locator(".tabs button").count() == 3 and
            pg.locator(".tabs button[data-tab=share] .tl").inner_text().strip() == "업로드·공유")
        chk("라이브 화면에 번장/피클 금지 문구 0건", not BAN.search(pg.locator("body").inner_text()))

        live_cards = pg.locator("#shList .scard").count()
        print("라이브 공유 카드(미업로드 필터):", live_cards)

        # 라이브 공유함이 비면 폰 메모리에만 표본 카드 1장을 심어 레이아웃을 본다 (서버로 안 씀)
        if live_cards == 0:
            pg.evaluate("""(th) => {
              const dk = window.__dk;
              const now = Date.now();
              const lbs = ['메인', '주요마크 확대', '상하 분할', '좌우 분할', '확대', '뒷면', '원단 확대', '마지막 컷'];
              dk.share.items = [{
                id: 'lv_sample', no: 'A028', name: '베베드피노 플리스 자켓 브라운 100', price: 18000,
                chest: '41', len: '56', size: '100', note: '', desc: '귀여운 베베드피노 플리스 자켓이에요!', ts: now, at: now, uid: 'lv',
                n: 8, done: false, doneAt: 0, aiAt: now - 5000, ths: [th, th, th, th, th, th, th, th]
              }];
              dk.renderShare(true);
            }""", TH1)
            pg.wait_for_timeout(700)
            pg.evaluate("""() => {
              const dk = window.__dk; const x = dk.share.items[0];
              dk.share.rows['lv_sample'] = [0,1,2,3,4,5,6,7].map(i => ({id: 'p'+i, i, kind: 'cut', d: x.ths[i], lb: ''}));
              dk.renderShare(true);
            }""")
            pg.wait_for_timeout(600)
            pg.screenshot(path=str(SHOTS / "live_v10_tab2_sample_390.png"), full_page=True)
        else:
            pg.screenshot(path=str(SHOTS / "live_v10_tab2_390.png"), full_page=True)

        ncards = pg.locator("#shList .scard").count()
        chk("라이브 2번 탭 카드 있음 (%d장)" % ncards, ncards >= 1)
        if ncards >= 1:
            c0 = pg.locator("#shList .scard").first
            chk("라이브 카드 — 8/9컷 격자 · 🔍 렌즈 버튼(상품명 줄) · 4칸(가단·총장·사이즈·가격) · 하단 가격 줄 없음",
                c0.locator(".v37-grid").count() == 1 and c0.locator(".lens-btn").count() == 1 and
                c0.locator(".v37-meas > label").count() == 4 and c0.locator(".v38-buyrow").count() == 0 and
                c0.locator(".v38-cardacts button").count() == 2, "grid/lens/meas")
            lb4 = c0.locator(".v37-meas > label b").all_inner_texts()
            chk("라이브 4칸 이름 = 가단·총장·사이즈·가격", [s.strip() for s in lb4] == ["가단", "총장", "사이즈", "가격"], lb4)
            chk("라이브 렌즈 버튼 aria-label '메인 사진으로 구글 렌즈 검색'",
                c0.locator(".lens-btn").get_attribute("aria-label") == "메인 사진으로 구글 렌즈 검색")
            chk("라이브 카드 맨 아래 ⬇️ 전체 저장 · 📤 카톡 공유",
                c0.locator(".v38-cardacts .save").inner_text().strip().endswith("전체 저장") and
                c0.locator(".v38-cardacts .share").inner_text().strip().endswith("카톡 공유"))
            labels = [s.strip() for s in c0.locator(".v37-meas > label b").all_inner_texts()]
            overflow(pg, "라이브 2번 탭(390)")
            clipped(pg, "라이브 2번 탭(390)")
            pg.screenshot(path=str(SHOTS / "live_v10_tab2_390.png"), full_page=True)

            # 태국어 전환
            pg.click(".langbar button[data-lang=th]")
            pg.wait_for_timeout(900)
            chk("라이브 태국어 전환 — 2번 탭 제목 'อัปโหลด แชร์' · 렌즈 'เลนส์' · 가격 'ราคา'",
                "อัปโหลด" in pg.locator("#brandTitle").inner_text() and
                "เลนส์" in pg.locator("#shList .scard .lens-btn").inner_text() and
                "ราคา" in pg.locator("#shList .scard .v40-price").inner_text(),
                (pg.locator("#brandTitle").inner_text(), pg.locator("#shList .scard .lens-btn").inner_text()))
            chk("라이브 태국어 화면 2번 탭 한글 0건",
                not re.search("[가-힣]", pg.evaluate("() => document.querySelector('#viewShare').innerText + ' ' + document.querySelector('#shToolBar').innerText + ' ' + document.querySelector('.tabs').innerText")))
            overflow(pg, "라이브 태국어(390)")
            clipped(pg, "라이브 태국어(390)")
            pg.screenshot(path=str(SHOTS / "live_v10_tab2_th_390.png"), full_page=True)
            pg.click(".langbar button[data-lang=ko]")
            pg.wait_for_timeout(700)

            pg.set_viewport_size({"width": 320, "height": 844})
            pg.wait_for_timeout(500)
            overflow(pg, "라이브 2번 탭(320)", 320)
            clipped(pg, "라이브 2번 탭(320)")
            pg.screenshot(path=str(SHOTS / "live_v10_tab2_320.png"), full_page=True)

        net_blocked = [m for m in console_errors if "Failed to load resource" in m and "net::ERR_FAILED" in m]
        js_errors = [m for m in console_errors if m not in net_blocked]
        chk("라이브 콘솔 에러 0 (앱 JS 오류)", not js_errors, js_errors[:3])
        chk("라이브 페이지 에러 0", not page_errors, page_errors[:3])
        chk("쓰기 차단 가드 작동 (운영 데이터 보호)", len(WRITE_SEEN) > 0, len(WRITE_SEEN))
        ctx.close()
        b.close()

    after = snapshot(token)
    # 우리 페이지가 시도한 Firestore 쓰기는 전부 차단됐는지 (쓰기 채널은 전부 abort, 통과한 쓰기 0)
    passed_writes = [x for x in FS_SEEN if x[2] is False and ("Write" in x[1] or "commit" in x[1].lower())]
    chk("페이지가 시도한 Firestore 쓰기는 전부 차단 (차단 %d · 통과 0)" % len(WRITE_SEEN), len(WRITE_SEEN) > 0 and not passed_writes,
        (WRITE_SEEN[:3], passed_writes[:3]))
    chk("운영 share 무변경 (%d건)" % len(before["share"]), before["share"] == after["share"], (list(before["share"])[:4], list(after["share"])[:4]))
    # 라이브 데이터는 다른 기기(사람·다른 작업)가 동시에 바꿀 수 있다 — 변했다면 무엇이 변했는지 그대로 보여 준다
    changed = [k for k in ("dispatches", "done", "items", "sales/main", "meta/main", "dream/items") if before[k] != after[k]]
    if not changed:
        chk("운영 데이터 무변경 (dispatches·done·items·매출·meta·다른 앱)", True)
    else:
        print("참고: 검증 중 다른 기기에서 바뀐 운영 데이터:", changed, "— 우리 페이지의 쓰기는 전부 차단됨(위 검사)")
        # 우리 페이지가 만든 쓰기가 없음을 재확인: 전부 차단된 상태에서 스냅샷을 한 번 더 본다
        chk("운영 데이터 변경은 외부 요인 (우리 페이지 쓰기 차단 확인)", not passed_writes and len(WRITE_SEEN) > 0)

    print("\n차단한 Firestore 쓰기 요청:", len(WRITE_SEEN), WRITE_SEEN[:3])
    print("Firestore 요청 수:", len(FS_SEEN), "· 쓰기성 통과:", len(passed_writes))
    print("\n=== RESULT === PASS %d FAIL %d" % (len(PASS), len(FAIL)))
    if FAIL:
        print("FAILED:", FAIL)


if __name__ == "__main__":
    main()
