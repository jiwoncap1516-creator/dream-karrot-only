"""🥕 드림 당근셀러 v7 — 라이브 URL 읽기 전용 검증 (390×844)
   · Firestore 쓰기 채널(/Write/channel)을 전부 막아 운영 데이터를 절대 건드리지 않는다.
   · 앱을 열기 전/후로 dispatches·done·items·share·sales·meta 를 REST 로 읽어 같은지 확인한다.
   검증: v7 — 3번 탭 첫 화면 = 전체 출고지시서 목록(버튼 안 눌러도) · 상단 집계(오늘 출고 · 전체 지시서 — 자기 지시서만,
        KST 오늘 MM/DD) · 날짜별 묶음(중복 0) · 📊 매출확인 · ✏️ 수정/🗑️ 삭제/↩️ 복구 버튼 · 기존 B006 호환 · 한·태·영 · sw v7
   실행: LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu \\
         python3 work/dream-karrot-only-pwa/_test/live_check.py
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
BANNED = ["번장", "번개장터", "번개", "bun" + "jang", "Bun" + "jang", "피클"]

SRV_KEY = "AIzaSyCoZde-lypuS1SPmrItZVVDjgeOl_7FV0A"
PROJECT = "dream-karrot-shop"
SHOP = "dream-karrot-only"
DOCS = "https://firestore.googleapis.com/v1/projects/%s/databases/(default)/documents/" % PROJECT

PASS, FAIL = [], []
WRITE_SEEN = []


def kst_today():
    d = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)
    return "%02d/%02d" % (d.month, d.day)


def norm_date(s):
    v = str(s or "").strip()
    if not v:
        return ""
    m = re.search(r"(\d{4})\s*[\/\-.]\s*(\d{1,2})\s*[\/\-.]\s*(\d{1,2})", v)
    if m:
        return "%02d/%02d" % (int(m.group(2)), int(m.group(3)))
    m = re.search(r"(\d{1,2})\s*[\/\-.월]\s*(\d{1,2})", v)
    if m:
        return "%02d/%02d" % (int(m.group(1)), int(m.group(2)))
    if re.fullmatch(r"\d{4}", v):
        return v[:2] + "/" + v[2:]
    return v


def won(n):
    return "{:,}".format(int(n))


def chk(name, ok, extra=""):
    if ok:
        PASS.append(name)
        print("OK   " + name)
    else:
        FAIL.append(name)
        print("FAIL " + name + (" :: " + str(extra)[:300] if extra else ""))


def http(url):
    req = urllib.request.Request(url)
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, b""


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
    d = fs_req("shops/%s?pageSize=300" % path, token)
    return d.get("documents", [])


def snapshot(token):
    snap = {}
    for col in ("items", "share", "dispatches", "done"):
        snap[col] = {d["name"].split("/")[-1]: d.get("fields", {}) for d in fs_list(SHOP + "/" + col, token)}
    for p in ("sales/main", "meta/main"):
        d = fs_req("shops/%s/%s" % (SHOP, p), token)
        snap[p] = d.get("fields", {}) if "__error" not in d else {"__error": d["__error"]}
    snap["dream/items"] = len(fs_list("dream/items", token))
    snap["seori/dispatches"] = len(fs_list("seori-karrot/dispatches", token))
    return snap


def fval(fields, key):
    f = (fields or {}).get(key) or {}
    if "stringValue" in f:
        return f["stringValue"]
    if "integerValue" in f:
        return int(f["integerValue"])
    return ""


def fs_guard(route):
    if "/Write/channel" in route.request.url or "Commit" in route.request.url:
        WRITE_SEEN.append(route.request.url[:100])
        return route.abort()
    return route.continue_()


def main():
    token = fs_token()
    before = snapshot(token)
    print("라이브 dispatches:", list(before["dispatches"].keys()), "· done:", list(before["done"].keys()))

    # 라이브 dispatches 로 기대값 계산 (이 앱 자기 지시서만 — shops/dream-karrot-only)
    today_k = kst_today()
    live_disp = [{"id": k, "kdate": fval(v, "kdate"), "price": int(fval(v, "price") or 0),
                  "name": fval(v, "name"), "no": fval(v, "no"), "kno": fval(v, "kno")}
                 for k, v in before["dispatches"].items()]
    exp_today = [d for d in live_disp if norm_date(d["kdate"]) == today_k]
    exp_all_sum = sum(d["price"] for d in live_disp)
    live_done = [{"price": int(fval(v, "price") or 0)} for v in before["done"].values()]
    exp_done_sum = sum(d["price"] for d in live_done)

    st, body = http(URL)
    chk("라이브 index.html HTTP 200", st == 200, st)
    chk("서빙된 index.html = 로컬과 동일(md5)",
        hashlib.md5((ROOT / "index.html").read_bytes()).hexdigest() == hashlib.md5(body).hexdigest())
    live_txt = body.decode("utf-8", "ignore")
    chk("라이브 index.html 에 v6 개편 포함 (집계 카드·날짜 묶음·매출확인·수정/삭제/복구)",
        all(s in live_txt for s in ("dks-stats", "dks-dgrp", "data-kstat", "ksSalesOpen", "dks-cacts", "shareDeleteUndo", "stUndo")))
    chk("라이브 index.html 에 사진 순서 무관 문구", "순서 상관없이" in live_txt and "사진 1" in live_txt)
    chk("라이브 index.html 금지 문구 0건", not any(w in live_txt for w in BANNED),
        [w for w in BANNED if w in live_txt])
    for f in ("manifest.webmanifest", "sw.js", "icon-180.png", "icon-192.png", "icon-512.png", "NotoSansThai.ttf"):
        s, b = http(URL + f)
        chk("라이브 %s HTTP 200" % f, s == 200 and len(b) > 100, s)
    _, swb = http(URL + "sw.js")
    chk("sw.js 캐시 버전 dream-karrot-only-v7", b"dream-karrot-only-v7" in swb)
    chk("라이브 index.html 에 자료 분리 문구 (shops/dream-karrot-only · dkonly_)",
        "shops/dream-karrot-only" in live_txt and "dkonly_" in live_txt and "seori-karrot" not in live_txt)

    console_errors, page_errors = [], []
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                            is_mobile=True, has_touch=True, locale="ko-KR", timezone_id="Asia/Seoul")
        ctx.route("https://firestore.googleapis.com/**", fs_guard)
        ctx.route("https://api.openai.com/**", lambda r: r.abort())
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: page_errors.append(str(e)))
        pg.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
        pg.on("dialog", lambda d: d.accept())
        pg.goto(URL, wait_until="domcontentloaded")
        pg.wait_for_function("window.__dk && window.__dk.sync.mode === 'live'", timeout=45000)
        pg.wait_for_function("window.__dk.readAIKey && window.__dk.readAIKey().length > 10", timeout=20000)
        pg.wait_for_timeout(900)

        chk("라이브 제목 🥕 드림 당근셀러", pg.title() == "🥕 드림 당근셀러", pg.title())
        chk("라이브 클라우드 읽기 연결", pg.evaluate("window.__dk.sync.mode") == "live")
        chk("쓰기 차단 가드 작동 (운영 데이터 보호)", len(WRITE_SEEN) > 0, len(WRITE_SEEN))
        chk("라이브 3탭", pg.evaluate("[...document.querySelectorAll('.tabs button .tl')].map(e=>e.textContent).join('|')") ==
            "촬영·분할|상품 다운|당근 출고")

        pg.click(".tabs button[data-tab=kship]")
        pg.wait_for_selector("#viewKship .dks-tabs2")
        pg.wait_for_function("window.__dk.ks.loaded === true", timeout=25000)
        pg.wait_for_timeout(800)
        n_disp = pg.evaluate("window.__dk.ks.dispatches.length")

        # ── v7 — 3번 탭 첫 화면 = 전체 출고지시서 목록 ──────────────
        sub0 = pg.evaluate("window.__dk.ks.sub")
        chk("라이브 v7 — 3번 탭 첫 화면 = 📋 출고지시서 목록 (버튼 안 눌러도 전체 지시서 %d건이 바로 보임)" % n_disp,
            sub0 == "list" and
            (pg.evaluate("!!document.querySelector('#viewKship .dks-list') && !!document.querySelector('#viewKship .dks-card')") if n_disp
             else pg.evaluate("!!document.querySelector('#viewKship .dks-emptybox')")), sub0)
        chk("라이브 v7 — 목록 칸이 켜져 있음 ([📋 출고지시서 (N건)] on · 만들기 칸 off)",
            pg.evaluate("[...document.querySelectorAll('#viewKship .dks-t2')].map(b => b.classList.contains('on'))") == [False, True],
            pg.evaluate("[...document.querySelectorAll('#viewKship .dks-t2')].map(b => b.classList.contains('on'))"))
        pg.screenshot(path=str(SHOTS / "live_v7_00_first_list_ko.png"), full_page=True)

        # ── 상단 2칸 바 ─────────────────────────────────────────
        bar = pg.evaluate("""() => {
          const btns = [...document.querySelectorAll('#viewKship .dks-tabs2 button')];
          return { n: btns.length, labels: btns.map(b => b.innerText.replace(/\\n/g,' ')),
                   h: btns.map(b => Math.round(b.getBoundingClientRect().height)) };
        }""")
        chk("라이브 상단 2칸 전환 바 [📝 출고지시서 만들기] | [📋 출고지시서 (N건)]",
            bar["n"] == 2 and bar["labels"][0].replace(" ", "") == "📝출고지시서만들기" and
            bar["labels"][1].startswith("📋 출고지시서") and min(bar["h"]) >= 56, bar)

        # ── 상단 집계 — 자기 지시서만, KST 오늘 MM/DD ──────────────
        sp = pg.evaluate("""() => {
          const t = s => { const e = document.querySelector(s); return e ? e.textContent.trim() : null; };
          const sb = document.querySelector('#viewKship .dks-salesbtn');
          return { todayCnt: t('[data-kstat=today-count]'), todayAmt: t('[data-kstat=today-amt]'),
                   allCnt: t('[data-kstat=all-count]'), allAmt: t('[data-kstat=all-amt]'),
                   salesBtn: t('#viewKship .dks-salesbtn'),
                   btnH: sb ? Math.round(sb.getBoundingClientRect().height) : 0 };
        }""")
        chk("라이브 상단 집계 — 오늘 출고 %d건 · %s원 (KST 오늘 %s · 자기 지시서만)" %
            (len(exp_today), won(sum(d["price"] for d in exp_today)), today_k),
            sp["todayCnt"] == "%d건" % len(exp_today) and
            sp["todayAmt"].replace(" ", "") == "%s원" % won(sum(d["price"] for d in exp_today)), sp)
        chk("라이브 상단 집계 — 전체 지시서 %d건 · %s원" % (len(live_disp), won(exp_all_sum)),
            sp["allCnt"] == "%d건" % len(live_disp) and sp["allAmt"].replace(" ", "") == "%s원" % won(exp_all_sum), sp)
        chk("라이브 상단에 작은 📊 매출확인 버튼 (높이 40px 이하)",
            sp["salesBtn"] == "📊 매출확인" and 0 < sp["btnH"] <= 40, sp)

        sub = pg.evaluate("window.__dk.ks.sub")
        if sub != "make":
            pg.click("#viewKship .dks-t2[data-v=make]")
            pg.wait_for_timeout(300)
        chk("라이브 만들기 화면 — 사진 1·사진 2 (순서 상관없음) · 5칸",
            pg.evaluate("[...document.querySelectorAll('#viewKship .dks-slot .lbl')].map(e=>e.textContent).join('|')") == "사진 1|사진 2" and
            "순서 상관없이" in pg.evaluate("document.querySelector('#viewKship .dks-hintline').innerText") and
            "올린 사진 2장이 모두" in pg.evaluate("document.querySelector('#viewKship .dks-dock .note').innerText"))
        pg.screenshot(path=str(SHOTS / "live_v6_01_make_ko.png"), full_page=True)

        # ── 지시서 목록 — 날짜 묶음 · 카드 · 버튼 ───────────────────
        pg.click("#viewKship .dks-t2[data-v=list]")
        pg.wait_for_timeout(700)
        chk("라이브 지시서 화면 — 일괄 바(전체 선택·출고완료·복구) · 카드",
            pg.evaluate("!!document.querySelector('#viewKship .dks-all') && !!document.querySelector('#viewKship .dks-bk-done') && !!document.querySelector('#viewKship .dks-bk-undo')") and
            (n_disp == 0 or pg.evaluate("!!document.querySelector('#viewKship .dks-card')")))
        gs = pg.evaluate("""() => [...document.querySelectorAll('#viewKship .dks-dgrp')].map(g => ({
          date: g.getAttribute('data-date'),
          meta: g.querySelector('.dks-dmeta') ? g.querySelector('.dks-dmeta').textContent : '',
          lbl: g.querySelector('.dks-dlbl') ? g.querySelector('.dks-dlbl').textContent : '',
          n: g.querySelectorAll('.dks-card').length,
          today: !!g.querySelector('.dks-today'),
          sum: [...g.querySelectorAll('.dks-card .dks-cprice b')].reduce((a, b) => a + parseInt(b.textContent.replace(/[^0-9]/g, ''), 10), 0)
        }))""")
        dates = [g["date"] for g in gs]
        chk("라이브 날짜별 묶음 — 날짜 그룹 중복 0건 · 헤더 건수·소계 = 카드 합",
            len(dates) == len(set(dates)) and
            all(g["meta"] == "%d건 · %s원" % (g["n"], won(g["sum"])) for g in gs) and
            sum(g["n"] for g in gs) == n_disp, gs)
        if live_disp:
            exp_dates = sorted(set(norm_date(d["kdate"]) or "__none__" for d in live_disp))
            chk("라이브 날짜 그룹이 라이브 지시서의 정규화 날짜와 일치 (%s)" % exp_dates,
                sorted(dates) == exp_dates, (dates, exp_dates))

        if n_disp:
            card = pg.evaluate("""() => {
              const c = document.querySelector('#viewKship .dks-card'); if (!c) return null;
              return { txt: c.innerText.replace(/\\n/g, ' | '), photos: c.querySelectorAll('.dks-photos .dks-ph img').length,
                       knoFont: c.querySelector('.dks-kno b') ? parseFloat(getComputedStyle(c.querySelector('.dks-kno b')).fontSize) : 0,
                       w: Math.round(c.getBoundingClientRect().width), ck: !!c.querySelector('.dks-ck'),
                       btns: [...c.querySelectorAll('button:not(.dks-ph)')].map(b => b.innerText.trim()).filter(Boolean) };
            }""")
            chk("라이브 기존 지시서(B006) 호환 — 사진 한 장 · 수거번호 크게 · 값 그대로",
                card is not None and card["photos"] == 1 and card["knoFont"] >= 18 and "B006" in card["txt"] and
                "당근 560꽃" in card["txt"] and "블랙야크" in card["txt"], card)
            chk("라이브 카드 — 폭이 한 칸 전체 · 개별 체크 · ✏️ 수정 · 🗑️ 삭제 버튼",
                card is not None and card["w"] >= 340 and card["ck"] and
                sorted(card["btns"]) == sorted(["✓", "✏️ 수정", "🗑️ 삭제"]), card)
            chk("라이브 카드에서 뺀 것 — 카톡·수거일별·전단계 없음",
                "카톡" not in pg.evaluate("document.getElementById('viewKship').innerText") and
                "수거일별" not in pg.evaluate("document.getElementById('viewKship').innerText"))
        pg.screenshot(path=str(SHOTS / "live_v6_02_list_ko.png"), full_page=True)

        # 개별 체크 → 버튼 라벨 (실제 쓰기는 차단되어 서버는 그대로)
        if n_disp:
            pg.locator("#viewKship .dks-card").first.locator(".dks-ck").click()
            pg.wait_for_timeout(500)
            chk("라이브 개별 체크 → 선택 1건 · ✅ 출고완료 (1건) 로 바뀜",
                pg.evaluate("Object.keys(window.__dk.ks.sel).length") == 1 and
                "1건" in pg.evaluate("document.querySelector('#viewKship .dks-bk-done').textContent") and
                not pg.evaluate("document.querySelector('#viewKship .dks-bk-done').disabled"))
            pg.click("#viewKship .dks-all")
            pg.wait_for_timeout(250)
            chk("라이브 전체 선택 다시 누르면 전체 해제", pg.evaluate("Object.keys(window.__dk.ks.sel).length") == 0)
            pg.click("#viewKship .dks-all")
            pg.wait_for_timeout(250)
            chk("라이브 전체 선택 → %d건 전부 체크" % n_disp,
                pg.evaluate("Object.keys(window.__dk.ks.sel).length") == n_disp and
                pg.evaluate("document.querySelector('#viewKship .dks-all').getAttribute('aria-checked')") == "true")
            pg.screenshot(path=str(SHOTS / "live_v6_03_list_selected_ko.png"), full_page=True)
            pg.click("#viewKship .dks-all")
            pg.wait_for_timeout(200)

        # ── 📊 매출확인 시트 (읽기 전용 — 라이브 done 이력) ────────────
        pg.click("#viewKship .dks-salesbtn")
        pg.wait_for_selector("#ksSalesSheet.on")
        pg.wait_for_timeout(400)
        mod = pg.evaluate("""() => ({
          allCnt: document.querySelector('[data-km=all-cnt]').textContent,
          allAmt: document.querySelector('[data-km=all-amt]').textContent.replace(/\\s/g,''),
          pCnt: document.querySelector('[data-km=period-cnt]') ? document.querySelector('[data-km=period-cnt]').textContent : '',
          pAmt: document.querySelector('[data-km=period-amt]') ? document.querySelector('[data-km=period-amt]').textContent.replace(/\\s/g,'') : '',
          days: document.querySelectorAll('#ksSalesSheet .dks-mday').length,
          hasFrom: !!document.querySelector('#ksFrom'), hasTo: !!document.querySelector('#ksTo'),
          txt: document.querySelector('#ksSalesSheet').innerText.replace(/\\n/g, ' | ').slice(0, 200)
        })""")
        chk("라이브 📊 매출확인 — 전체 출고완료 매출 %d건 · %s원 (라이브 done)" % (len(live_done), won(exp_done_sum)),
            mod["allCnt"] == "%d건" % len(live_done) and mod["allAmt"] == "%s원" % won(exp_done_sum), mod)
        chk("라이브 매출확인 — 기간조회(시작일~종료일) · 날마다 매출 칸 있음",
            mod["hasFrom"] and mod["hasTo"] and ("기간조회 매출" in mod["txt"]) and ("날마다 매출" in mod["txt"]), mod["txt"])
        pg.screenshot(path=str(SHOTS / "live_v6_04_sales_modal_ko.png"), full_page=True)
        pg.click("#ksSalesSheet [data-close=ksSalesSheet]")
        pg.wait_for_timeout(250)

        th0 = pg.evaluate("document.documentElement.scrollWidth <= 390 && document.body.scrollWidth <= 390")
        pg.click("#langBar button[data-lang=th]")
        pg.wait_for_timeout(500)
        th = pg.evaluate("document.getElementById('viewKship').innerText")
        chk("라이브 태국어 — ส่งวันนี้ · ใบสั่งส่งทั้งหมด · ตรวจยอดขาย · แก้ไข · ลบ · กู้คืน",
            pg.evaluate("document.documentElement.lang") == "th" and
            all(w in th for w in ("ส่งวันนี้", "ใบสั่งส่งทั้งหมด", "ตรวจยอดขาย", "แก้ไข", "ลบ", "กู้คืน")), th[:220])
        pg.screenshot(path=str(SHOTS / "live_v6_05_list_th.png"), full_page=True)
        pg.click("#langBar button[data-lang=en]")
        pg.wait_for_timeout(500)
        en = pg.evaluate("document.getElementById('viewKship').innerText")
        chk("라이브 영어 — Today ship · All sheets · 📊 Sales · ✏️ Edit · 🗑️ Delete · Shipped · Undo",
            all(w in en for w in ("Today ship", "All sheets", "📊 Sales", "✏️ Edit", "🗑️ Delete", "Shipped", "Undo")), en[:220])
        pg.screenshot(path=str(SHOTS / "live_v6_06_list_en.png"), full_page=True)
        pg.click("#langBar button[data-lang=ko]")
        pg.wait_for_timeout(300)

        chk("라이브 가로 넘침 없음",
            th0 and pg.evaluate("document.documentElement.scrollWidth <= 390 && document.body.scrollWidth <= 390"))
        harness = ("Failed to load resource", "net::ERR_FAILED", "WebChannel", "net::ERR_ABORTED")
        real_err = [e for e in console_errors if not any(h in e for h in harness)]
        chk("라이브 콘솔 에러 0건 (쓰기 차단 로그 제외)", len(real_err) == 0, real_err[:4])
        chk("라이브 페이지 에러 0건", len(page_errors) == 0, page_errors[:4])
        ctx.close()
        b.close()

    after = snapshot(token)
    chk("라이브 dispatches 무변경", before["dispatches"] == after["dispatches"],
        (list(before["dispatches"]), list(after["dispatches"])))
    chk("라이브 done·items·share 무변경",
        before["done"] == after["done"] and before["items"] == after["items"] and before["share"] == after["share"])
    chk("라이브 sales·meta 무변경", before["sales/main"] == after["sales/main"] and before["meta/main"] == after["meta/main"])
    chk("다른 앱 shops/dream · seori-karrot 무변경",
        before["dream/items"] == after["dream/items"] and before["seori/dispatches"] == after["seori/dispatches"])

    print("\n=== RESULT ===")
    print("PASS", len(PASS), "FAIL", len(FAIL))
    if FAIL:
        print("FAILED:", FAIL)
    if console_errors:
        print("CONSOLE(차단 로그 포함):", console_errors[:3])


if __name__ == "__main__":
    main()
