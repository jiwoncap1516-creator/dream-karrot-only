"""🥕 드림 당근셀러 — B006 실제 등록 (라이브 3번 탭 · 390×844)
   김민태 님 카톡 첫 판매 건 → 상품 사진 1장 + 5칸 → 📋 출고지시서 만들기 → Firestore(shops/dream-karrot-only/dispatches)

   실행:
   LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu \
   python3 work/dream-karrot-only-pwa/_test/b006_register.py
"""
import json
import pathlib
import sys
import time
import urllib.request
import urllib.error
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
WS = ROOT.parent.parent
SHOTS = ROOT / "_test"
URL = "https://jiwoncap1516-creator.github.io/dream-karrot-only/"
PHOTO = WS / "attachments/2026-12-17/35845-3a08ef536d1847d4b5e81c2789500296.jpg"

FIELDS = {
    "no": "B006",
    "kdate": "12/18",
    "kno": "당근 560꽃",
    "name": "블랙야크 키즈 경량 다운 패딩 120 블랙",
    "price": "18000",
}

SRV_KEY = "AIzaSyCoZde-lypuS1SPmrItZVVDjgeOl_7FV0A"
PROJECT = "dream-karrot-shop"
SHOP = "dream-karrot-only"
DOCS = "https://firestore.googleapis.com/v1/projects/%s/databases/(default)/documents/" % PROJECT

log = []


def say(msg):
    log.append(msg)
    print(msg, flush=True)


