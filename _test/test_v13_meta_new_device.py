#!/usr/bin/env python3
"""dream-karrot-only v13 — 새 기기 첫 입장 때 원격 meta.nextNo 덮어쓰기 방지 회귀 테스트.

운영 Firestore·OpenAI에는 아무 요청도 나가지 않는다(모든 외부 요청 차단 + 로컬 모사 Firestore).
서빙하는 index.html 은 메모리에서 관찰용 훅(__v13)만 덧붙이고, 디스크의 원본 파일은 바꾸지 않는다.

확인:
  T1  새 폰(빈 localStorage) 첫 입장 — 원격 meta.nextNo B008 이 그대로 남고, 로컬·품번 칸·상단 품번이 B008
  T1b 로컬에 예전 기본값(B001)만 있는 폰 — 역시 원격 B008 유지·동기화
  T2  방어 로직 — 원격 B008 확인 뒤 기본값 B001·더 작은 B003 을 직접 push 해도 원격은 B008 유지
  T3  정상 전진 — B009·B012 저장은 그대로 원격에 반영
  T4  다른 폰이 원격 meta 를 B013 으로 바꾸면 이 폰도 따라온다
  T5  첫 원격 meta 스냅샷이 늦게 도착하는 사이 로컬에서 더 큰 번호(B009) 저장 — B008 로 덮이지 않고 B009 로 합쳐진다
  T5b 같은 상황에서 더 작은 번호(B002)를 저장한 경우 — 원격 B008 유지(덮어쓰기 차단)
  T6  원격 meta 문서가 없을 때 — 이 폰의 값으로 meta 문서를 한 번 만든다
  T7  콘솔·페이지 오류 0건

실행: python _test/test_v13_meta_new_device.py
"""
import hashlib
import json
import pathlib
import threading
import time
import urllib.parse
import http.server

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = pathlib.Path(__file__).resolve().parent / "v13_meta_new_device_results.json"
LOCK = threading.Lock()
STORE = {}
REQS = []
ERRS = []

SHOP = "dream-karrot-only"
META_PATH = "shops/%s/meta/main" % SHOP
SRC = (ROOT / "index.html").read_text(encoding="utf-8")
assert SRC.count("  bootSync();") == 1
HOOK = """  window.__v13 = {
    get meta() { return meta; }, get sync() { return sync; },
    saveMeta: saveMeta, pushMeta: pushMeta
  };
  bootSync();"""
HTML = SRC.replace("  bootSync();", HOOK).encode("utf-8")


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


class Srv(http.server.ThreadingHTTPServer):
    allow_reuse_address = True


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
    if(!stopped)setTimeout(tick,60);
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


def writes(since=0, path=None):
    with LOCK:
        out = [r for r in REQS[since:] if r[0] == "write"]
    if path:
        out = [r for r in out if r[1] == path]
    return out


def seed(meta="B008", with_meta=True, with_conf=True):
    now = int(time.time() * 1000)
    if with_conf:
        put("shops/dream-karrot-only/config/main", {"label": "dream-karrot-only"})
    if with_meta:
        put(META_PATH, {"nextNo": meta, "note": "빈티지 특성상 미세 사용감 있을 수 있습니다", "updatedAt": now - 50000, "uid": "seed"})
    put("shops/dream-karrot-only/items/iB006", {"no": "B006", "name": "블랙야크 키즈 다운 120", "price": 18000, "chest": "40", "len": "55", "size": "120",
                                                "note": "", "desc": "", "cuts": 7, "createdAt": now - 900000, "updatedAt": now - 800000, "thumb": "", "uid": "seed"})
    put("shops/dream-karrot-only/items/iB007", {"no": "B007", "name": "노스페이스 키즈 플리스 110", "price": 22000, "chest": "42", "len": "56", "size": "110",
                                                "note": "", "desc": "", "cuts": 7, "createdAt": now - 800000, "updatedAt": now - 700000, "thumb": "", "uid": "seed"})


def new_ctx(b, init_extra="", delay_meta=0):
    ctx = b.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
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
        pg.route("**/firebasejs/**/" + name, lambda route, request, body=body: route.fulfill(
            status=200, content_type="application/javascript", headers={"access-control-allow-origin": "*"}, body=body))
    init = "try{localStorage.setItem('dkonly_lang','ko');}catch(e){}" + init_extra
    if delay_meta:
        init += "window.__fsDelayMeta=%d;" % delay_meta
    pg.add_init_script(init)
    return ctx, pg


def wait_js(pg, expr, timeout=8000):
    try:
        pg.wait_for_function(expr, timeout=timeout)
        return True
    except Exception:
        return False


def wait_store(pg, path, key, val, timeout=6.0):
    end = time.time() + timeout
    last = None
    while time.time() < end:
        d = get(path) or {}
        last = d.get(key)
        if d.get(key) == val:
            return True
        pg.wait_for_timeout(100)
    print("   (wait_store timeout %s %s: last=%r)" % (path, key, last), flush=True)
    return False


