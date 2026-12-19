"""🥕 드림 당근셀러 v10 — 🔍 렌즈 403 해결(sandbox iframe Origin: null) 회귀 + v9 2번 탭 로컬 Playwright 검증

   v9 — 2번 탭(업로드·공유)을 승인 시안(work/_karrot_lens_preview/preview_seller_tab2_lens_4col.png)대로 최신화
     · 상단 고정 1줄 툴바(☑️ 전체선택 · 🔍 상품명 검색 · 🗑 삭제) · ☑️ 오늘 올린 것 모두 선택 · 필터(미업로드/업로드 완료/전체)
     · 8/9컷 격자(1·메인 · 주요마크 · 상하/좌우 분할 · 확대 · 뒷면 · 마지막 컷 전폭) · 드래그로 순서 변경 · 눌러서 크게 보기 → 🗑️ 이 사진 삭제
     · + 사진 추가 · 🤖 AI 재분석 · ✨ AI 모델샷(자동(옷분위기)·남·여·키즈 → + 메인에 추가)
     · 상품명 오른쪽 🔍 렌즈 버튼 — 1·메인 정면 사진으로 구글 렌즈 검색(공개 https 주소면 uploadbyurl, data: 사진은 구글 렌즈 업로드로 새 탭)
     · 가단·총장·사이즈·가격 4칸 한 줄(가격은 넓고 크게) · 하단 가격 줄 삭제 · 카드 맨 아래 ⬇️ 전체 저장 · 📤 카톡 공유
     · 한·영·태 번역(DICT) 미번역 0건 · 390×844 · 320px 가로 넘침/글자 잘림/겹침 0건 · 번장/피클 금지 문구 0건
     · Firestore 경로는 shops/dream-karrot-only/** 만 쓴다 · 1번 탭 저장(meta.nextNo B 체계) · 3번 탭 렌더 유지

   안전: 운영 Firestore는 건드리지 않는다 — firebase 모듈을 /__fs 목으로 바꿔 끼우고, 로컬 서버만 쓴다.
   실행: LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu \\
         python3 work/dream-karrot-only-pwa/_test/test_v9_tab2_lens.py
"""
import os, sys, json, time, threading, http.server, base64, io, re, hashlib
from urllib.parse import urlparse, parse_qs, unquote
from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(HERE, "shots")
FILES = os.path.join(HERE, "fixtures")
os.makedirs(OUT, exist_ok=True)
PORT = 8867
RESULT = os.path.join(HERE, "v10_result.json")

LIB = ":".join(p for p in ["/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu", "/workspace/.pwlibs/root/usr/lib"] if os.path.isdir(p))
if LIB:
    os.environ["LD_LIBRARY_PATH"] = LIB

STORE = {}
LOCK = threading.Lock()
REQS = []
ERRS = []
PASS, FAIL = [], []
T0 = time.time()

BAN = re.compile("번장|번개장터|번개|피클|pickle", re.I)

V37_LBLS = ["메인", "주요마크 확대", "상하 분할", "좌우 분할", "확대", "뒷면", "원단 확대", "소매 확대", "마지막 컷"]
ANS = {
    "title": "베베드피노 플리스 자켓 브라운", "summary": "아우터 · 브라운 · 표기 100", "size": "100",
    "note": "따뜻한 플리스 자켓입니다.", "desc": "귀여운 베베드피노 플리스 자켓이에요.",
}
CORS = {"access-control-allow-origin": "*", "access-control-allow-headers": "*", "access-control-allow-methods": "POST, GET, OPTIONS"}
AI_CALLS = []


# ───────────────────────── 로컬 서버 + /__fs 목 ─────────────────────────
class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ROOT, **kw)

    def log_message(self, *a):
        pass

    def _json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store, max-age=0")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.startswith("/__fs/"):
            u = urlparse(self.path)
            q = parse_qs(u.query)
            path = [p for p in unquote(q.get("path", [""])[0]).split("/") if p]
            if u.path == "/__fs/get":
                with LOCK:
                    d = STORE.get("/".join(path))
                REQS.append(("read", "/".join(path)))
                return self._json({"exists": d is not None, "data": d or {}})
            if u.path == "/__fs/list":
                n = len(path)
                out = []
                with LOCK:
                    for k, v in STORE.items():
                        segs = k.split("/")
                        if len(segs) == n + 1 and segs[:n] == path and isinstance(v, dict):
                            out.append({"id": segs[-1], "data": v})
                REQS.append(("read", "/".join(path)))
                return self._json({"docs": out})
            return self._json({"error": "nope"}, 404)
        return super().do_GET()

    def do_POST(self):
        if self.path.startswith("/__fs/"):
            n = int(self.headers.get("Content-Length") or 0)
            try:
                body = json.loads(self.rfile.read(n) or b"{}")
            except Exception:
                return self._json({"error": "bad json"}, 400)
            key = "/".join(body.get("path") or [])
            if self.path == "/__fs/set":
                data = body.get("data") or {}
                with LOCK:
                    cur = STORE.get(key) or {}
                    new = dict(cur) if body.get("merge") else {}
                    new.update(data)
                    STORE[key] = new
                REQS.append(("write", key))
                return self._json({"ok": True})
            if self.path == "/__fs/delete":
                with LOCK:
                    STORE.pop(key, None)
                REQS.append(("write", key))
                return self._json({"ok": True})
        return self._json({"error": "nope"}, 404)


srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
time.sleep(0.25)
URL = "http://127.0.0.1:%d/index.html" % PORT

