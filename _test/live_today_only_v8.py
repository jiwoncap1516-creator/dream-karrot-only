"""🥕 드림 당근셀러 v8 — 라이브 읽기 전용 검증 (390×844 · 320px)

   · GitHub Pages 에 실제로 올라간 파일(index.html · sw.js)이 로컬과 같은지 md5 로 맞춰 본다.
   · Firestore 쓰기 채널(/Write/channel)은 전부 막아 운영 데이터를 절대 건드리지 않는다(읽기만).
   · 확인: sw 캐시 v8 · 3번 탭 일괄 바 [전체 선택] 옆 [오늘만 체크] · 오늘 건만 체크/해제 · 내일 건 보존 ·
           오늘 0건 잠금 · 390/320 넘침 0 · 콘솔·페이지 에러 0 · 운영 데이터(B006 포함) 무변경

   실행: LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu \
         python3 work/dream-karrot-only-pwa/_test/live_today_only_v8.py
"""
import datetime
import hashlib
import json
import pathlib
import re
import urllib.request
import urllib.error
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
SHOTS = ROOT / "_test" / "shots"
SHOTS.mkdir(exist_ok=True)

URL = "https://jiwoncap1516-creator.github.io/dream-karrot-only/"
SW_VER = "dream-karrot-only-v8"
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


def http(url):
    try:
        with urllib.request.urlopen(url + ("&" if "?" in url else "?") + "cb=%d" % int(datetime.datetime.now().timestamp()),
                                    timeout=30) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, b""


WRITE_SEEN = []