def local_json(pg, key):
    try:
        return json.loads(pg.evaluate("k => localStorage.getItem(k) || '{}'", key) or "{}")
    except Exception:
        return {}


def no_meta_write_below(path, floor_no, since):
    bad = []
    floor_digits = "".join(c for c in floor_no if c.isdigit())
    for _, k, data in writes(since, path):
        n = str((data or {}).get("nextNo") or "")
        digits = "".join(c for c in n if c.isdigit())
        if data.get("__delete") or (digits and int(digits) < int(floor_digits)):
            bad.append(data)
    return bad


def run():
    results = []

    def record(name, ok, extra=""):
        results.append({"name": name, "passed": bool(ok), "extra": extra})
        chk(name, ok, extra)

    with sync_playwright() as pw:
        b = pw.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage", "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"])

        # ── T1 · 새 폰(빈 localStorage) 첫 입장 ──
        reset_store(); seed()
        since = len(REQS)
        ctx, pg = new_ctx(b)
        pg.goto(BASE + "/index.html", wait_until="load")
        live = wait_js(pg, "() => window.__v13 && __v13.sync.mode === 'live'", 10000)
        adopted = wait_js(pg, "() => (JSON.parse(localStorage.getItem('dkonly_meta_v1')||'{}')).nextNo === 'B008'", 8000)
        pg.wait_for_timeout(700)
        m_remote = get(META_PATH) or {}
        m_local = local_json(pg, "dkonly_meta_v1")
        inp = pg.evaluate("() => (document.getElementById('stNoInput')||{}).value || ''")
        head = pg.evaluate("() => (document.getElementById('stNo')||{}).textContent || ''")
        mw = writes(since, META_PATH)
        items_n = pg.evaluate("() => { try { return (JSON.parse(localStorage.getItem('dkonly_items_v1')||'[]')||[]).length; } catch (e) { return -1; } }")
        record("T1 새 폰 첫 입장 — 원격 meta.nextNo B008 유지", live and m_remote.get("nextNo") == "B008", {"live": live, "remote": m_remote.get("nextNo")})
        record("T1 새 폰 — 로컬 meta B008 로 동기화", m_local.get("nextNo") == "B008", m_local.get("nextNo"))
        record("T1 새 폰 — 입장 직후 meta 쓰기 0건", len(mw) == 0, mw)
        record("T1 새 폰 — 품번 칸·상단 품번이 B008", inp == "B008" and "B008" in head, {"inp": inp, "head": head})
        record("T1 새 폰 — 원격 상품 내려받기(2건)", items_n == 2, items_n)

        # ── T2 · 방어 로직 ──
        since2 = len(REQS)
        pg.evaluate("() => { __v13.meta.nextNo = 'B001'; __v13.sync.metaDirty = true; __v13.pushMeta(); }")
        pg.wait_for_timeout(500)
        pg.evaluate("() => { __v13.meta.nextNo = 'B003'; __v13.sync.metaDirty = true; __v13.pushMeta(); }")
        pg.wait_for_timeout(500)
        m2 = get(META_PATH) or {}
        l2 = local_json(pg, "dkonly_meta_v1")
        bad2 = no_meta_write_below(META_PATH, "B008", since2)
        record("T2 기본값 B001·더 작은 B003 push 해도 원격 B008 유지", m2.get("nextNo") == "B008", m2.get("nextNo"))
        record("T2 차단된 기본값/작은 번호 meta 쓰기 0건", len(bad2) == 0, bad2)
        record("T2 로컬 meta 도 B008 로 되돌아옴", l2.get("nextNo") == "B008", l2.get("nextNo"))

        # ── T3 · 정상 전진 ──
        pg.evaluate("() => { __v13.meta.nextNo = 'B009'; __v13.saveMeta(); }")
        pg.wait_for_timeout(500)
        r3a = (get(META_PATH) or {}).get("nextNo")
        pg.evaluate("() => { __v13.meta.nextNo = 'B012'; __v13.saveMeta(); }")
        pg.wait_for_timeout(500)
        r3b = (get(META_PATH) or {}).get("nextNo")
        record("T3 정상 전진 B009 → 원격 반영", r3a == "B009", r3a)
        record("T3 정상 전진 B012 → 원격 반영", r3b == "B012", r3b)

        # ── T4 · 다른 폰의 원격 meta 를 따라온다 ──
        pg.evaluate("() => { const i = document.getElementById('stNoInput'); if (i) i.value = __v13.meta.nextNo; }")
        cur = get(META_PATH) or {}
        cur["nextNo"] = "B013"
        cur["updatedAt"] = int(time.time() * 1000)
        put(META_PATH, cur)
        fol = wait_js(pg, "() => (JSON.parse(localStorage.getItem('dkonly_meta_v1')||'{}')).nextNo === 'B013'", 5000)
        pg.wait_for_timeout(200)
        inp4 = pg.evaluate("() => (document.getElementById('stNoInput')||{}).value || ''")
        record("T4 다른 폰의 원격 meta B013 를 따라옴", fol, local_json(pg, "dkonly_meta_v1").get("nextNo"))
        record("T4 품번 칸도 B013 로 갱신", inp4 == "B013", inp4)
        record("T1~T4 콘솔·페이지 오류 0건", len(ERRS) == 0, ERRS[:3])
        ctx.close()

        # ── T1b · 로컬에 예전 기본값(B001)만 남은 폰 ──
        reset_store(); seed()
        since1b = len(REQS)
        ctx, pg = new_ctx(b, init_extra="try{localStorage.setItem('dkonly_meta_v1', JSON.stringify({nextNo:'B001'}));}catch(e){}")
        pg.goto(BASE + "/index.html", wait_until="load")
        wait_js(pg, "() => window.__v13 && __v13.sync.mode === 'live'", 10000)
        adopted = wait_js(pg, "() => (JSON.parse(localStorage.getItem('dkonly_meta_v1')||'{}')).nextNo === 'B008'", 8000)
        pg.wait_for_timeout(600)
        m1b = get(META_PATH) or {}
        inp1b = pg.evaluate("() => (document.getElementById('stNoInput')||{}).value || ''")
        record("T1b 로컬 B001 만 있는 폰 — 원격 B008 유지", adopted and m1b.get("nextNo") == "B008" and len(writes(since1b, META_PATH)) == 0, {"remote": m1b.get("nextNo"), "adopted": adopted})
        record("T1b 품번 칸 B008", inp1b == "B008", inp1b)
        ctx.close()

        # ── T5 · 첫 스냅샷 전 더 큰 번호(B009) 저장 ──
        reset_store(); seed()
        since5 = len(REQS)
        ctx, pg = new_ctx(b, delay_meta=1500)
        pg.goto(BASE + "/index.html", wait_until="load")
        live5 = wait_js(pg, "() => window.__v13 && __v13.sync.mode === 'live'", 6000)
        pre5 = pg.evaluate("() => ({ ready: !!__v13.sync.metaReady, mode: __v13.sync.mode })")
        pg.evaluate("() => { __v13.meta.nextNo = 'B009'; __v13.saveMeta(); }")
        pg.wait_for_timeout(200)
        early5 = writes(since5, META_PATH)
        conv5 = wait_store(pg, META_PATH, "nextNo", "B009", 6.0)
        pg.wait_for_timeout(300)
        r5 = (get(META_PATH) or {}).get("nextNo")
        l5 = local_json(pg, "dkonly_meta_v1").get("nextNo")
        record("T5 스냅샷 전 metaReady=false · pushMeta 쓰기 0건", live5 and pre5.get("ready") is False and len(early5) == 0, {"live": live5, "pre": pre5, "writes": early5})
        record("T5 스냅샷 전 로컬 B009 저장 — B008 로 덮이지 않고 원격 B009", r5 == "B009" and l5 == "B009" and conv5, {"remote": r5, "local": l5, "conv": conv5})
        ctx.close()

        # ── T5b · 첫 스냅샷 전 더 작은 번호(B002) 저장 → 덮어쓰기 차단 ──
        reset_store(); seed()
        since5b = len(REQS)
        ctx, pg = new_ctx(b, delay_meta=1500)
        pg.goto(BASE + "/index.html", wait_until="load")
        wait_js(pg, "() => window.__v13 && __v13.sync.mode === 'live'", 6000)
        pg.evaluate("() => { __v13.meta.nextNo = 'B002'; __v13.saveMeta(); }")
        pg.wait_for_timeout(2500)
        r5b = (get(META_PATH) or {}).get("nextNo")
        l5b = local_json(pg, "dkonly_meta_v1").get("nextNo")
        bad5b = no_meta_write_below(META_PATH, "B008", since5b)
        record("T5b 스냅샷 전 B002 저장이어도 원격 B008 유지·로컬 B008 로 회복", r5b == "B008" and l5b == "B008", {"remote": r5b, "local": l5b})
        record("T5b B008 보다 낮춘 meta 쓰기 0건", len(bad5b) == 0, bad5b)
        ctx.close()

        # ── T6 · 원격 meta 문서가 없을 때 ──
        reset_store(); seed(with_meta=False)
        ctx, pg = new_ctx(b)
        pg.goto(BASE + "/index.html", wait_until="load")
        pg.wait_for_timeout(1500)
        m6 = get(META_PATH)
        record("T6 원격 meta 가 없으면 이 폰 값으로 문서 생성(A001)", bool(m6) and m6.get("nextNo") == "A001", m6)
        ctx.close()

        record("전체 콘솔·페이지 오류 0건", len(ERRS) == 0, ERRS[:3])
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