MOCK_APP = "let apps=[];export function initializeApp(conf){const a={conf};apps.push(a);return a;}export function getApps(){return apps;}export function getApp(){return apps[0];}"
MOCK_AUTH = "export function getAuth(app){return {currentUser:null};}export function signInAnonymously(auth){if(!auth.currentUser)auth.currentUser={uid:'u'+Math.random().toString(36).slice(2,8)};return Promise.resolve({user:auth.currentUser});}"
MOCK_FS = """
const BASE='/__fs';
export function getFirestore(){return {};}
export function collection(db,...path){return {type:'col',path};}
export function doc(a,...b){ if(b.length===1&&a&&a.type==='col') return {type:'doc',path:a.path.concat([b[0]])}; return {type:'doc',path:[a,...b].filter(x=>typeof x==='string'&&x!==undefined)}; }
function snapDoc(ref,j){return {id:ref.path[ref.path.length-1],exists:()=>!!j.exists,data:()=>j.data||{}};}
function snapCol(ref,j){return {forEach:(cb)=>{(j.docs||[]).forEach(d=>cb({id:d.id,data:()=>d.data,ref:{type:'doc',path:ref.path.concat([d.id])}}));}};}
export async function setDoc(ref,data,opt){const r=await fetch(BASE+'/set',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({path:ref.path,data,merge:!!(opt&&opt.merge)})});if(!r.ok)throw new Error('set '+r.status);return true;}
export async function getDoc(ref){const r=await fetch(BASE+'/get?path='+encodeURIComponent(ref.path.join('/')));return snapDoc(ref,await r.json());}
export async function getDocs(ref){const r=await fetch(BASE+'/list?path='+encodeURIComponent(ref.path.join('/')));return snapCol(ref,await r.json());}
export async function deleteDoc(ref){await fetch(BASE+'/delete',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({path:ref.path})});return true;}
export function onSnapshot(ref,cb,errCb){let last=null,stopped=false;async function tick(){if(stopped)return;try{const url=BASE+(ref.type==='doc'?'/get?path=':'/list?path=')+encodeURIComponent(ref.path.join('/'));const r=await fetch(url,{cache:'no-store'});const j=await r.json();const s=JSON.stringify(j);if(s!==last){last=s;try{if(ref.type==='doc')cb(snapDoc(ref,j));else cb(snapCol(ref,j));}catch(e){if(errCb)errCb(e);}}}catch(e){if(errCb)errCb(e);}if(!stopped)setTimeout(tick,250);}tick();return()=>{stopped=true;};}
export const serverTimestamp=()=>Date.now();
export function query(ref){return ref;} export function where(){return{};} export function orderBy(){return{};} export function limit(){return{};}
"""
MODS = {"firebase-app.js": MOCK_APP, "firebase-auth.js": MOCK_AUTH, "firebase-firestore.js": MOCK_FS}


def chk(name, ok, extra=""):
    if ok:
        PASS.append(name)
        print("OK   " + name)
    else:
        FAIL.append(name)
        print("FAIL " + name + (" :: " + str(extra)[:500] if extra else ""))


def get(path, default=None):
    with LOCK:
        v = STORE.get(path)
    return dict(v) if isinstance(v, dict) else default


def thumb_for(color, w=180, h=240):
    im = Image.new("RGB", (w, h), color)
    d = ImageDraw.Draw(im)
    d.rectangle([18, 18, w - 18, h - 18], outline=(250, 250, 250), width=5)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=55)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


TH1 = thumb_for((120, 70, 50))
TH2 = thumb_for((55, 80, 130))
TH3 = thumb_for((70, 110, 65))
_b = io.BytesIO()
_ai = Image.new("RGB", (360, 480), (210, 190, 170))
ImageDraw.Draw(_ai).rectangle([120, 90, 240, 420], fill=(40, 38, 36))
_ai.save(_b, "PNG")
AI_PNG = base64.b64encode(_b.getvalue()).decode()


def seed():
    now = int(time.time() * 1000)
    with LOCK:
        STORE.clear()
    put = lambda k, v: STORE.__setitem__(k, v)
    put("shops/dream-karrot-only/meta/main", {"nextNo": "B100", "updatedAt": now})
    put("shops/dream-karrot-only/share/sA028", {
        "no": "A028", "price": 18000, "name": "베베드피노 플리스 자켓 브라운 100",
        "chest": "41", "len": "56", "size": "100", "note": "아우터 · 브라운 · 표기 100",
        "desc": "귀여운 베베드피노 플리스 자켓이에요! 따뜻하고 편안한 착용감으로 아이들 데일리 룩에 딱이에요.",
        "ts": now, "at": now, "uid": "seed", "n": 8, "done": False, "doneAt": 0, "aiAt": now - 5000,
        "ths": [TH1] * 8,
    })
    for i in range(8):
        put("shops/dream-karrot-only/share/sA028/photos/p%d" % i,
            {"d": TH1 if i != 2 else TH2, "i": i, "kind": "cut", "lb": V37_LBLS[i], "at": now})
    put("shops/dream-karrot-only/share/sA027", {
        "no": "A027", "price": 55000, "name": "리바이스 501 빈티지 데님 32", "chest": "40", "len": "100", "size": "32",
        "note": "", "desc": "", "ts": now - 86400000, "at": now - 86400000, "uid": "seed", "n": 7,
        "done": True, "doneAt": now - 80000000, "aiAt": now - 86500000, "ths": [TH3] * 7,
    })
    for i in range(7):
        put("shops/dream-karrot-only/share/sA027/photos/q%d" % i, {"d": TH3, "i": i, "kind": "cut", "lb": V37_LBLS[i], "at": now})


def ai_route(route, request):
    if request.method == "OPTIONS":
        return route.fulfill(status=204, headers=CORS, body="")
    url = request.url
    if "/images/" in url:
        return route.fulfill(status=200, content_type="application/json", headers=CORS,
                             body=json.dumps({"data": [{"b64_json": AI_PNG}]}))
    if "/models" in url:
        return route.fulfill(status=200, content_type="application/json", headers=CORS,
                             body=json.dumps({"data": [{"id": "gpt-image-2"}, {"id": "gpt-4o-mini"}]}))
    try:
        AI_CALLS.append(json.loads(request.post_data or "{}"))
    except Exception:
        AI_CALLS.append({})
    body = {"id": "chatcmpl-mock", "object": "chat.completion",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": json.dumps(ANS, ensure_ascii=False)}, "finish_reason": "stop"}],
            "usage": {"total_tokens": 10}}
    return route.fulfill(status=200, content_type="application/json", headers=CORS, body=json.dumps(body))


