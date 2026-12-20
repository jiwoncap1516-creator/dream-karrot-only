#!/usr/bin/env python3
"""dream-karrot-only v14 — 다중 셀러(개인별 ID + 4~8자리 전용 비번 · 셀러별 데이터 완전 분리 · 사장님 셀러 관리) 전수 테스트.

운영 Firestore·OpenAI에는 아무 요청도 나가지 않는다(모든 외부 요청 차단 + 로컬 모사 Firestore).
디스크의 원본 index.html 은 바꾸지 않는다(실제 서빙 파일을 그대로 불러온다).

확인:
  A. 셀러 로그인 화면 — 시안 문구 · 4~8자리 제한(maxlength=8·숫자만) · 금지 문구(3535/4545/김민태) 0 · 눈 아이콘 ·
     잘못된 비번/없는 이름 오류 · 이름 없이 4545 → 김민태 로그인(기존 shops/dream-karrot-only 데이터 2건·B008 유지) ·
     세션 유지(새로고침) · 로그아웃
  B. 사장님(3535 → 👑 셀러 관리) — 김민태 카드(품번 B·비번 4545·상품 2건) · 허중무/7788/C 추가 → 레지스트리 저장 ·
     중복 이름/접두사/사장님 PIN 거부 · 이 셀러 화면 보기(허중무 0건 격리 · 김민태 2건) · 비번 수정(7788→12345678)
  C. 허중무 로그인 — 옛 비번 거부 · 8자리 새 비번 성공 · 김민태 데이터 0건(로컬·Firestore read 모두) ·
     허중무 상품 등록 시 C001→C002 전진(실제 저장 흐름) · 저장소 shops/seller_c_* 만 쓰기 · 새로고침 유지
  D. v13 회귀 — 새 폰(빈 localStorage)이 원격 meta.nextNo(C005/B008)를 덮어쓰지 않음(허중무·김민태) · 스냅샷 지연 중
     더 큰 번호 저장(C009)은 살리고 더 작은 번호는 차단 · 다른 폰의 번호 변경을 따라옴
  E. 사장님 화면 상품 건수(김민태 2·허중무 1) · 두 번째 새 셀러(테스트/11223344/D) → 허중무와 완전 분리(D001)
  레이아웃 390px/320px 넘침 0 · 콘솔·페이지 오류 0

실행: LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu python3 work/dream-karrot-only-pwa/_test/test_v14_multi_seller.py
"""
import json
import pathlib
import threading
import time
import urllib.parse
import http.server

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = pathlib.Path(__file__).resolve().parent / "v14_multi_seller_results.json"
SHOTS = pathlib.Path(__file__).resolve().parent / "shots"
SHOTS.mkdir(exist_ok=True)
FIX = pathlib.Path(__file__).resolve().parent / "fixtures"
LOCK = threading.Lock()
STORE = {}
REQS = []
ERRS = []

SHOP = "dream-karrot-only"
REG_PATH = "shops/dream-karrot-only/config/sellers"
META_PATH = "shops/dream-karrot-only/meta/main"
SRC = (ROOT / "index.html").read_text(encoding="utf-8")
assert "bootV14();" in SRC and "initLoginScreen" in SRC and "DICT_V14" in SRC
HTML = SRC.encode("utf-8")


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(ROOT), **kw)

    def log_message(self, *a):
        pass

    def _json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store, max-age=0")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except BrokenPipeError:
            pass

    def do_GET(self):
        up = urllib.parse.urlparse(self.path).path
        if up in ("/", "/index.html"):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store, max-age=0")
            self.send_header("Content-Length", str(len(HTML)))
            self.end_headers()
            self.wfile.write(HTML)
            return
        if self.path.startswith("/__fs/"):
            u = urllib.parse.urlparse(self.path)
            q = urllib.parse.parse_qs(u.query)
            path = [p for p in urllib.parse.unquote(q.get("path", [""])[0]).split("/") if p]
            key = "/".join(path)
            if u.path == "/__fs/get":
                with LOCK:
                    d = STORE.get(key)
                REQS.append(("read", key, None))
                return self._json({"exists": d is not None, "data": d or {}})
            if u.path == "/__fs/list":
                n = len(path)
                out = []
                with LOCK:
                    for k, v in STORE.items():
                        segs = k.split("/")
                        if len(segs) == n + 1 and segs[:n] == path and isinstance(v, dict):
                            out.append({"id": segs[-1], "data": v})
                REQS.append(("read", key, None))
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
                REQS.append(("write", key, data))
                return self._json({"ok": True})
            if self.path == "/__fs/delete":
                with LOCK:
                    STORE.pop(key, None)
                REQS.append(("write", key, {"__delete": True}))
                return self._json({"ok": True})
        return self._json({"error": "nope"}, 404)


class Srv(http.server.HTTPServer):
    allow_reuse_address = True
    request_queue_size = 128