def fs_guard(route):
    u = route.request.url
    try:
        b = route.request.post_data or ""
    except Exception:
        b = ""
    if "/Write/channel" in u or "Commit" in u or "batchWrite" in u or ":commit" in u:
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
  const box = b => { const r = b.getBoundingClientRect();
    return {l: Math.round(r.left), r: Math.round(r.right), t: Math.round(r.top), w: Math.round(r.width), h: Math.round(r.height)}; };
  const all = bar.querySelector('[data-dks=selall]');
  const td = bar.querySelector('[data-dks=seltoday]');
  const lab = el => { const s = el && el.querySelector('span:last-child'); return s ? s.textContent.trim() : ''; };
  const cnt = bar.querySelector('.dks-bk-cnt');
  return {
    all: all ? {label: lab(all), aria: all.getAttribute('aria-checked'), dis: all.disabled, ...box(all)} : null,
    td: td ? {label: lab(td), aria: td.getAttribute('aria-checked'), dis: td.disabled, ...box(td),
              dks: td.getAttribute('data-dks'), role: td.getAttribute('role')} : null,
    cnt: cnt ? cnt.innerText.replace(/\\s+/g, ' ').trim() : null,
    cntCut: cnt ? (cnt.scrollWidth > cnt.clientWidth) : null,
    bar: box(bar)
  };
}"""

SEL = """() => Object.keys(window.__dk.ks.sel || {}).sort()"""


def main():
    token = fs_token()
    before = snapshot(token)
    print("라이브 dispatches:", list(before["dispatches"].keys()), "· done:", list(before["done"].keys()))

    # ── 1. 서빙 파일 = 로컬 파일 (md5) ────────────────────────────────
    st, body = http(URL)
    chk("라이브 index.html HTTP 200", st == 200, st)
    chk("서빙된 index.html = 로컬 index.html (md5 일치)",
        hashlib.md5((ROOT / "index.html").read_bytes()).hexdigest() == hashlib.md5(body).hexdigest(),
        (hashlib.md5(body).hexdigest(), hashlib.md5((ROOT / "index.html").read_bytes()).hexdigest()))
    txt = body.decode("utf-8", "ignore")
    chk("라이브 index.html 에 [오늘만 체크] 포함 (data-dks=seltoday · dks-seltoday)",
        "seltoday" in txt and "dks-seltoday" in txt)
    st2, swb = http(URL + "sw.js")
    chk("라이브 sw.js HTTP 200 · 캐시 %s" % SW_VER, st2 == 200 and SW_VER.encode() in swb, st2)
    chk("서빙된 sw.js = 로컬 sw.js (md5 일치)",
        hashlib.md5((ROOT / "sw.js").read_bytes()).hexdigest() == hashlib.md5(swb).hexdigest())

    console_errors, page_errors = [], []
    today_k, tmw_k = kst_today(), kst_shift(1)
    print("KST 오늘:", today_k, "· 내일:", tmw_k)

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
        pg.click(".tabs button[data-tab=kship]")
        pg.wait_for_selector("#viewKship .dks-bulk")
        pg.wait_for_function("window.__dk.ks.loaded === true", timeout=25000)
        pg.wait_for_timeout(1500)

        # 라이브 목록은 건드리지 않고, 오늘/내일 표본을 이 폰 메모리에만 심어 동작을 본다
        pg.evaluate("""(o) => {
          const ks = window.__dk.ks;
          ks.sel = {};
          const mk = (id, no, name, price, kno, kdate) => ({ id, no, img: '', img2: '', src: '', name, price,
            kno, kdate, itemId: '', createdAt: Date.now() + Math.random(), updatedAt: Date.now() });
          ks.dispatches = ks.dispatches.filter(d => String(d.id).indexOf('lv_') !== 0);
          ks.dispatches.push(mk('lv_t1', 'A201', '오늘 표본 패딩', 45000, '당근 604D', o.today));
          ks.dispatches.push(mk('lv_t2', 'A202', '오늘 표본 니트', 32000, '당근 152동', o.today));
          ks.dispatches.push(mk('lv_m1', 'A203', '내일 표본 자켓', 21000, '당근 777동', o.tomorrow));
          ['lv_t1', 'lv_t2', 'lv_m1'].forEach(id => { ks.pushedAt[id] = Date.now(); });
          window.__dk.renderKs(true);
        }""", {"today": today_k, "tomorrow": tmw_k})
        pg.wait_for_timeout(400)
        recs = pg.evaluate("() => window.__dk.ks.dispatches.map(d => ({id:d.id, kdate:d.kdate}))")
        exp_today = sorted(d["id"] for d in recs if norm_date(d["kdate"]) == today_k)
        other_ids = sorted(d["id"] for d in recs if norm_date(d["kdate"]) != today_k)

        bar = pg.evaluate(BAR)
        chk("라이브 3번 탭 일괄 바에 [오늘만 체크] (data-dks=seltoday · role=checkbox · 라벨 오늘만 체크)",
            bar["td"] and bar["td"]["label"] == "오늘만 체크" and bar["td"]["role"] == "checkbox" and
            bar["td"]["dks"] == "seltoday", bar.get("td"))
        chk("라이브 [전체 선택] 바로 옆 · 같은 줄 · 같은 높이",
            bar["td"] and abs(bar["td"]["t"] - bar["all"]["t"]) <= 2 and 0 < (bar["td"]["l"] - bar["all"]["r"]) <= 12 and
            bar["td"]["h"] == bar["all"]["h"], (bar.get("all"), bar.get("td")))
        pg.screenshot(path=str(SHOTS / "live_v8_today_only_390.png"), full_page=True)

        pg.click("#viewKship [data-dks=seltoday]")
        pg.wait_for_timeout(250)
        chk("라이브 오늘만 체크 → 오늘 건만 (%d개)" % len(exp_today),
            pg.evaluate(SEL) == exp_today and all(i not in pg.evaluate(SEL) for i in other_ids),
            (pg.evaluate(SEL), exp_today))
        overflow(pg, "라이브 오늘만 체크(390)")

        pg.click("#viewKship [data-dks=seltoday]")          # 오늘 건 먼저 풀고
        pg.wait_for_timeout(200)
        pg.click("#viewKship .dks-card[data-id=lv_m1] [data-dks=ck]")   # 내일 건만 골라 둔 상태에서
        pg.wait_for_timeout(150)
        pg.click("#viewKship [data-dks=seltoday]")
        pg.wait_for_timeout(200)
        sel1 = pg.evaluate(SEL)
        pg.click("#viewKship [data-dks=seltoday]")
        pg.wait_for_timeout(200)
        chk("라이브 오늘만 체크 → 오늘 건 추가 + 내일 건 그대로",
            sel1 == sorted(["lv_m1"] + exp_today), (sel1, exp_today))
        chk("라이브 오늘만 체크 다시 → 오늘 건만 풀리고 내일 건 선택은 보존",
            pg.evaluate(SEL) == ["lv_m1"], (pg.evaluate(SEL), exp_today))
        pg.click("#viewKship .dks-card[data-id=lv_m1] [data-dks=ck]")
        pg.wait_for_timeout(150)

        pg.set_viewport_size({"width": 320, "height": 844})
        pg.wait_for_timeout(400)
        bar = pg.evaluate(BAR)
        chk("라이브 320px — 두 버튼 한 줄 유지 · '선택 N건' 잘리지 않음",
            bar["td"]["h"] == bar["all"]["h"] and bar["td"]["l"] > bar["all"]["r"] and bar["cntCut"] is False, bar)
        pg.screenshot(path=str(SHOTS / "live_v8_today_only_320.png"), full_page=True)
        overflow(pg, "라이브 오늘만 체크(320)", 320)

        net_blocked = [m for m in console_errors if "Failed to load resource" in m and "net::ERR_FAILED" in m]
        js_errors = [m for m in console_errors if m not in net_blocked]
        chk("라이브 콘솔 에러 0 (앱 JS 오류)", not js_errors, js_errors[:3])
        chk("라이브 페이지 에러 0", not page_errors, page_errors[:3])
        chk("쓰기 차단 가드 작동 (운영 데이터 보호)", len(WRITE_SEEN) > 0, len(WRITE_SEEN))

        pg.evaluate("""() => {
          const ks = window.__dk.ks;
          ks.dispatches = ks.dispatches.filter(d => String(d.id).indexOf('lv_') !== 0);
          ks.sel = {}; window.__dk.renderKs(true);
        }""")
        pg.wait_for_timeout(200)
        ctx.close()
        b.close()

    after = snapshot(token)
    chk("운영 dispatches 무변경", before["dispatches"] == after["dispatches"],
        (list(before["dispatches"]), list(after["dispatches"])))
    chk("운영 done 무변경 (B006 그대로 · %d건)" % len(before["done"]), before["done"] == after["done"],
        (list(before["done"]), list(after["done"])))
    b006 = [v for v in after["done"].values() if (v.get("no") or {}).get("stringValue") == "B006"]
    chk("B006 출고완료 기록 그대로 (12/18 · 18,000원)",
        len(b006) == 1 and (b006[0].get("kdate") or {}).get("stringValue") == "12/18" and
        (b006[0].get("price") or {}).get("integerValue", (b006[0].get("price") or {}).get("stringValue")) in ("18000", 18000),
        b006[:1])
    chk("운영 items / share / 매출 / meta / 다른 앱(dream) 무변경",
        before["items"] == after["items"] and before["share"] == after["share"] and
        before["sales/main"] == after["sales/main"] and before["meta/main"] == after["meta/main"] and
        before["dream/items"] == after["dream/items"])

    print("\n차단한 Firestore 쓰기 요청:", len(WRITE_SEEN))
    print("\n=== RESULT ===")
    print("PASS", len(PASS), "FAIL", len(FAIL), "OVERFLOW", len(OVERFLOW))
    if FAIL:
        print("FAILED:", FAIL)
    if OVERFLOW:
        print("OVERFLOW:", json.dumps(OVERFLOW, ensure_ascii=False)[:1200])


if __name__ == "__main__":
    main()