MEASURE = r"""() => {
  const vw = window.innerWidth, de = document.documentElement;
  const off = [], clipped = [], hangul = [];
  const roots = ['#shToolBar', '#viewShare', 'header.top', '.tabs'];
  let all = [];
  roots.forEach(sel => document.querySelectorAll(sel + ' *').forEach(el => all.push(el)));
  all.forEach(el => {
    if (!(el instanceof HTMLElement)) return;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') return;
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) return;
    if (r.right > vw + 0.5 || r.left < -0.5) off.push({c: String(el.className || el.tagName).slice(0, 34), l: Math.round(r.left), rr: Math.round(r.right)});
    if (el.tagName === 'INPUT') {
      if (el.value && el.scrollWidth > el.clientWidth + 1) clipped.push({k: 'input', lab: el.getAttribute('aria-label') || el.id || '', v: el.value, sw: el.scrollWidth, cw: el.clientWidth});
      return;
    }
    if (el.scrollWidth > el.clientWidth + 1 && cs.overflow !== 'visible' && (cs.whiteSpace === 'nowrap' || cs.textOverflow === 'ellipsis'))
      clipped.push({c: String(el.className || el.tagName).slice(0, 34), t: (el.innerText || '').slice(0, 24), sw: el.scrollWidth, cw: el.clientWidth});
  });
  roots.forEach(sel => document.querySelectorAll(sel).forEach(root => {
    const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT); let n;
    while ((n = w.nextNode())) {
      const t = (n.nodeValue || '').trim(); if (!t) continue;
      if (/[가-힣]/.test(t)) {
        const p = n.parentNode, cs = p && getComputedStyle(p);
        if (cs && cs.display === 'none') continue;
        hangul.push(t.slice(0, 30));
      }
    }
  }));
  return {vw, scrollW: de.scrollWidth, bodyW: document.body.scrollWidth, off: off.slice(0, 8), clipped: clipped.slice(0, 10), hangul: hangul.slice(0, 20)};
}"""

OVERLAP = r"""() => {
  const res = [];
  document.querySelectorAll('#shList .scard').forEach(card => {
    const kids = [...card.children].filter(el => {
      const cs = getComputedStyle(el); const r = el.getBoundingClientRect();
      return cs.display !== 'none' && r.width > 0 && r.height > 0 && el.className !== 'seditnote';
    });
    for (let i = 1; i < kids.length; i++) {
      const a = kids[i - 1].getBoundingClientRect(), b = kids[i].getBoundingClientRect();
      if (b.top < a.bottom - 1.5) res.push({i, a: String(kids[i - 1].className).slice(0, 30), b: String(kids[i].className).slice(0, 30), ab: Math.round(a.bottom), bt: Math.round(b.top)});
    }
    const lr = card.querySelector('.v38-namerow'), nm = card.querySelector('.v38-namebox'), ln = card.querySelector('.lens-btn');
    if (lr && nm && ln) {
      const nr = nm.getBoundingClientRect(), lr2 = ln.getBoundingClientRect(), rr = lr.getBoundingClientRect(), cr = card.getBoundingClientRect();
      const rowMid = (rr.top + rr.bottom) / 2, lensMid = (lr2.top + lr2.bottom) / 2;
      if (!(lr2.left >= nr.right - 0.5)) res.push({k: 'lens-left', nl: Math.round(nr.right), ll: Math.round(lr2.left)});
      if (!(Math.abs(lensMid - rowMid) <= 4)) res.push({k: 'lens-row', rowMid, lensMid});
      if (lr2.right > cr.right) res.push({k: 'lens-over', lr: Math.round(lr2.right), cr: Math.round(cr.right)});
    }
    const meas = [...card.querySelectorAll('.v37-meas > label')].map(l => l.getBoundingClientRect());
    if (meas.length === 4) {
      const mids = meas.map(r => Math.round(r.top + r.height / 2));
      if (Math.max(...mids) - Math.min(...mids) > 2.5) res.push({k: 'meas-row', mids});
      for (let i = 1; i < 4; i++) if (meas[i].left < meas[i - 1].right - 0.5) res.push({k: 'meas-overlap', i});
    }
  });
  return res;
}"""


def make_ctx(b, w=390, lang="ko"):
    ctx = b.new_context(viewport={"width": w, "height": 844}, locale="ko-KR", timezone_id="Asia/Seoul",
                        accept_downloads=True, service_workers="block", device_scale_factor=2,
                        is_mobile=True, has_touch=True)
    return ctx