srv = Srv(("127.0.0.1", 0), Handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()
time.sleep(0.2)
BASE = "http://127.0.0.1:%d" % srv.server_address[1]

MOCK_APP = ("let apps=[];export function initializeApp(conf){const a={conf};apps.push(a);return a;}"
            "export function getApps(){return apps;}export function getApp(){return apps[0];}")
MOCK_AUTH = ("export function getAuth(app){return {currentUser:null};}"
             "export function signInAnonymously(auth){if(!auth.currentUser)auth.currentUser={uid:'u'+Math.random().toString(36).slice(2,8)};"
             "return Promise.resolve({user:auth.currentUser});}")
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
export function onSnapshot(ref,cb,errCb){
  let last=null,stopped=false;
  const isMeta = ref.type==='doc' && ref.path[ref.path.length-1]==='main' && ref.path[ref.path.length-2]==='meta';
  const delay0 = (window.__fsDelayMeta>0 && isMeta) ? window.__fsDelayMeta : 0;
  async function tick(){
    if(stopped)return;
    try{
      const url=BASE+(ref.type==='doc'?'/get?path=':'/list?path=')+encodeURIComponent(ref.path.join('/'));
      const r=await fetch(url,{cache:'no-store'});
      const j=await r.json();
      const s=JSON.stringify(j);
      if(s!==last){last=s;try{if(ref.type==='doc')cb(snapDoc(ref,j));else cb(snapCol(ref,j));}catch(e){if(errCb)errCb(e);}}
    }catch(e){if(errCb)errCb(e);}
    if(!stopped)setTimeout(tick,80);
  }
  if(delay0)setTimeout(tick,delay0);else tick();
  return()=>{stopped=true;};
}
export function writeBatch(){const jobs=[];return{set:(ref,data,opt)=>jobs.push({kind:'set',ref,data,merge:!!(opt&&opt.merge)}),delete:(ref)=>jobs.push({kind:'delete',ref}),commit:async()=>{for(const j of jobs){if(j.kind==='delete')await deleteDoc(j.ref);else await setDoc(j.ref,j.data,{merge:j.merge});}return true;}};}
export const serverTimestamp=()=>Date.now();
export function query(ref){return ref;} export function where(){return{};} export function orderBy(){return{};} export function limit(){return{};}
"""
MODS = {"firebase-app.js": MOCK_APP, "firebase-auth.js": MOCK_AUTH, "firebase-firestore.js": MOCK_FS}

PASS, FAIL = [], []


def chk(name, ok, extra=""):
    (PASS if ok else FAIL).append(name)
    print(("OK   " if ok else "FAIL ") + name + ((" :: " + str(extra)[:400]) if (extra and not ok) else ""), flush=True)


def put(k, v):
    with LOCK:
        STORE[k] = v


def get(path):
    with LOCK:
        v = STORE.get(path)
        return dict(v) if isinstance(v, dict) else None


def reset_store():
    with LOCK:
        STORE.clear()
    REQS.clear()


def writes(since=0, path=None, prefix=None):
    with LOCK:
        out = [r for r in REQS[since:] if r[0] == "write"]
    if path:
        out = [r for r in out if r[1] == path]
    if prefix:
        out = [r for r in out if r[1].startswith(prefix)]
    return out


def reads(since=0, prefix=None):
    with LOCK:
        out = [r for r in REQS[since:] if r[0] == "read"]
    if prefix:
        out = [r for r in out if r[1].startswith(prefix)]
    return out


def seed(meta="B008"):
    now = int(time.time() * 1000)
    put("shops/dream-karrot-only/config/main", {"label": "dream-karrot-only"})
    put(META_PATH, {"nextNo": meta, "note": "빈티지 특성상 미세 사용감 있을 수 있습니다", "updatedAt": now - 50000, "uid": "seed"})
    put("shops/dream-karrot-only/items/iB006", {"no": "B006", "name": "블랙야크 키즈 다운 120", "price": 18000, "chest": "40", "len": "55", "size": "120",
                                                "note": "", "desc": "", "cuts": 7, "createdAt": now - 900000, "updatedAt": now - 800000, "thumb": "", "uid": "seed"})
    put("shops/dream-karrot-only/items/iB007", {"no": "B007", "name": "노스페이스 키즈 플리스 110", "price": 22000, "chest": "42", "len": "56", "size": "110",
                                                "note": "", "desc": "", "cuts": 7, "createdAt": now - 800000, "updatedAt": now - 700000, "thumb": "", "uid": "seed"})


def new_ctx(b, w=390, h=844, extra_init=""):
    ctx = b.new_context(viewport={"width": w, "height": h}, locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
    pg = ctx.new_page()
    pg.on("console", lambda m: ERRS.append("console:" + m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: ERRS.append("pageerror:" + str(e)))
    pg.on("dialog", lambda d: d.accept())

    def block(route):
        u = route.request.url
        if u.startswith(BASE):
            route.continue_()
        else:
            route.abort()

    ctx.route("**/*", block)
    for name, body in MODS.items():
        ctx.route("**/firebasejs/**/" + name, lambda route, request, body=body: route.fulfill(
            status=200, content_type="application/javascript", headers={"access-control-allow-origin": "*"}, body=body))
    init = "try{localStorage.setItem('dkonly_lang','ko');}catch(e){}" + extra_init
    pg.add_init_script(init)
    return ctx, pg


def wait_js(pg, expr, timeout=8000):
    try:
        pg.wait_for_function(expr, timeout=timeout)
        return True
    except Exception:
        return False


def wait_until(pg, fn, timeout=8.0, step=0.1):
    """Playwright 라우트 가로채기는 pg 호출로 이벤트 루프를 돌려야 진행되므로 time.sleep 대신 pg.wait_for_timeout 를 쓴다."""
    end = time.time() + timeout
    last = None
    while time.time() < end:
        try:
            last = fn()
            if last:
                return True
        except Exception as e:
            last = e
        pg.wait_for_timeout(int(step * 1000))
    print("   (wait_until timeout: last=%r)" % (last,), flush=True)
    return False


def local_json(pg, key):
    try:
        raw = pg.evaluate("k => localStorage.getItem(k)", key)
        return json.loads(raw) if raw else None
    except Exception:
        return None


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


def check_overflow(pg, label, w=390):
    r = overflow(pg)
    chk("가로 넘침 0 (%s · %dpx)" % (label, w), r["scrollW"] <= w and r["bodyW"] <= w and not r["off"], r)
    chk("글자 잘림 0 (%s · %dpx)" % (label, w), not r["tight"], r["tight"])


def body_text(pg):
    return pg.evaluate("() => document.body.innerText || ''")


def login(pg, name, pw):
    pg.fill("#lgName", name)
    pg.fill("#lgPw", pw)
    pg.click("#lgOpen")


def wait_login(pg, timeout=8000):
    return wait_js(pg, "() => { const el = document.getElementById('loginScreen'); return !!el && !el.hidden && document.body.classList.contains('auth-lock'); }", timeout)


def wait_app_live(pg, timeout=12000):
    return wait_js(pg, "() => !!(window.__dk && window.__dk.sync && window.__dk.sync.mode === 'live')", timeout)


def wait_mgr(pg, timeout=10000):
    return wait_js(pg, "() => { const el = document.getElementById('sellerMgr'); return !!el && !el.hidden && document.body.classList.contains('mgr-lock'); }", timeout)


def item_keys(shop):
    with LOCK:
        return [k for k in STORE.keys() if k.startswith("shops/%s/items/" % shop)]


def run():
    results = []

    def record(name, ok, extra=""):
        results.append({"name": name, "passed": bool(ok), "extra": str(extra)[:300]})
        chk(name, ok, extra)

    with sync_playwright() as pw:
        b = pw.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage", "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"])

        # ═══════════════════════ A. 로그인 화면 ═══════════════════════
        reset_store()
        seed()
        since_a = len(REQS)
        err_a0 = len(ERRS)
        ctx, pg = new_ctx(b)
        pg.goto(BASE + "/index.html?v=14", wait_until="load")
        record("A1 로그인 화면 표시(body.auth-lock)", wait_login(pg), pg.evaluate("() => document.body.className"))
        pg.wait_for_timeout(400)
        hdr_disp = pg.evaluate("() => getComputedStyle(document.querySelector('header.top')).display")
        tabs_disp = pg.evaluate("() => getComputedStyle(document.querySelector('nav.tabs')).display")
        record("A1 앱 헤더·하단탭 숨김(로그인 화면)", hdr_disp == "none" and tabs_disp == "none", (hdr_disp, tabs_disp))
        txt = pg.locator("#loginScreen").inner_text()
        record("A2 시안 문구 — 드림 당근셀러 · 위탁 판매자 전용 · 🔒 셀러 전용 · 내 장부 열기",
               "드림 당근셀러" in txt and "위탁 판매자 전용" in txt and "🔒 셀러 전용" in txt and "내 장부 열기" in txt)
        record("A2 안내 — 사장님이 알려준 이름과 비밀번호 · ① 셀러 이름 또는 ID · ② 전용 비밀번호 4~8자리 · 열기",
               "사장님이 알려준 이름과 비밀번호를 넣어 주세요" in txt and "셀러 이름 또는 ID" in txt and "전용 비밀번호" in txt and "4~8자리" in txt and "열기" in txt)
        record("A2 보안 안내 — 부여받은 본인 비밀번호로 내 장부만 · 다른 셀러의 장부는 보이지 않아요",
               "부여받은 본인 비밀번호로 내 장부만 열려요" in txt and "다른 셀러의 장부는 보이지 않아요" in txt)
        pwt = pg.evaluate("""() => { const i = document.getElementById('lgPw'); return {type:i.type, max:i.getAttribute('maxlength'), im:i.getAttribute('inputmode'), ph:i.placeholder}; }""")
        record("A3 비번 칸 — type=password · maxlength=8 · inputmode=numeric · placeholder 비밀번호 4~8자리",
               pwt["type"] == "password" and pwt["max"] == "8" and pwt["im"] == "numeric" and pwt["ph"] == "비밀번호 4~8자리", pwt)
        bt = body_text(pg)
        bad = [w for w in ("3535", "4545", "김민태", "7788", "전환") if w in bt]
        record("A4 로그인 화면에 사장님 PIN·타 셀러·기본 비번 미노출(3535/4545/김민태/7788/전환)", not bad, bad)
        record("A5 입장 전 Firestore 쓰기 0 · 요청 0(로그인 전에는 연결 안 함)", len(writes(since_a)) == 0 and len(REQS[since_a:]) == 0, (len(writes(since_a)), len(REQS[since_a:])))
        check_overflow(pg, "로그인 화면", 390)
        record("A5 로그인 화면 높이 844에 정확히 맞음", pg.evaluate("() => document.documentElement.scrollHeight") == 844, pg.evaluate("() => document.documentElement.scrollHeight"))
        pg.screenshot(path=str(SHOTS / "v14_login_390.png"), full_page=True)
        pg.set_viewport_size({"width": 320, "height": 700})
        pg.wait_for_timeout(300)
        check_overflow(pg, "로그인 화면", 320)
        pg.screenshot(path=str(SHOTS / "v14_login_320.png"), full_page=True)
        pg.set_viewport_size({"width": 390, "height": 844})
        pg.wait_for_timeout(200)
        # 눈 아이콘
        pg.click("#lgEye")
        t1 = pg.evaluate("() => document.getElementById('lgPw').type")
        pg.click("#lgEye")
        t2 = pg.evaluate("() => document.getElementById('lgPw').type")
        record("A8 눈 아이콘 — 비밀번호 보기/숨기기 토글", t1 == "text" and t2 == "password", (t1, t2))
        # 잘못된 비번 형식
        pg.fill("#lgName", "허중무")
        pg.fill("#lgPw", "123")
        pg.click("#lgOpen")
        pg.wait_for_timeout(250)
        e1 = pg.locator("#lgErr").inner_text() if pg.locator("#lgErr").is_visible() else ""
        record("A9 3자리 비번 거부 — 숫자 4~8자리 안내 · 요청 0", "4~8자리" in e1 and len(REQS[since_a:]) == 0, e1)
        # 없는 이름 + 4545
        pg.fill("#lgName", "없는사람")
        pg.fill("#lgPw", "4545")
        pg.click("#lgOpen")
        ok_err = wait_js(pg, "() => { const e=document.getElementById('lgErr'); return e && !e.hidden && e.textContent.indexOf('맞지 않아요') >= 0; }", 6000)
        bt2 = body_text(pg)
        record("A10 없는 이름 + 4545 거부 — 일반 오류만 · 김민태/DOC 노출 0",
               ok_err and "김민태" not in bt2 and "4545" not in bt2.replace(pg.input_value("#lgPw"), ""), (ok_err, bt2[:120]))
        # 이름 없이 4545 → 김민태
        since_a11 = len(REQS)
        pg.fill("#lgName", "")
        pg.fill("#lgPw", "4545")
        pg.click("#lgOpen")
        live = wait_app_live(pg, 12000)
        pg.wait_for_timeout(700)
        sess = pg.evaluate("() => window.__dk ? window.__dk.session() : null")
        record("A11 이름 없이 4545 → 김민태 로그인 (세션 seller · dream-karrot-only)",
               live and sess and sess.get("role") == "seller" and sess.get("name") == "김민태" and sess.get("shopId") == "dream-karrot-only", sess)
        record("A11 세션에 비밀번호 없음", bool(sess) and "pin" not in sess and "4545" not in json.dumps(sess, ensure_ascii=False), sess)
        pg.wait_for_timeout(600)
        items_n = pg.evaluate("() => window.__dk.items().length")
        inp_v = pg.input_value("#stNoInput")
        record("A11 기존 shops/dream-karrot-only 데이터 유지 — 상품 2건 로드", items_n == 2, items_n)
        wait_js(pg, "() => document.getElementById('stNoInput').value === 'B008'", 6000)
        inp_v = pg.input_value("#stNoInput")
        record("A11 기존 품번 B008 유지 · 김민태 품번 B 표시", inp_v == "B008" and "김민태" in pg.evaluate("() => document.getElementById('brandSub').textContent"), inp_v)
        record("A11 로그인 화면 사라지고 앱 헤더 표시", pg.evaluate("() => getComputedStyle(document.querySelector('header.top')).display") != "none" and pg.locator("#loginScreen").is_hidden())
        bt3 = body_text(pg)
        record("A11 셀러 화면에 사장님 PIN(3535) · 타 셀러 비번 미노출", "3535" not in bt3 and "7788" not in bt3)
        record("A11 김민태 로그인만으로 레지스트리 문서를 만들지 않음(쓰기 0)", get(REG_PATH) is None and len(writes(since_a11, prefix="shops/dream-karrot-only/config")) == 0, get(REG_PATH))
        record("A11 운영 저장소 밖(shops/dream 등) 요청 0", not any(r[1].startswith("shops/dream/") or r[1] == "shops/dream" for r in REQS[since_a:]))
        # 새로고침 → 세션 유지
        pg.reload(wait_until="load")
        live2 = wait_app_live(pg, 12000)
        record("A11 새로고침해도 마지막 로그인(김민태) 유지", live2 and pg.evaluate("() => __dk.session().name") == "김민태" and pg.locator("#loginScreen").is_hidden())
        # 로그아웃
        pg.click("#btnMore")
        pg.wait_for_timeout(400)
        ltxt = pg.locator("#btnLogout").inner_text()
        record("A12 더보기 메뉴에 나가기 버튼(다른 셀러 로그인)", "나가기" in ltxt and "다른 셀러 로그인" in ltxt, ltxt)
        pg.click("#btnLogout")
        ok_lo = wait_login(pg, 8000)
        sess_gone = pg.evaluate("() => localStorage.getItem('dkonly_session_v1')")
        record("A12 로그아웃 → 로그인 화면 · 세션 삭제", ok_lo and not sess_gone, sess_gone)
        record("A 콘솔·페이지 오류 0", len(ERRS) == err_a0, ERRS[err_a0:err_a0 + 3])
        ctx.close()

        # ═══════════════════════ B. 사장님 3535 · 셀러 관리 ═══════════════════════
        ctx, pg = new_ctx(b)
        pg.goto(BASE + "/index.html?v=14", wait_until="load")
        wait_login(pg)
        login(pg, "", "3535")
        record("B1 3535 → 사장님 셀러 관리 화면", wait_mgr(pg, 12000), pg.evaluate("() => document.body.className"))
        wait_js(pg, "() => document.querySelectorAll('#mgList .mg-card').length === 1", 6000)
        mgr_txt = pg.locator("#sellerMgr").inner_text()
        record("B1 헤더 — 셀러 관리 · 드림 당근셀러 · 사장님 · 👑 사장님", "셀러 관리" in mgr_txt and "드림 당근셀러 · 사장님" in mgr_txt and "👑 사장님" in mgr_txt, mgr_txt[:80])
        record("B1 새 셀러 추가 폼 — 셀러 이름 · 전용 비번 4~8자리 · 품번 접두사 · ✅ 셀러 추가하기",
               "새 셀러 추가" in mgr_txt and "품번 접두사" in mgr_txt and "✅ 셀러 추가하기" in mgr_txt and "4~8자리" in mgr_txt)
        record("B1 사장님 화면에 사장님 PIN(3535) 미노출", "3535" not in mgr_txt)
        wait_js(pg, "() => { const el=document.querySelector('#mgList .mg-card .mg-prods'); return el && el.textContent.indexOf('2') >= 0; }", 6000)
        card1 = pg.locator("#mgList .mg-card").first.inner_text()
        record("B1 김민태 카드 — 품번 B · 비번 4545 · 상품 2건 · 이 셀러 화면 보기 · 비번 수정",
               "김민태" in card1 and "B" in card1 and "4545" in card1 and "2" in card1 and "이 셀러 화면 보기" in card1 and "비번 수정" in card1, card1)
        record("B1 등록된 셀러 수 1명", pg.locator("#mgCnt").inner_text() == "1명", pg.locator("#mgCnt").inner_text())
        check_overflow(pg, "사장님 셀러 관리", 390)
        pg.screenshot(path=str(SHOTS / "v14_owner_mgr_390.png"), full_page=True)
        pg.set_viewport_size({"width": 320, "height": 700})
        pg.wait_for_timeout(300)
        check_overflow(pg, "사장님 셀러 관리", 320)
        pg.screenshot(path=str(SHOTS / "v14_owner_mgr_320.png"), full_page=True)
        pg.set_viewport_size({"width": 390, "height": 844})
        pg.wait_for_timeout(200)

        # 허중무 추가 — 잘못된 입력 먼저
        pg.fill("#mgAddName", "허중무")
        pg.fill("#mgAddPw", "123")
        pg.fill("#mgAddPfx", "C")
        pg.click("#mgAddBtn")
        pg.wait_for_timeout(250)
        toast1 = pg.locator("#toast").inner_text()
        record("B4 3자리 비번 추가 거부 — 안내 · 레지스트리 미생성", "4~8자리" in toast1 and get(REG_PATH) is None, toast1)
        pg.fill("#mgAddPw", "3535")
        pg.click("#mgAddBtn")
        pg.wait_for_timeout(250)
        toast2 = pg.locator("#toast").inner_text()
        record("B4 사장님 PIN(3535)을 셀러 비번으로 거부", "PIN" in toast2 and get(REG_PATH) is None, toast2)
        # 정상 추가
        since_b = len(REQS)
        pg.fill("#mgAddName", "허중무")
        pg.fill("#mgAddPw", "7788")
        pg.fill("#mgAddPfx", "c")
        record("B4 품번 접두사 자동 대문자(C)", pg.input_value("#mgAddPfx") == "C", pg.input_value("#mgAddPfx"))
        pg.click("#mgAddBtn")
        ok_reg = wait_until(pg, lambda: (get(REG_PATH) or {}).get("sellers") and len(get(REG_PATH)["sellers"]) == 2, 8.0)
        reg = get(REG_PATH) or {}
        sellers = reg.get("sellers") or []
        heo = sellers[1] if len(sellers) > 1 else {}
        record("B4 허중무 추가 → config/sellers 저장(2명)", ok_reg and sellers[0].get("name") == "김민태" and heo.get("name") == "허중무", sellers)
        record("B4 허중무 레코드 — pin 7788 · pinHash v14_ · prefix C · shopId seller_c_* · active",
               heo.get("pin") == "7788" and str(heo.get("pinHash", "")).startswith("v14_") and heo.get("prefix") == "C"
               and str(heo.get("shopId", "")).startswith("seller_c_") and heo.get("active") is True, heo)
        record("B4 김민태 레코드 유지 — shopId dream-karrot-only · prefix B · pin 4545",
               sellers and sellers[0].get("shopId") == "dream-karrot-only" and sellers[0].get("prefix") == "B" and sellers[0].get("pin") == "4545", sellers[0] if sellers else None)
        wait_js(pg, "() => document.querySelectorAll('#mgList .mg-card').length === 2", 6000)
        wait_js(pg, "() => { const cs=[...document.querySelectorAll('#mgList .mg-card')]; return cs[1] && /0/.test(cs[1].querySelector('.mg-prods').textContent); }", 6000)
        card2 = pg.locator("#mgList .mg-card").nth(1).inner_text()
        record("B4 허중무 카드 등장 — 품번 C · 비번 7788 · 상품 0건 · 등록 2명",
               "허중무" in card2 and "C" in card2 and "7788" in card2 and "0" in card2 and pg.locator("#mgCnt").inner_text() == "2명", card2)
        record("B4 추가 후 입력칸 비움", pg.input_value("#mgAddName") == "" and pg.input_value("#mgAddPw") == "" and pg.input_value("#mgAddPfx") == "")
        # 중복 이름 / 접두사
        pg.fill("#mgAddName", "허중무")
        pg.fill("#mgAddPw", "9999")
        pg.fill("#mgAddPfx", "D")
        pg.click("#mgAddBtn")
        pg.wait_for_timeout(400)
        toast3 = pg.locator("#toast").inner_text()
        record("B5 중복 셀러 이름 거부", "이미 있는 셀러 이름" in toast3 and len((get(REG_PATH) or {}).get("sellers") or []) == 2, toast3)
        pg.fill("#mgAddName", "테스트")
        pg.fill("#mgAddPw", "1122")
        pg.fill("#mgAddPfx", "C")
        pg.click("#mgAddBtn")
        pg.wait_for_timeout(400)
        toast4 = pg.locator("#toast").inner_text()
        record("B6 중복 품번 접두사 거부", "이미 쓰는 품번 접두사" in toast4 and len((get(REG_PATH) or {}).get("sellers") or []) == 2, toast4)

        # 이 셀러 화면 보기 — 허중무
        since_b8 = len(REQS)
        pg.locator("#mgList .mg-card").nth(1).locator(".mg-view").click()
        live_v = wait_app_live(pg, 12000)
        pg.wait_for_timeout(900)
        vs = pg.evaluate("() => window.__dk ? {s: __dk.session(), shop: __dk.shopId(), items: __dk.items().length, def: __dk.defaultNo()} : null")
        record("B8 허중무 '이 셀러 화면 보기' — shopId seller_c_* 전환 · 사장님 미리보기",
               live_v and vs and vs["s"].get("role") == "owner" and vs["s"].get("view") == "seller" and vs["shop"] == heo.get("shopId"), vs)
        record("B8 허중무 장부 0건(김민태 2건과 격리) · 첫 품번 C001",
               vs and vs["items"] == 0 and pg.input_value("#stNoInput") == "C001", vs)
        bar_vis = pg.evaluate("() => { const el=document.getElementById('viewSellerBar'); return !!el && !el.hidden; }")
        record("B8 상단 복귀 바 표시 — 허중무 미리보기 · ← 셀러 관리",
               bar_vis and "허중무" in pg.locator("#vsWho").inner_text() and "셀러 관리" in pg.locator("#vsBack").inner_text(), pg.locator("#vsWho").inner_text())
        bt_v = body_text(pg)
        record("B8 미리보기 화면에도 다른 셀러(김민태·4545) 미노출", "김민태" not in bt_v and "4545" not in bt_v)
        ns_id = heo.get("id")
        heo_ls = local_json(pg, "dkonly_items_v1__" + str(ns_id)) or []
        legacy_ls = local_json(pg, "dkonly_items_v1") or []
        record("B8 로컬 저장 키 분리 — 허중무 전용 키 사용(0건) · 기존 dkonly_items_v1 은 건드리지 않음(빈 폰 0건)",
               len(heo_ls) == 0 and len(legacy_ls) == 0, (len(heo_ls), len(legacy_ls)))
        reqs_v = REQS[since_b8:]
        record("B8 미리보기에서 shops/dream-karrot-only 장부 요청 0 (읽기·쓰기 모두)",
               not any(r[1].startswith("shops/dream-karrot-only/") for r in reqs_v), [r[1] for r in reqs_v if r[1].startswith("shops/dream-karrot-only/")][:4])
        check_overflow(pg, "허중무 미리보기", 390)
        pg.screenshot(path=str(SHOTS / "v14_owner_view_heo_390.png"), full_page=True)
        pg.set_viewport_size({"width": 320, "height": 844})
        pg.wait_for_timeout(300)
        check_overflow(pg, "허중무 미리보기", 320)
        pg.set_viewport_size({"width": 390, "height": 844})
        pg.wait_for_timeout(200)
        # 복귀
        pg.click("#vsBack")
        record("B8 ← 셀러 관리 → 사장님 셀러 관리 화면 복귀", wait_mgr(pg, 12000) and pg.evaluate("() => typeof window.__dk === 'undefined'"))
        wait_js(pg, "() => document.querySelectorAll('#mgList .mg-card').length === 2", 8000)

        # 김민태 미리보기
        pg.locator("#mgList .mg-card").first.locator(".mg-view").click()
        live_k = wait_app_live(pg, 12000)
        wait_js(pg, "() => document.getElementById('stNoInput').value === 'B008'", 8000)
        pg.wait_for_timeout(300)
        vk = pg.evaluate("() => ({shop: __dk.shopId(), items: __dk.items().length, inp: document.getElementById('stNoInput').value, who: document.getElementById('vsWho').textContent})")
        record("B9 김민태 '이 셀러 화면 보기' — dream-karrot-only · 상품 2건 · B008",
               live_k and vk["shop"] == "dream-karrot-only" and vk["items"] == 2 and vk["inp"] == "B008" and "김민태" in vk["who"], vk)
        pg.click("#vsBack")
        wait_mgr(pg, 12000)
        wait_js(pg, "() => document.querySelectorAll('#mgList .mg-card').length === 2", 8000)

        # 비번 수정 — 허중무 7788 → 12345678
        pg.locator("#mgList .mg-card").nth(1).locator(".mg-edit").click()
        pg.wait_for_timeout(300)
        ed = pg.locator("#mgList .mg-card").nth(1).locator(".mg-editinput")
        record("B10 비번 수정 폼 펼침 — maxlength=8 · placeholder 비밀번호 4~8자리 · 저장/취소",
               ed.count() == 1 and ed.is_visible() and ed.get_attribute("maxlength") == "8" and ed.get_attribute("placeholder") == "비밀번호 4~8자리"
               and pg.locator("#mgList .mg-card").nth(1).locator(".mg-btn-save").inner_text() == "저장"
               and pg.locator("#mgList .mg-card").nth(1).locator(".mg-btn-cancel").inner_text() == "취소")
        pg.screenshot(path=str(SHOTS / "v14_owner_mgr_edit_390.png"), full_page=True)
        ed.fill("12345678")
        pg.locator("#mgList .mg-card").nth(1).locator(".mg-btn-save").click()
        ok_pin = wait_until(pg, lambda: ((get(REG_PATH) or {}).get("sellers") or [{}, {}])[1].get("pin") == "12345678", 8.0)
        reg2 = get(REG_PATH) or {}
        heo2 = (reg2.get("sellers") or [{}, {}])[1]
        record("B10 허중무 비번 수정 → 저장(8자리 12345678 · 해시 변경)", ok_pin and heo2.get("pinHash") != heo.get("pinHash") and str(heo2.get("pinHash", "")).startswith("v14_"),
               (heo2.get("pin"), heo2.get("pinHash")))
        wait_js(pg, "() => { const cs=[...document.querySelectorAll('#mgList .mg-card')]; return cs[1] && cs[1].querySelector('.mg-pw').textContent === '12345678'; }", 6000)
        record("B10 카드에 새 비번 표시 · 수정 폼 닫힘",
               pg.locator("#mgList .mg-card").nth(1).locator(".mg-pw").inner_text() == "12345678"
               and not pg.locator("#mgList .mg-card").nth(1).locator(".mg-editinput").is_visible())
        # 취소 동작
        pg.locator("#mgList .mg-card").first.locator(".mg-edit").click()
        pg.wait_for_timeout(200)
        pg.locator("#mgList .mg-card").first.locator(".mg-editinput").fill("9999")
        pg.locator("#mgList .mg-card").first.locator(".mg-btn-cancel").click()
        pg.wait_for_timeout(200)
        record("B10 취소 → 저장 안 됨(김민태 4545 유지) · 폼 닫힘",
               ((get(REG_PATH) or {}).get("sellers") or [{}])[0].get("pin") == "4545"
               and not pg.locator("#mgList .mg-card").first.locator(".mg-editinput").is_visible())
        # 사장님 나가기
        pg.click("#mgLogout")
        record("B11 사장님 나가기 → 로그인 화면", wait_login(pg, 8000))
        ctx.close()

        # ═══════════════════════ C. 허중무 로그인 · 격리 · C001→C002 ═══════════════════════
        ctx, pg = new_ctx(b)
        pg.goto(BASE + "/index.html?v=14", wait_until="load")
        wait_login(pg)
        # 옛 비번 거부
        pg.fill("#lgName", "허중무")
        pg.fill("#lgPw", "7788")
        pg.click("#lgOpen")
        old_err = wait_js(pg, "() => { const e=document.getElementById('lgErr'); return e && !e.hidden && e.textContent.indexOf('맞지 않아요') >= 0; }", 6000)
        record("C1 비번 수정 후 옛 비번(7788) 로그인 거부", old_err and pg.locator("#loginScreen").is_visible())
        # 새 8자리 비번 로그인
        since_c2 = len(REQS)
        pg.fill("#lgPw", "12345678")
        pg.click("#lgOpen")
        live_c = wait_app_live(pg, 12000)
        since_c2_app = len(REQS)
        pg.wait_for_timeout(900)
        sc = pg.evaluate("() => ({s: __dk.session(), shop: __dk.shopId(), items: __dk.items().length, share: __dk.share.items.length, inp: document.getElementById('stNoInput').value, def: __dk.defaultNo()})")
        record("C2 허중무 + 새 8자리 비번(12345678) 로그인 성공",
               live_c and sc["s"] and sc["s"].get("role") == "seller" and sc["s"].get("name") == "허중무" and sc["s"].get("prefix") == "C", sc["s"])
        record("C2 shopId seller_c_* · 상품 0건 · 공유함 0건 · 첫 품번 C001",
               sc["shop"] == heo2.get("shopId") and sc["items"] == 0 and sc["share"] == 0 and sc["inp"] == "C001" and sc["def"] == "C001", sc)
        shop_heo = sc["shop"]
        meta_heo = "shops/%s/meta/main" % shop_heo
        ok_m0 = wait_until(pg, lambda: (get(meta_heo) or {}).get("nextNo") == "C001", 8.0)
        record("C2 허중무 전용 저장소 meta 생성 — shops/seller_c_*/meta/main nextNo C001", ok_m0, get(meta_heo))
        bt_c = body_text(pg)
        bad_c = [w for w in ("김민태", "4545", "3535", "7788", "B008") if w in bt_c]
        record("C2 셀러 화면에 다른 셀러·사장님 PIN·옛 비번 미노출", not bad_c, bad_c)
        legacy_ls2 = local_json(pg, "dkonly_items_v1")
        legacy_meta2 = local_json(pg, "dkonly_meta_v1")
        heo_items_key = "dkonly_items_v1__" + str(heo2.get("id"))
        heo_items_raw = pg.evaluate("k => localStorage.getItem(k)", heo_items_key)
        record("C2 로컬 키 분리 — 허중무 전용 키(dkonly_items_v1__<id>)만 사용 · 기존 dkonly_items_v1/meta 키 생성 0 · 품번 C001",
               legacy_ls2 is None and legacy_meta2 is None and heo_items_raw == "[]" and pg.evaluate("() => __dk.meta().nextNo") == "C001",
               (legacy_ls2, legacy_meta2, heo_items_raw, pg.evaluate("() => Object.keys(localStorage)")))
        reqs_c = REQS[since_c2:]
        leaked = [r[1] for r in reqs_c if r[1].startswith("shops/dream-karrot-only") and r[1] != REG_PATH]
        record("C2 로그인 확인용 config/sellers 읽기 외 shops/dream-karrot-only 요청 0", not leaked, leaked[:4])
        leaked_app = [r[1] for r in REQS[since_c2_app:] if r[1].startswith("shops/dream-karrot-only")]
        record("C2 허중무 앱 입장 후 shops/dream-karrot-only 요청 완전 0 (레지스트리 포함)", not leaked_app, leaked_app[:4])
        chips = pg.locator("#stPfxRow .chip").all_inner_texts()
        record("C2 품번 접두사 칩에 C(C001) 표시", chips and chips[0].startswith("C") and "C001" in chips[0], chips)
        check_overflow(pg, "허중무 앱 화면", 390)
        pg.screenshot(path=str(SHOTS / "v14_seller_heo_390.png"), full_page=True)
        pg.set_viewport_size({"width": 320, "height": 844})
        pg.wait_for_timeout(300)
        check_overflow(pg, "허중무 앱 화면", 320)
        pg.set_viewport_size({"width": 390, "height": 844})
        pg.wait_for_timeout(200)

        # 실제 상품 등록 C001 → C002
        since_save = len(REQS)
        pg.set_input_files("#stAlbum", [str(FIX / "g1.jpg")])
        ok_cuts = wait_js(pg, "() => __dk.photos().length === 1 && __dk.cuts().length === 7", 30000)
        pg.wait_for_timeout(500)
        pg.fill("#stChest", "50")
        pg.fill("#stLen", "70")
        pg.fill("#stSize", "L")
        record("C3 상품 등록 준비 — 사진 1장 → 7컷 · 품번 C001", ok_cuts and pg.input_value("#stNoInput") == "C001", pg.input_value("#stNoInput"))
        pg.click("#stSave")
        ok_item = wait_until(pg, lambda: len(item_keys(shop_heo)) == 1, 15.0)
        keys = item_keys(shop_heo)
        it = get(keys[0]) if keys else {}
        record("C3 허중무 상품 저장 → shops/seller_c_*/items 에 C001 등록", ok_item and it.get("no") == "C001", it.get("no"))
        ok_meta2 = wait_until(pg, lambda: (get(meta_heo) or {}).get("nextNo") == "C002", 8.0)
        record("C3 저장 후 meta.nextNo C001 → C002 전진", ok_meta2, get(meta_heo))
        ok_inp2 = wait_js(pg, "() => document.getElementById('stNoInput').value === 'C002'", 6000)
        record("C3 저장 후 품번 칸도 C002", ok_inp2, pg.input_value("#stNoInput"))
        share_keys = [k for k in STORE.keys() if k.startswith("shops/%s/share/" % shop_heo) and "/photos/" not in k]
        record("C3 공유함에도 허중무 저장소(share)에 올라감", len(share_keys) >= 1 and (get(share_keys[0]) or {}).get("no") == "C001", len(share_keys))
        record("C3 김민태 저장소(shops/dream-karrot-only) 쓰기 0 · 데이터 그대로(상품 2·B008)",
               not any(r[1].startswith("shops/dream-karrot-only") for r in REQS[since_save:])
               and len(item_keys("dream-karrot-only")) == 2 and (get(META_PATH) or {}).get("nextNo") == "B008",
               writes(since_save, prefix="shops/dream-karrot-only")[:2])
        # 새로고침 → 유지
        pg.reload(wait_until="load")
        live_r = wait_app_live(pg, 12000)
        wait_js(pg, "() => window.__dk && __dk.meta().nextNo === 'C002'", 8000)
        pg.wait_for_timeout(500)
        rr = pg.evaluate("() => ({shop: __dk.shopId(), n: __dk.items().length, no: (__dk.items()[0]||{}).no, m: __dk.meta().nextNo, inp: document.getElementById('stNoInput').value})")
        heo_meta_local = local_json(pg, "dkonly_meta_v1__" + str(heo2.get("id"))) or {}
        record("C3 새로고침 후 허중무 세션·C002·상품 1건 유지 · 전용 로컬 meta 키에 C002",
               live_r and rr["shop"] == shop_heo and rr["n"] == 1 and rr["no"] == "C001" and rr["m"] == "C002" and rr["inp"] == "C002"
               and heo_meta_local.get("nextNo") == "C002", (rr, heo_meta_local.get("nextNo")))
        pg.click(".tabs button[data-tab=capture]")
        pg.wait_for_timeout(300)
        pg.click("#stNext")
        pg.wait_for_timeout(200)
        record("C3 +1 버튼 — C002 → C003", pg.input_value("#stNoInput") == "C003", pg.input_value("#stNoInput"))
        # 더보기 메뉴에 다른 셀러 없음
        pg.click("#btnMore")
        pg.wait_for_timeout(400)
        more_txt = pg.locator("#moreSheet").inner_text()
        record("C3 허중무 더보기 메뉴 — 나가기만 · 타 셀러/사장님 PIN 미노출",
               "나가기" in more_txt and "김민태" not in more_txt and "3535" not in more_txt and "7788" not in more_txt)
        pg.click("#moreSheet [data-close=moreSheet]")
        pg.wait_for_timeout(200)
        record("C 콘솔·페이지 오류 0", len(ERRS) == err_a0, ERRS[err_a0:err_a0 + 3])
        ctx.close()

        # ═══════════════════════ D. v13 회귀 (새 폰 meta.nextNo) ═══════════════════════
        # 허중무: 다른 폰이 C005 로 올려 둔 상태
        mcur = dict(get(meta_heo) or {})
        mcur["nextNo"] = "C005"; mcur["updatedAt"] = int(time.time() * 1000)
        put(meta_heo, mcur)
        ctx, pg = new_ctx(b)
        pg.goto(BASE + "/index.html?v=14", wait_until="load")
        wait_login(pg)
        since_d1 = len(REQS)
        login(pg, "허중무", "12345678")
        live_d = wait_app_live(pg, 12000)
        adopted = wait_js(pg, "() => { try { return JSON.parse(localStorage.getItem('dkonly_meta_v1__' + __dk.session().sellerId) || '{}').nextNo === 'C005'; } catch (e) { return false; } }", 8000)
        pg.wait_for_timeout(600)
        lm = local_json(pg, "dkonly_meta_v1__" + str(heo2.get("id"))) or {}
        record("D1 새 폰 허중무 첫 입장 — 원격 meta.nextNo C005 유지(덮어쓰기 0)",
               live_d and (get(meta_heo) or {}).get("nextNo") == "C005" and lm.get("nextNo") == "C005" and len(writes(since_d1, meta_heo)) == 0,
               {"remote": (get(meta_heo) or {}).get("nextNo"), "local": lm.get("nextNo"), "writes": len(writes(since_d1, meta_heo))})
        record("D1 품번 칸 C005 · 새 폰도 허중무 상품 1건 내려받음",
               pg.input_value("#stNoInput") == "C005" and pg.evaluate("() => __dk.items().length") == 1,
               (pg.input_value("#stNoInput"), pg.evaluate("() => __dk.items().length")))
        # 더 작은 번호 push 차단
        pg.evaluate("() => { __dk.meta().nextNo = 'C003'; __dk.sync.metaDirty = true; __dk.saveMeta(); }")
        pg.wait_for_timeout(700)
        record("D2 더 작은 번호(C003)로 원격 C005 덮어쓰기 차단 · 로컬 C005 회복",
               (get(meta_heo) or {}).get("nextNo") == "C005" and (local_json(pg, "dkonly_meta_v1__" + str(heo2.get("id"))) or {}).get("nextNo") == "C005",
               ((get(meta_heo) or {}).get("nextNo"), (local_json(pg, "dkonly_meta_v1__" + str(heo2.get("id"))) or {}).get("nextNo")))
        # 정상 전진 C006
        pg.evaluate("() => { __dk.meta().nextNo = 'C006'; __dk.saveMeta(); }")
        record("D3 정상 전진 C006 → 원격 반영", wait_until(pg, lambda: (get(meta_heo) or {}).get("nextNo") == "C006", 6.0), (get(meta_heo) or {}).get("nextNo"))
        # 다른 폰이 C007 → 따라옴 (품번 칸은 지금 meta 값을 그대로 두고 있는 상태 — v13 T4 와 같은 조건)
        pg.evaluate("() => { const i = document.getElementById('stNoInput'); if (i) i.value = __dk.meta().nextNo; }")
        mcur = dict(get(meta_heo) or {}); mcur["nextNo"] = "C007"; mcur["updatedAt"] = int(time.time() * 1000); put(meta_heo, mcur)
        fol = wait_js(pg, "() => __dk.meta().nextNo === 'C007' && document.getElementById('stNoInput').value === 'C007'", 6000)
        record("D4 다른 폰의 원격 meta C007 따라옴 · 품번 칸 갱신", fol, (pg.evaluate("() => __dk.meta().nextNo"), pg.input_value("#stNoInput")))
        ctx.close()

        # D5 김민태 새 폰 — 원격 B008 유지
        ctx, pg = new_ctx(b)
        pg.goto(BASE + "/index.html?v=14", wait_until="load")
        wait_login(pg)
        since_d5 = len(REQS)
        login(pg, "김민태", "4545")
        live_d5 = wait_app_live(pg, 12000)
        wait_js(pg, "() => document.getElementById('stNoInput').value === 'B008'", 8000)
        pg.wait_for_timeout(500)
        lm5 = local_json(pg, "dkonly_meta_v1") or {}
        record("D5 새 폰 김민태 — 원격 B008 유지 · meta 쓰기 0 · 상품 2건",
               live_d5 and (get(META_PATH) or {}).get("nextNo") == "B008" and lm5.get("nextNo") == "B008"
               and len(writes(since_d5, META_PATH)) == 0 and pg.evaluate("() => __dk.items().length") == 2,
               {"remote": (get(META_PATH) or {}).get("nextNo"), "local": lm5.get("nextNo"), "writes": len(writes(since_d5, META_PATH))})
        ctx.close()

        # D6 첫 meta 스냅샷 지연 중 더 큰 번호(C009) 저장 → 살아남음
        mcur = dict(get(meta_heo) or {}); mcur["nextNo"] = "C005"; mcur["updatedAt"] = int(time.time() * 1000); put(meta_heo, mcur)
        ctx, pg = new_ctx(b, extra_init="window.__fsDelayMeta=1500;")
        pg.goto(BASE + "/index.html?v=14", wait_until="load")
        wait_login(pg)
        login(pg, "허중무", "12345678")
        live_d6 = wait_app_live(pg, 8000)
        pg.wait_for_timeout(150)
        since_d6 = len(REQS)
        pre = pg.evaluate("() => ({ready: __dk.sync.metaReady, mode: __dk.sync.mode})")
        pg.evaluate("() => { __dk.meta().nextNo = 'C009'; __dk.sync.metaDirty = true; __dk.saveMeta(); }")
        pg.wait_for_timeout(200)
        early = writes(since_d6, meta_heo)
        ok_d6 = wait_until(pg, lambda: (get(meta_heo) or {}).get("nextNo") == "C009", 7.0)
        lm6 = local_json(pg, "dkonly_meta_v1__" + str(heo2.get("id"))) or {}
        record("D6 스냅샷 전 metaReady=false · pushMeta 쓰기 0", live_d6 and pre.get("ready") is False and len(early) == 0, (pre, early[:1]))
        record("D6 스냅샷 전 C009 저장 — C005 로 덮이지 않고 원격·로컬 C009",
               ok_d6 and lm6.get("nextNo") == "C009", {"remote": (get(meta_heo) or {}).get("nextNo"), "local": lm6.get("nextNo")})
        ctx.close()

        # ═══════════════════════ E. 사장님 상품 건수 · 두 번째 새 셀러 분리 ═══════════════════════
        # 현재 store: 허중무 shop items 1건 · meta C009 · 김민태 2건
        ctx, pg = new_ctx(b)
        pg.goto(BASE + "/index.html?v=14", wait_until="load")
        wait_login(pg)
        login(pg, "", "3535")
        wait_mgr(pg, 12000)
        wait_js(pg, "() => document.querySelectorAll('#mgList .mg-card').length === 2", 8000)
        ok_cnt = wait_js(pg, "() => { const cs=[...document.querySelectorAll('#mgList .mg-card .mg-prods')]; return cs.length===2 && cs[0].textContent.indexOf('2')>=0 && cs[1].textContent.indexOf('1')>=0; }", 8000)
        cnts = pg.locator("#mgList .mg-card .mg-prods").all_inner_texts()
        record("E1 사장님 화면 상품 건수 — 김민태 2건 · 허중무 1건", ok_cnt, cnts)
        # 두 번째 새 셀러 테스트 / 11223344 / D
        pg.fill("#mgAddName", "테스트")
        pg.fill("#mgAddPw", "11223344")
        pg.fill("#mgAddPfx", "D")
        pg.click("#mgAddBtn")
        ok_reg3 = wait_until(pg, lambda: len(((get(REG_PATH) or {}).get("sellers") or [])) == 3, 8.0)
        sellers3 = (get(REG_PATH) or {}).get("sellers") or []
        test_rec = sellers3[2] if len(sellers3) > 2 else {}
        record("E1 두 번째 새 셀러 테스트(D·11223344·8자리) 추가 — shopId seller_d_*",
               ok_reg3 and test_rec.get("name") == "테스트" and test_rec.get("prefix") == "D" and str(test_rec.get("shopId", "")).startswith("seller_d_") and test_rec.get("pin") == "11223344", test_rec)
        wait_js(pg, "() => document.querySelectorAll('#mgList .mg-card').length === 3", 6000)
        wait_js(pg, "() => { const cs=[...document.querySelectorAll('#mgList .mg-card .mg-prods')]; return cs.length===3 && /0/.test(cs[2].textContent); }", 6000)
        check_overflow(pg, "사장님 셀러 관리(3명)", 390)
        pg.screenshot(path=str(SHOTS / "v14_owner_mgr_3_390.png"), full_page=True)
        ctx.close()

        # 테스트 로그인 → 완전 분리(D001 · 허중무/김민태 요청 0)
        ctx, pg = new_ctx(b)
        pg.goto(BASE + "/index.html?v=14", wait_until="load")
        wait_login(pg)
        since_e2 = len(REQS)
        login(pg, "테스트", "11223344")
        live_e = wait_app_live(pg, 12000)
        pg.wait_for_timeout(800)
        se = pg.evaluate("() => ({shop: __dk.shopId(), items: __dk.items().length, share: __dk.share.items.length, inp: document.getElementById('stNoInput').value})")
        record("E2 테스트 로그인 — shopId seller_d_* · 상품 0건 · 첫 품번 D001",
               live_e and se["shop"] == test_rec.get("shopId") and se["items"] == 0 and se["share"] == 0 and se["inp"] == "D001", se)
        shop_test = se["shop"]
        ok_mt = wait_until(pg, lambda: (get("shops/%s/meta/main" % shop_test) or {}).get("nextNo") == "D001", 8.0)
        record("E2 테스트 저장소 meta.nextNo D001 생성", ok_mt, get("shops/%s/meta/main" % shop_test))
        leaked_e = [r[1] for r in REQS[since_e2:] if (r[1].startswith("shops/dream-karrot-only") and r[1] != REG_PATH) or r[1].startswith("shops/%s" % shop_heo)]
        record("E2 테스트 로그인 후 김민태·허중무 저장소 요청 0 (로그인 확인 config/sellers 제외)", not leaked_e, leaked_e[:4])
        bt_e = body_text(pg)
        record("E2 테스트 화면에 허중무·김민태·4545·7788 미노출", not any(w in bt_e for w in ("허중무", "김민태", "4545", "7788", "3535")))
        record("E2 김민태(2건)·허중무(1건) 데이터 그대로", len(item_keys("dream-karrot-only")) == 2 and len(item_keys(shop_heo)) == 1)
        ctx.close()

        record("전체 콘솔·페이지 오류 0건", len(ERRS) == 0, ERRS[:4])
        b.close()

    srv.shutdown()
    OUT.write_text(json.dumps({"passed": len(PASS), "failed": len(FAIL), "results": results,
                               "source": str(ROOT / "index.html"), "firestore": "mock-local", "data": "synthetic"},
                              ensure_ascii=False, indent=2))
    print("\n== PASS %d / FAIL %d ==" % (len(PASS), len(FAIL)))
    if FAIL:
        print("FAILED: " + " | ".join(FAIL))
    return 0 if not FAIL else 1


if __name__ == "__main__":
    raise SystemExit(run())