def http(url, method="GET", data=None, headers=None):
    req = urllib.request.Request(url, method=method, data=data, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, {}


def token():
    st, j = http("https://identitytoolkit.googleapis.com/v1/accounts:signUp?key=" + SRV_KEY,
                 "POST", json.dumps({"returnSecureToken": True}).encode(),
                 {"Content-Type": "application/json"})
    return j["idToken"]


def plain(v):
    if not isinstance(v, dict):
        return v
    for k in ("stringValue", "integerValue", "doubleValue", "booleanValue", "timestampValue"):
        if k in v:
            return v[k]
    if "mapValue" in v:
        return {kk: plain(vv) for kk, vv in (v["mapValue"].get("fields") or {}).items()}
    return v


def ls(path, tok):
    st, j = http(DOCS + path + "?pageSize=200", headers={"Authorization": "Bearer " + tok})
    return j.get("documents", []) if st == 200 else []


def dispatches(tok):
    out = []
    for d in ls("shops/%s/dispatches" % SHOP, tok):
        out.append({k: plain(v) for k, v in (d.get("fields") or {}).items()})
    return out


def main():
    tok = token()
    before_dream = len(ls("shops/dream/items", tok))
    before = dispatches(tok)
    say("등록 전 dispatches=%d · shops/dream/items=%d · 사진=%s (%.0fKB)"
        % (len(before), before_dream, PHOTO.name, PHOTO.stat().st_size / 1024))
    for b in before:
        say("   이미 있음: %s %s %s %s" % (b.get("no"), b.get("kno"), b.get("kdate"), b.get("name")))
    dup = [b for b in before if str(b.get("no", "")).upper() == "B006"]
    if dup:
        say("!! B006 이 이미 있습니다 — 중복 등록하지 않고 멈춥니다.")
        return 1

    errs = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                            is_mobile=True, has_touch=True, locale="ko-KR", timezone_id="Asia/Seoul")
        ctx.route("https://api.openai.com/**", lambda r: r.abort())   # AI 자동채움은 끄고 확정된 5칸을 직접 넣는다
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errs.append("page:" + str(e)))
        pg.on("dialog", lambda d: d.accept())
        pg.goto(URL, wait_until="domcontentloaded")
        pg.wait_for_function("window.__dk && window.__dk.sync.mode === 'live'", timeout=45000)
        say("라이브 연결 live · 제목=%r" % pg.title())

        pg.click(".tabs button[data-tab=kship]")
        pg.wait_for_timeout(600)
        if pg.query_selector("[data-dks=toggle]"):
            pg.click("[data-dks=toggle]")
            pg.wait_for_timeout(400)
        say("3번 탭 열림 · 사진칸=%s" % pg.evaluate(
            "[...document.querySelectorAll('#viewKship .dks-slot')].map(e=>e.querySelector('.lbl').textContent).join('|')"))

        # ① 상품 사진 — 실제 슬롯(1번)을 눌러 파일 선택창으로 올린다
        with pg.expect_file_chooser(timeout=8000) as fc:
            pg.click("#viewKship [data-dks=pick][data-i='0']")
        fc.value.set_files(str(PHOTO))
        pg.wait_for_timeout(2500)   # AI 는 차단 → 실패 처리 후 재렌더
        slots = pg.evaluate("document.querySelectorAll('#viewKship .dks-slot img').length")
        say("사진 업로드 후 이미지칸=%d · AI상태=%s" % (slots, pg.evaluate("window.__dk.ks.form.ai")))

        # ② 확정된 5칸 직접 입력
        pg.fill("#ksNo", FIELDS["no"])
        pg.fill("#ksKdate", FIELDS["kdate"])
        pg.fill("#ksKno", FIELDS["kno"])
        pg.fill("#ksName", FIELDS["name"])
        pg.fill("#ksPrice", FIELDS["price"])
        pg.dispatch_event("#ksKdate", "focusout")
        pg.wait_for_timeout(400)
        got = pg.evaluate("""() => ({no: document.getElementById('ksNo').value,
            kdate: document.getElementById('ksKdate').value, kno: document.getElementById('ksKno').value,
            name: document.getElementById('ksName').value, price: document.getElementById('ksPrice').value,
            form: Object.assign({}, window.__dk.ks.form, {photos: window.__dk.ks.form.photos.map(x => x ? 'yes' : '')})})""")
        say("입력 확인 화면값 = %s" % json.dumps({k: got[k] for k in ("no", "kdate", "kno", "name", "price")}, ensure_ascii=False))
        say("입력 확인 내부form = %s" % json.dumps(got["form"], ensure_ascii=False))
        pg.screenshot(path=str(SHOTS / "b006_before_submit_390.png"), full_page=True)

        # ③ 📋 출고지시서 만들기
        btn = pg.inner_text("#ksSubmit")
        say("버튼=%r" % btn)
        pg.click("#ksSubmit")
        pg.wait_for_selector("#viewKship .dks-doc", timeout=30000)
        pg.wait_for_timeout(1200)
        card = pg.evaluate("""() => { const d = document.querySelector('#viewKship .dks-doc');
            return {no: d.querySelector('.dks-bno').textContent, name: d.querySelector('.dks-docnm').textContent,
                    price: d.querySelector('.dks-docprice b').textContent, kno: d.querySelector('.dks-dockno b').textContent,
                    date: d.querySelector('.dks-docdt').textContent, img: !!d.querySelector('.dks-docphoto img'),
                    cells: [...d.querySelectorAll('.dks-cell')].map(c => c.innerText.replace(/\\n/g, ': ')).join(' / '),
                    head: document.querySelector('#viewKship .dks-sechead').innerText.replace(/\\n/g, ' '),
                    chips: [...document.querySelectorAll('#viewKship .dks-switch button')].map(b => b.innerText).join(' | '),
                    dayhead: [...document.querySelectorAll('#viewKship .dks-dayhead')].map(x => x.innerText.replace(/\\n/g, ' ')).join(' / '),
                    scrollW: document.documentElement.scrollWidth}; }""")
        say("지시서 카드 = %s" % json.dumps(card, ensure_ascii=False))
        pg.screenshot(path=str(SHOTS / "b006_kship_390.png"), full_page=True)
        say("스크린샷 저장 → %s" % (SHOTS / "b006_kship_390.png"))

        # ④ Firestore 반영 확인 (폴링)
        ok_doc = None
        for i in range(30):
            rows = [d for d in dispatches(tok) if str(d.get("no", "")).upper() == "B006"]
            if rows:
                ok_doc = rows[0]
                break
            time.sleep(1)
        if ok_doc:
            say("Firestore dispatches B006 = %s" % json.dumps(
                {k: v for k, v in ok_doc.items() if k != "src"}, ensure_ascii=False))
            say("   src(사진) 길이=%s · id=%s" % (len(str(ok_doc.get("src") or "")), ok_doc.get("id")))
        else:
            say("!! Firestore 에 B006 이 보이지 않습니다.")

        if errs:
            say("페이지 에러: %s" % errs[:3])
        ctx.close()

        # ⑤ 새 기기(빈 localStorage)에서 라이브 조회 재확인
        ctx2 = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                             is_mobile=True, has_touch=True, locale="ko-KR", timezone_id="Asia/Seoul")
        ctx2.route("https://api.openai.com/**", lambda r: r.abort())
        pg2 = ctx2.new_page()
        pg2.goto(URL, wait_until="domcontentloaded")
        pg2.wait_for_function("window.__dk && window.__dk.sync.mode === 'live'", timeout=45000)
        pg2.click(".tabs button[data-tab=kship]")
        pg2.wait_for_selector("#viewKship .dks-doc", timeout=30000)
        pg2.wait_for_timeout(1000)
        fresh = pg2.evaluate("""() => ({n: document.querySelectorAll('#viewKship .dks-doc').length,
            local: (JSON.parse(localStorage.getItem('dkonly_ks_v1') || '{}').dispatches || []).length,
            head: document.querySelector('#viewKship .dks-sechead').innerText.replace(/\\n/g, ' '),
            first: document.querySelector('#viewKship .dks-doc').innerText.replace(/\\n/g, ' | ')})""")
        say("새 기기 재조회 (localStorage 비어 있음) = %s" % json.dumps(fresh, ensure_ascii=False))
        pg2.screenshot(path=str(SHOTS / "b006_reload_390.png"), full_page=True)
        ctx2.close()
        b.close()

    after_dream = len(ls("shops/dream/items", tok))
    say("등록 후 shops/dream/items=%d (전 %d) — 다른 앱 DB %s" % (after_dream, before_dream,
        "무변경" if after_dream == before_dream else "!!! 변경됨"))
    say("결과 dispatches=%d" % len(dispatches(tok)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