def open_page(ctx, tab="share", lang="ko", extra_init=""):
    pg = ctx.new_page()
    pg.on("console", lambda m: ERRS.append("console:" + m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: ERRS.append("pageerror:" + str(e)))
    pg.on("dialog", lambda d: d.accept())
    for name, body in MODS.items():
        pg.route("**/firebasejs/**/" + name, lambda route, request, body=body: route.fulfill(
            status=200, content_type="application/javascript", headers={"access-control-allow-origin": "*"}, body=body))
    pg.route("**/api.openai.com/**", ai_route)
    ctx.route("https://lens.google.com/**", lambda route, request: route.fulfill(
        status=200, content_type="text/html", body="<html><body>LENS OK</body></html>"))
    pg.add_init_script("""
        try {
          localStorage.setItem('dkonly_lang', '%s');
          localStorage.setItem('dk_openai_key', 'sk-testtesttesttesttesttest');
          window.__shared = [];
          navigator.share = function (o) { window.__shared.push({n: (o.files||[]).length, names: (o.files||[]).map(f => f.name)}); return Promise.resolve(); };
          navigator.canShare = function (o) { return !!(o && o.files && o.files.length); };
        } catch (e) {}
        %s
    """ % (lang, extra_init))
    pg.goto(URL + ("?tab=" + tab if tab else ""), wait_until="load")
    pg.wait_for_function("() => window.__dk && window.__dk.sync.mode === 'live'", timeout=25000)
    pg.wait_for_timeout(900)
    return pg


def measure(pg, label, w):
    r = pg.evaluate(MEASURE)
    chk("가로 넘침 0 (%s · %dpx)" % (label, w), r["scrollW"] <= w and r["bodyW"] <= w and not r["off"], r["off"])
    chk("글자 잘림 0 (%s · %dpx)" % (label, w), not r["clipped"], r["clipped"])
    if label.endswith("th") or label.endswith("en"):
        chk("미번역 한글 0 (%s · %dpx)" % (label, w), not r["hangul"], r["hangul"])
    return r


def main():
    src = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    sw = open(os.path.join(ROOT, "sw.js"), encoding="utf-8").read()

    # ── 0. 소스 정적 검사 ────────────────────────────────────────────────
    chk("소스에 번장/번개장터/피클 금지 문구 0건", not BAN.search(src), BAN.findall(src)[:5])
    chk("sw 캐시 dream-karrot-only-v10", "dream-karrot-only-v10" in sw)
    m = re.search(r"  var DICT = (\{.*?\});\n", src, re.S)
    D = json.loads(m.group(1))
    chk("DICT 한·영 키 수 동일 (%d/%d)" % (len(D["th"]), len(D["en"])), len(D["th"]) == len(D["en"]) and len(D["th"]) > 1000)

    def u(x):
        return x.replace("\\n", "\n").replace("\\'", "'").replace('\\"', '"').replace("\\\\", "\\")
    keys = set()
    for fn in ("T", "toast"):
        for mm in re.finditer(r"\b" + fn + r"\(\s*'((?:[^'\\]|\\.)*)'", src):
            keys.add(u(mm.group(1)))
        for mm in re.finditer(r'\b' + fn + r'\(\s*"((?:[^"\\]|\\.)*)"', src):
            keys.add(u(mm.group(1)))
    miss = sorted(k for k in keys if k not in D["th"] or k not in D["en"])
    chk("DICT 미번역 0건 (T/toast 키 %d개 전부 th·en 있음)" % len(keys), not miss, miss[:10])

    # ── 1. 390 ko : 렌더 · 구조 · 레이아웃 ─────────────────────────────
    seed(); ERRS.clear(); AI_CALLS.clear()
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = make_ctx(b, 390, "ko")
        pg = open_page(ctx, "share", "ko")
        pg.wait_for_selector("#shList .scard")
        pg.wait_for_timeout(1300)
        pg.screenshot(path=os.path.join(OUT, "v9_01_tab2_top_390.png"))
        pg.screenshot(path=os.path.join(OUT, "v9_01_tab2_full_390.png"), full_page=True)

        chk("하단 탭 3개 (찍기·분할 / 업로드·공유 / 당근 출고)",
            pg.locator(".tabs button").count() == 3 and
            pg.locator(".tabs button[data-tab=share] .tl").inner_text().strip() == "업로드·공유" and
            pg.locator(".tabs button[data-tab=capture] .tl").inner_text().strip() == "찍기·분할" and
            pg.locator(".tabs button[data-tab=kship] .tl").inner_text().strip() == "당근 출고")
        chk("2번 탭 헤더 제목 '📤 업로드 공유' · 부제 '사진 확인 · 가격 입력 · AI 재분석'",
            "업로드" in pg.locator("#brandTitle").inner_text() and pg.locator("#brandTitle").inner_text().strip().endswith("공유") and
            pg.locator("#brandSub").inner_text().strip() == "사진 확인 · 가격 입력 · AI 재분석")
        tb = pg.locator("#shToolBar")
        chk("상단 고정 1줄 툴바 보임 · 버튼 3개 (전체선택·검색·삭제)",
            tb.is_visible() and tb.locator("button").count() == 2 and tb.locator("input#shQ").count() == 1 and
            pg.locator("#shSelAll").inner_text().strip().endswith("전체선택") and pg.locator("#shBarDel").inner_text().strip().endswith("삭제"))
        st = tb.evaluate("el => { const r = el.getBoundingClientRect(); return {top: r.top, pos: getComputedStyle(el).position}; }")
        chk("툴바 sticky (헤더 바로 아래 고정)", st["pos"] == "sticky", st)
        chk("툴바에 피클/번장 버튼 없음", "피클" not in tb.inner_text() and tb.locator("#btnPickleUp").count() == 0)
        chk("☑️ 오늘 올린 것 모두 선택 버튼 · 오늘 1건", pg.locator("#shSelToday").is_visible() and pg.locator("#shTodayN").inner_text().strip() == "1")
        chk("필터 미업로드/업로드 완료/전체 (기본 미업로드)", pg.locator("#shFilter button").count() == 3 and
            pg.locator("#shFilter button.on").get_attribute("data-sf") == "wait")
        chk("목록 1장(A028, 미업로드) · 품번·배지·컷 수", pg.locator("#shList .scard").count() == 1 and
            pg.locator("#shList .scard .sno").inner_text().strip() == "A028" and
            "AI 저장됨" in pg.locator("#shList .scard .sbadge").inner_text() and "8컷" in pg.locator("#shList .scard .stm").inner_text())

        chk("8컷 격자 — 1·메인(품번 스탬프) + 2~7컷 + 8·마지막 컷 전폭 + 핸들",
            pg.locator("#shList .scard .v37-g5 .v37-cut").count() == 5 and
            pg.locator("#shList .scard .v37-g5 .v37-maincut").count() == 1 and
            pg.locator("#shList .scard .v37-bigcut").count() == 1 and
            pg.locator("#shList .scard .v37-mstamp").inner_text().strip() == "A028" and
            "8컷 분할" in pg.locator("#shList .scard .v37-sec b").inner_text() and
            "드래그로 순서 변경 · 눌러서 삭제" in pg.locator("#shList .scard .v37-sec > span").inner_text() and
            pg.locator("#shList .scard .v38-h").count() >= 8)
        chk("+ 사진 추가 버튼 있음", pg.locator("#shList .scard .v37-addph").inner_text().strip() == "+ 사진 추가")

        # 상품명 줄 + 🔍 렌즈
        chk("상품명 입력칸 값 · AI 배지", pg.locator("#shList .scard .v38-namerow .v37-lb").inner_text().startswith("상품명") and
            pg.input_value("#shList .scard .v38-namebox input") == "베베드피노 플리스 자켓 브라운 100")
        lens = pg.locator("#shList .scard .lens-btn")
        chk("🔍 렌즈 버튼 1개 · 글자 '렌즈' · aria-label/title",
            lens.count() == 1 and lens.inner_text().strip().endswith("렌즈") and
            lens.get_attribute("aria-label") == "메인 사진으로 구글 렌즈 검색" and
            "정면 1 · 메인 사진으로 구글 렌즈 시세 검색" in (lens.get_attribute("title") or ""))

        # 4칸 한 줄 · 가격 크게
        lab = pg.locator("#shList .scard .v37-meas > label")
        labs = [lab.nth(i).locator("b").inner_text().strip() for i in range(lab.count())]
        boxes = pg.evaluate("""() => [...document.querySelectorAll('#shList .scard .v37-meas > label')].map(l => {
            const r = l.getBoundingClientRect(); const inp = l.querySelector('input'); const cs = inp ? getComputedStyle(inp) : null;
            return {w: Math.round(r.width), h: Math.round(r.height), mid: Math.round(r.top + r.height / 2), fs: cs ? parseFloat(cs.fontSize) : 0, v: inp ? inp.value : ''};
        })""")
        chk("실측·가격 4칸 한 줄: 가단·총장·사이즈·가격", labs == ["가단", "총장", "사이즈", "가격"] and lab.count() == 4 and
            max(x["mid"] for x in boxes) - min(x["mid"] for x in boxes) <= 2, labs)
        chk("가격 칸이 확실히 넓고 크게 (폭 1.6배↑ · 높이 46 · 숫자 17px vs 12.5px)",
            boxes[3]["w"] >= boxes[0]["w"] * 1.6 and boxes[3]["h"] >= 46 and boxes[3]["fs"] >= 17 and boxes[0]["fs"] <= 13, boxes)
        chk("4칸 값: 가단 41 · 총장 56 · 사이즈 100 · 가격 18,000",
            boxes[0]["v"] == "41" and boxes[1]["v"] == "56" and boxes[2]["v"] == "100" and boxes[3]["v"] == "18,000", [x["v"] for x in boxes])
        chk("기존 하단 가격 줄(.v38-buyrow)·확인 버튼 없음",
            pg.locator("#shList .scard .v38-buyrow").count() == 0 and pg.locator("#shList .scard .v38-ok").count() == 0)
        chk("카드 맨 아래 ⬇️ 전체 저장 · 📤 카톡 공유 2개",
            pg.locator("#shList .scard .v38-cardacts button").count() == 2 and
            pg.locator("#shList .scard .v38-cardacts .save").inner_text().strip().endswith("전체 저장") and
            pg.locator("#shList .scard .v38-cardacts .share").inner_text().strip().endswith("카톡 공유"))
        chk("내용(AI) · 🤖 AI 재분석 · ✨ AI 모델샷(자동(옷분위기)·남·여·키즈·+ 메인에 추가)",
            pg.locator("#shList .scard .v37-ai .v37-reai").count() == 1 and
            pg.locator("#shList .scard .v37-mchip").count() == 4 and
            "키즈" in pg.locator("#shList .scard .v37-mchip[data-sex=k]").inner_text() and
            pg.locator("#shList .scard .v37-madd").inner_text().strip() == "+ 메인에 추가")

        ov = pg.evaluate(OVERLAP)
        chk("카드 안 요소 겹침 0 (블록 세로 안겹침 · 렌즈 오른쪽 정렬 · 4칸 한 줄)", not ov, ov[:4])
        measure(pg, "ko", 390)
        chk("번장/피클 금지 문구 DOM 0건", not BAN.search(pg.locator("body").inner_text()))

        # ── 렌즈 클릭 → 구글 렌즈 업로드 새 탭 ──
        lens_reqs = []
        def _lens(route, request):
            lens_reqs.append({"url": request.url, "method": request.method,
                              "len": len(request.post_data_buffer or b""),
                              "ct": request.headers.get("content-type", ""),
                              "origin": request.headers.get("origin", ""),
                              "referer": request.headers.get("referer", "")})
            route.fulfill(status=200, content_type="text/html", body="<html><body>LENS OK</body></html>")
        ctx.route("https://lens.google.com/**", _lens)
        try:
            with ctx.expect_page(timeout=6000) as pi:
                lens.click()
            pop = pi.value
            pop.wait_for_load_state("domcontentloaded")
            chk("🔍 렌즈 클릭 → 새 탭이 구글 렌즈 업로드(POST multipart · encoded_image)로 메인 사진 전송",
                lens_reqs and lens_reqs[0]["method"] == "POST" and "lens.google.com/v3/upload" in lens_reqs[0]["url"] and
                "hl=ko" in lens_reqs[0]["url"] and lens_reqs[0]["len"] > 800 and "multipart/form-data" in lens_reqs[0]["ct"], lens_reqs[:1])
            chk("🔍 렌즈 POST 헤더 Origin: null · Referer 없음 (sandbox iframe opaque origin → 구글 403 회피 · 페이지 origin=%s)" % pg.evaluate("location.origin"),
                lens_reqs and lens_reqs[0]["origin"] == "null" and not lens_reqs[0]["referer"], lens_reqs[:1])
            sbx = pg.evaluate("() => Array.from(document.querySelectorAll('iframe[sandbox]')).map(f => f.getAttribute('sandbox'))")
            chk("🔍 렌즈 업로드 iframe 은 sandbox(allow-forms allow-scripts allow-popups allow-popups-to-escape-sandbox · allow-same-origin 없음)",
                len(sbx) >= 1 and all(s == "allow-forms allow-scripts allow-popups allow-popups-to-escape-sandbox" for s in sbx), sbx)
            pop.close()
        except Exception as e:
            chk("🔍 렌즈 클릭 → 새 탭 구글 렌즈", False, str(e)[:200])

        # ── 가격 4칸 저장 (입력 → 자동 저장) ──
        pin = pg.locator('#shList .scard .v40-price input')
        pin.click(); pin.fill('23000'); pg.wait_for_timeout(1000)
        chk("가격 칸 입력 → shops/dream-karrot-only/share/sA028 price 23000 저장",
            get("shops/dream-karrot-only/share/sA028", {}).get("price") == 23000, get("shops/dream-karrot-only/share/sA028", {}).get("price"))
        chk("가격 입력 후 카드 리렌더에도 가격 값 23,000 유지", pg.input_value('#shList .scard .v40-price input') in ("23,000", "23000"))
        pg.locator('#shList .scard .v38-namebox input').fill('베베드피노 플리스 자켓 브라운 100 수정'); pg.wait_for_timeout(900)
        pg.locator('#shList .scard .v37-meas input').nth(1).fill('57'); pg.wait_for_timeout(900)
        d0 = get("shops/dream-karrot-only/share/sA028", {})
        chk("상품명·총장 칸도 그 자리에서 저장", d0.get("name", "").endswith("수정") and d0.get("len") == "57", (d0.get("name"), d0.get("len")))
        chk("저장 후 임시저장 비움", pg.evaluate("() => Object.keys(window.__dk.shareDraft()).length") == 0)

        # ── 선택 · 오늘 올린 것 모두 선택 · 필터 ──
        pg.click("#shSelAll"); pg.wait_for_timeout(400)
        chk("툴바 ☑️ 전체선택 → 선택 바 보임 · 1개 선택",
            pg.locator("#shSelBar").is_visible() and pg.locator("#shSelCnt").inner_text().strip() == "1개 선택")
        pg.click("#shSelOff"); pg.wait_for_timeout(300)
        chk("선택 취소 ✕ → 선택 바 숨김", not pg.locator("#shSelBar").is_visible())
        pg.click("#shSelToday"); pg.wait_for_timeout(600)
        chk("☑️ 오늘 올린 것 모두 선택 → 오늘 건(A028)만 선택 · 전체 필터로 전환",
            pg.locator("#shSelBar").is_visible() and pg.locator("#shSelCnt").inner_text().strip() == "1개 선택" and
            pg.locator("#shFilter button.on").get_attribute("data-sf") == "all")
        pg.click("#shSelOff"); pg.wait_for_timeout(300)
        pg.click('#shFilter [data-sf="done"]'); pg.wait_for_timeout(500)
        chk("업로드 완료 필터 → A027(완료) 1장", pg.locator("#shList .scard").count() == 1 and pg.locator("#shList .scard .sno").inner_text().strip() == "A027")
        pg.click('#shFilter [data-sf="all"]'); pg.wait_for_timeout(500)
        chk("전체 필터 → 2장", pg.locator("#shList .scard").count() == 2)
        pg.click('#shFilter [data-sf="wait"]'); pg.wait_for_timeout(500)
        pg.fill("#shQ", "베베드피노"); pg.wait_for_timeout(500)
        chk("상품명 검색 '베베드피노' → A028만", pg.locator("#shList .scard").count() == 1)
        pg.fill("#shQ", ""); pg.wait_for_timeout(500)

        # ── 드래그 순서 변경 ──
        h1 = pg.locator('#shList .scard[data-id="sA028"] .v37-grid [data-v38-sort="1"] .v38-h').first
        t2 = pg.locator('#shList .scard[data-id="sA028"] .v37-grid [data-v38-sort="2"]').first
        b1 = h1.bounding_box(); b2 = t2.bounding_box()
        pg.mouse.move(b1["x"] + b1["width"] / 2, b1["y"] + b1["height"] / 2)
        pg.mouse.down()
        for k in range(1, 13):
            pg.mouse.move(b1["x"] + (b2["x"] + b2["width"] / 2 - b1["x"]) * k / 12,
                          b1["y"] + (b2["y"] + b2["height"] / 2 - b1["y"]) * k / 12)
            pg.wait_for_timeout(20)
        pg.mouse.up(); pg.wait_for_timeout(1200)
        ii = {k.split("/")[-1]: get(k, {}).get("i") for k in STORE if k.startswith("shops/dream-karrot-only/share/sA028/photos/")}
        chk("드래그로 2번↔3번 컷 순서 변경 → 사진 문서 i 재매김 (p1→2, p2→1)", ii.get("p1") == 2 and ii.get("p2") == 1 and ii.get("p0") == 0, ii)

        # ── 눌러서 크게 보기 → 🗑️ 이 사진 삭제 ──
        pg.locator('#shList .scard[data-id="sA028"] .v37-cut').nth(1).click(); pg.wait_for_timeout(600)
        chk("컷 누르면 크게 보기 모달 (캡션 '2번 · <컷 이름>' · 삭제 버튼)",
            pg.locator("#zoomBox").evaluate("el => el.classList.contains('on')") and
            pg.locator("#zoomCapName").inner_text().strip().startswith("2번 · ") and
            pg.locator("#zoomActs .v38-zdel").count() == 1)
        pg.screenshot(path=os.path.join(OUT, "v9_02_zoom_delete_390.png"))
        pg.locator("#zoomActs .v38-zdel").click(); pg.wait_for_timeout(1000)
        left = [k for k in STORE if k.startswith("shops/dream-karrot-only/share/sA028/photos/")]
        chk("🗑️ 이 사진 삭제 → 사진 1장 빠지고 7장 · n=7", len(left) == 7 and get("shops/dream-karrot-only/share/sA028", {}).get("n") == 7,
            (len(left), get("shops/dream-karrot-only/share/sA028", {}).get("n")))
        pg.locator("#zoomActs button.x").click(); pg.wait_for_timeout(300)

        # ── 🤖 AI 재분석 ──
        pg.locator('#shList .scard[data-id="sA028"] .v37-reai').click(); pg.wait_for_timeout(2500)
        d1 = get("shops/dream-karrot-only/share/sA028", {})
        chk("🤖 AI 재분석 → 상품명·내용 다시 씀 (OpenAI 호출 1회)", len(AI_CALLS) == 1 and d1.get("name") == ANS["title"] and "따뜻한" in (d1.get("desc") or ""),
            (len(AI_CALLS), d1.get("name"), str(d1.get("desc"))[:30]))

        # ── ✨ AI 모델샷 (키즈) ──
        pg.locator('#shList .scard[data-id="sA028"] .v37-mchip[data-sex="k"]').click()
        pg.locator('#shList .scard[data-id="sA028"] .v37-madd').click(); pg.wait_for_timeout(4000)
        ai_docs = [k for k in STORE if k.startswith("shops/dream-karrot-only/share/sA028/photos/") and get(k, {}).get("kind") == "ai"]
        chk("✨ AI 모델샷 키즈 → + 메인에 추가: AI 모델 컷 저장 (i=-1 · lb 'AI 모델' · n+1)",
            len(ai_docs) == 1 and get(ai_docs[0], {}).get("i") == -1 and get(ai_docs[0], {}).get("lb") == "AI 모델" and
            get("shops/dream-karrot-only/share/sA028", {}).get("aiSex") == "k",
            (ai_docs[:1], get(ai_docs[0], {}).get("i") if ai_docs else None))
        pg.wait_for_timeout(900)
        pg.screenshot(path=os.path.join(OUT, "v9_03_after_ai_390.png"), full_page=True)
        grid_ok = pg.evaluate("""() => {
          const c = document.querySelector('#shList .scard[data-id="sA028"]');
          if (!c) return {why: 'no card', list: document.querySelector('#shList').innerText.slice(0, 120)};
          const g = c.querySelector('.v37-grid');
          if (!g) return {why: 'no grid'};
          const first = g.querySelector('[data-v38-sort="0"] img');
          const rows = window.__dk.share.rows['sA028'] || [];
          const ai = rows.filter(r => r.kind === 'ai');
          return {ok: !!first && ai.length === 1 && first.getAttribute('src') === ai[0].d, n: g.querySelectorAll('.v37-cut,.v37-bigcut').length};
        }""")
        chk("AI 모델 컷이 1·메인 자리에 표시", grid_ok.get("ok") is True, grid_ok)

        # ── ⬇️ 전체 저장 (다운로드) ──
        try:
            with pg.expect_download(timeout=5000) as dl:
                pg.locator('#shList .scard[data-id="sA028"] .v38-cardacts .save').click()
            fn = dl.value.suggested_filename
            chk("⬇️ 전체 저장 → 사진 파일 다운로드 (%s)" % fn, fn.startswith("A028") and fn.endswith(".jpg"), fn)
        except Exception as e:
            chk("⬇️ 전체 저장 → 사진 파일 다운로드", False, str(e)[:150])
        pg.wait_for_timeout(2500)

        # ── 📤 카톡 공유 (navigator.share 목) ──
        pg.locator('#shList .scard[data-id="sA028"] .v38-cardacts .share').click(); pg.wait_for_timeout(700)
        sh = pg.evaluate("() => window.__shared")
        chk("📤 카톡 공유 → 공유 창에 사진 파일 전달 (최대 10장)", sh and sh[-1]["n"] >= 2, sh)

        # ── 전체 선택 → 🗑 삭제 (툴바) ──
        pg.click("#shSelAll"); pg.wait_for_timeout(400)
        pg.click("#shBarDel"); pg.wait_for_timeout(1200)
        chk("툴바 🗑 삭제 → 선택한 상품 문서·사진 삭제", "shops/dream-karrot-only/share/sA028" not in STORE and
            not [k for k in STORE if k.startswith("shops/dream-karrot-only/share/sA028/photos/")])
        pg.click('#shFilter [data-sf="all"]'); pg.wait_for_timeout(500)
        chk("삭제 후 전체 목록에는 업로드 완료 A027만 남음",
            pg.locator("#shList .scard").count() == 1 and pg.locator("#shList .scard .sno").inner_text().strip() == "A027")

        # ── 쓰기 경로 검사: shops/dream-karrot-only/** 만 ──
        writes = sorted(set(k for rw, k in REQS if rw == "write"))
        bad = [k for k in writes if not k.startswith("shops/dream-karrot-only/")]
        chk("Firestore 쓰기 경로는 shops/dream-karrot-only/** 뿐 (매장 shops/dream 안 섞임)", writes and not bad, bad[:5] or writes[:6])
        chk("모든 읽기도 shops/dream-karrot-only/** 또는 shops/common/** 만",
            all(("shops/dream-karrot-only/" in k or "shops/common/" in k) for rw, k in REQS if rw == "read"),
            sorted(set(k for rw, k in REQS if rw == "read" and "shops/dream-karrot-only/" not in k and "shops/common/" not in k))[:5])

        chk("콘솔·페이지 에러 0 (390 ko)", not ERRS, ERRS[:5])
        ctx.close()

        # ── 2. 태국어 · 영어 (390) ───────────────────────────────────────
        for lang, w in (("th", 390), ("en", 390), ("th", 320), ("ko", 320)):
            seed(); ERRS.clear()
            ctx = make_ctx(b, w, lang)
            pg = open_page(ctx, "share", lang)
            pg.wait_for_selector("#shList .scard"); pg.wait_for_timeout(1200)
            measure(pg, lang, w)
            ov = pg.evaluate(OVERLAP)
            chk("카드 겹침 0 (%s · %dpx)" % (lang, w), not ov, ov[:3])
            chk("금지 문구 0 (%s · %dpx)" % (lang, w), not BAN.search(pg.locator("body").inner_text()))
            chk("가격 칸·렌즈 버튼 있음 (%s · %dpx)" % (lang, w),
                pg.locator("#shList .scard .v40-price input").count() == 1 and pg.locator("#shList .scard .lens-btn").count() == 1)
            if lang == "th":
                lens_ok = ("เลนส์" in pg.locator("#shList .scard .lens-btn").inner_text()) if w >= 390 else \
                    (pg.locator("#shList .scard .lens-btn").get_attribute("aria-label") == "ค้นหาด้วย Google Lens จากรูปหลัก")
                chk("태국어 전환 — 2번 탭 제목 'อัปโหลด แชร์' · 렌즈 · 가격 'ราคา' · 전체 저장 'เซฟทั้งหมด' (%dpx)" % w,
                    "อัปโหลด" in pg.locator("#brandTitle").inner_text() and lens_ok and
                    "ราคา" in pg.locator("#shList .scard .v40-price").inner_text() and
                    "เซฟทั้งหมด" in pg.locator("#shList .scard .v38-cardacts .save").inner_text(),
                    (pg.locator("#brandTitle").inner_text(), pg.locator("#shList .scard .lens-btn").inner_text(), pg.locator("#shList .scard .lens-btn").get_attribute("aria-label")))
                chk("태국어 화면 툴바 'เลือกทั้งหมด' · 'ค้นหาชื่อสินค้า' · 'ลบ'",
                    "เลือกทั้งหมด" in pg.locator("#shSelAll").inner_text() and pg.locator("#shQ").get_attribute("placeholder") == "ค้นหาชื่อสินค้า" and
                    "ลบ" in pg.locator("#shBarDel").inner_text())
                # 렌즈 lang=th → hl=th
                lr = []
                def _lr(route, request, lr=lr):
                    lr.append(request.url)
                    route.fulfill(status=200, content_type="text/html", body="ok")
                ctx.route("https://lens.google.com/**", _lr)
                try:
                    with ctx.expect_page(timeout=5000) as pi:
                        pg.locator("#shList .scard .lens-btn").click()
                    pop = pi.value; pop.wait_for_load_state("domcontentloaded")
                    chk("태국어 화면 렌즈 → 구글 렌즈 hl=th", any("hl=th" in u for u in lr), lr[:1])
                    pop.close()
                except Exception as e:
                    chk("태국어 화면 렌즈 → hl=th", False, str(e)[:120])
            pg.screenshot(path=os.path.join(OUT, "v9_04_tab2_%s_%d.png" % (lang, w)), full_page=True)
            chk("콘솔·페이지 에러 0 (%s · %dpx)" % (lang, w), not ERRS, ERRS[:4])
            ctx.close()

        # ── 3. 1번 탭 저장 → meta.nextNo B 체계 · 새 카드 / 3번 탭 렌더 ──
        seed(); ERRS.clear()
        ctx = make_ctx(b, 390, "ko")
        pg = open_page(ctx, "capture", "ko", "try{localStorage.setItem('dkonly_meta_v1', JSON.stringify({nextNo:'B100'}));}catch(e){}")
        chk("1번 탭 품번 기본값 = meta.nextNo B100", pg.input_value("#stNoInput") == "B100", pg.input_value("#stNoInput"))
        pg.fill("#stChest", "52"); pg.fill("#stLen", "64"); pg.fill("#stSize", "L")
        pg.set_input_files("#stAlbum", [os.path.join(FILES, "g1.jpg"), os.path.join(FILES, "g2.jpg")])
        pg.wait_for_function("() => window.__dk.cuts().length > 0", timeout=25000)
        pg.wait_for_timeout(600)
        pg.click("#stSave"); pg.wait_for_timeout(5000)
        new = [k for k in STORE if k.startswith("shops/dream-karrot-only/share/") and k.count("/") == 3 and k not in
               ("shops/dream-karrot-only/share/sA028", "shops/dream-karrot-only/share/sA027")]
        nd = get(new[0], {}) if new else {}
        chk("1번 탭 저장 → 새 상품이 2번 탭(업로드·공유)에 올라옴 (품번 B100 · 7컷 · 사진 7장)",
            len(new) == 1 and nd.get("no") == "B100" and nd.get("n") == 7 and
            len([k for k in STORE if k.startswith(new[0] + "/photos/")]) == 7, (new[:1], nd.get("no"), nd.get("n")))
        chk("meta.nextNo B100 → B101", get("shops/dream-karrot-only/meta/main", {}).get("nextNo") == "101" or
            str(get("shops/dream-karrot-only/meta/main", {}).get("nextNo")).endswith("B101"),
            get("shops/dream-karrot-only/meta/main", {}).get("nextNo"))
        pg.wait_for_timeout(700)
        chk("저장 후 2번 탭으로 이동 · 새 카드 7컷 라벨 자동(메인·마지막 컷)",
            pg.evaluate("() => window.__dk.state.tab") == "share" and
            pg.locator('#shList .scard[data-id="%s"] .v37-bigcut' % new[0].split("/")[-1]).count() == 1 and
            "마지막 컷" in pg.locator('#shList .scard[data-id="%s"] .v37-bnum' % new[0].split("/")[-1]).inner_text())
        pg.click(".tabs button[data-tab=kship]"); pg.wait_for_timeout(1200)
        chk("3번 탭(당근 출고) 정상 렌더 (기존 기능 유지)", pg.locator("#viewKship").is_visible() and "출고지시서" in pg.locator("#viewKship").inner_text())
        chk("콘솔·페이지 에러 0 (1·3번 탭)", not ERRS, ERRS[:4])
        ctx.close()
        b.close()

    out = {"pass": len(PASS), "fail": len(FAIL), "failed": FAIL, "t": round(time.time() - T0, 1)}
    json.dump(out, open(RESULT, "w"), ensure_ascii=False, indent=1)
    print("\n=== v10 RESULT === PASS %d FAIL %d (%.1fs)" % (len(PASS), len(FAIL), time.time() - T0))
    if FAIL:
        print("FAILED:", FAIL)


if __name__ == "__main__":
    main()
