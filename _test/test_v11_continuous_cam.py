"""🥕 드림 당근셀러 v11 — 1번 탭 '📸 연속 카메라' 로컬 Playwright 검증 (getUserMedia 모사)

   승인 시안(work/_karrot_cam_preview/) 대로 1번 탭 '① 사진'에 연속 카메라를 붙인다.
     · 기존 '카메라로 찍기' 자리 → 📸 연속 카메라 / 여러 장 바로 찍기 버튼 + 아래 점선 보조 버튼 📷 기본 카메라로 한 장만 찍기(stCam)
     · 풀스크린 카메라 모달: ✕ 닫기 · ● 연속 촬영 · N장 · ⚡ 자동(torch) / 뷰파인더 가이드 프레임
       / 찍은 사진 썸네일(최대 6장 · 각 ✕ 삭제) / 🔄 전환(전·후면) / 큰 원형 셔터(canvas JPEG 캡처) / ✅ 완료 (N장)
     · 완료 시 스트림 트랙 stop() → 찍은 사진을 File[] 로 addFiles() 에 넘겨 1번 탭에 일괄 추가
     · 권한 거부·미지원은 기존 기본 카메라(stCam.click()) 로 안전 폴백
     · 한국어 · ไทย · EN 번역 키 추가 · 390px/320px 넘침·겹침 0건
   안전: 운영 Firestore는 건드리지 않는다 — firebase 모듈을 /__fs 목으로 바꿔 끼우고 로컬 서버만 쓴다.
   실행: LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu \\
         python3 work/dream-karrot-only-pwa/_test/test_v11_continuous_cam.py
"""
import os, sys, json, time, threading, http.server, base64, io, re, hashlib
from urllib.parse import urlparse, parse_qs, unquote
from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(HERE, "shots")
os.makedirs(OUT, exist_ok=True)
PORT = 8879
RESULT = os.path.join(HERE, "v11_result.json")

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

CORS = {"access-control-allow-origin": "*", "access-control-allow-headers": "*", "access-control-allow-methods": "POST, GET, OPTIONS"}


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

# ───────────────────────── 가짜 카메라 (canvas.captureStream) ─────────────────────────
FAKE_CAM = r"""
(function () {
  window.__gum = [];
  window.__gumFail = null;
  window.__streams = [];
  window.__torch = [];
  window.__camSeq = 0;
  function fakeStream() {
    var c = document.createElement('canvas');
    c.width = 720; c.height = 720;
    var ctx = c.getContext('2d');
    var tick = 0, seq = window.__camSeq;
    function draw() {
      tick++;
      var hue = (seq * 80 + 40) % 360;
      ctx.fillStyle = 'hsl(' + hue + ',42%,' + (36 + (tick % 2) * 2) + '%)';
      ctx.fillRect(0, 0, 720, 720);
      ctx.fillStyle = 'rgba(255,255,255,.9)';
      ctx.beginPath();
      ctx.roundRect ? ctx.roundRect(200, 120, 320, 480, 30) : ctx.rect(200, 120, 320, 480);
      ctx.fill();
      ctx.fillStyle = 'hsl(' + hue + ',60%,32%)';
      ctx.fillRect(250, 470, 220, 12);
      ctx.fillStyle = '#111';
      ctx.font = 'bold 52px sans-serif';
      ctx.fillText(seq === 1 ? 'CAM A' : ('CAM ' + seq), 250, 70);
    }
    draw();
    var stream = c.captureStream(8);
    var timer = setInterval(draw, 100);
    var tr = stream.getVideoTracks()[0];
    try { tr.getCapabilities = function () { return { torch: true }; }; } catch (e) {}
    try { tr.applyConstraints = function (cc) { window.__torch.push(JSON.parse(JSON.stringify(cc))); return Promise.resolve(); }; } catch (e) {}
    var origStop = tr.stop.bind(tr);
    try {
      tr.stop = function () { clearInterval(timer); return origStop(); };
    } catch (e) { stream.__timer = timer; }
    stream.__timer = timer;
    return stream;
  }
  function md(constraints) {
    window.__gum.push(JSON.parse(JSON.stringify(constraints || {})));
    window.__camSeq++;
    if (window.__gumFail) {
      var e = new Error('mock camera fail');
      e.name = window.__gumFail;
      return Promise.reject(e);
    }
    var s = fakeStream();
    window.__streams.push(s);
    return Promise.resolve(s);
  }
  try {
    Object.defineProperty(navigator, 'mediaDevices', {
      configurable: true,
      value: {
        getUserMedia: md,
        enumerateDevices: function () { return Promise.resolve([]); },
        addEventListener: function () {}
      }
    });
  } catch (e) {
    try { navigator.mediaDevices.getUserMedia = md; } catch (e2) {}
  }
})();
"""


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


def seed():
    now = int(time.time() * 1000)
    with LOCK:
        STORE.clear()
    put = lambda k, v: STORE.__setitem__(k, v)
    put("shops/dream-karrot-only/meta/main", {"nextNo": "B100", "updatedAt": now})


# ───────────────────────── 레이아웃 계측 ─────────────────────────
TAB1_JS = r"""() => {
  const vw = innerWidth, de = document.documentElement;
  const off = [], clipped = [], ov = [];
  const root = document.querySelector('#viewCapture');
  const els = [...root.querySelectorAll('*')].filter(el => el instanceof HTMLElement);
  els.forEach(el => {
    const cs = getComputedStyle(el); const r = el.getBoundingClientRect();
    if (cs.display === 'none' || cs.visibility === 'hidden' || r.width === 0 || r.height === 0) return;
    if (el.closest('#camModal')) return;
    if (r.right > vw + 0.5 || r.left < -0.5) off.push({c: String(el.className || el.tagName).slice(0, 30), l: Math.round(r.left), rr: Math.round(r.right)});
    if (el.children.length === 0 && (el.textContent || '').trim() && el.scrollWidth > el.clientWidth + 1 && cs.overflow !== 'visible' && cs.whiteSpace === 'nowrap')
      clipped.push({c: String(el.className || el.tagName).slice(0, 30), sw: el.scrollWidth, cw: el.clientWidth, t: (el.textContent || '').trim().slice(0, 24)});
  });
  function pair(sel, name) {
    const nodes = [...document.querySelectorAll(sel)].filter(n => { const r = n.getBoundingClientRect(); return r.width > 0 && r.height > 0; });
    for (let i = 0; i < nodes.length; i++) for (let j = i + 1; j < nodes.length; j++) {
      const a = nodes[i].getBoundingClientRect(), b = nodes[j].getBoundingClientRect();
      const ix = Math.min(a.right, b.right) - Math.max(a.left, b.left);
      const iy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
      if (ix > 0.5 && iy > 0.5) ov.push({g: name, i, j, ix: Math.round(ix), iy: Math.round(iy)});
    }
  }
  ['.shoot.v2 > *', '.cam1btn, .shoot.v2', '.card-head > *'].forEach(s => pair(s, s));
  const a = document.querySelector('#stCamCont').getBoundingClientRect();
  const b = document.querySelector('.shoot.v2 .shot.album').getBoundingClientRect();
  const c = document.querySelector('#stCam1').getBoundingClientRect();
  const scrolled = window.scrollY;
  window.scrollTo(0, 0);
  const topEls = [...root.querySelectorAll('.shot, .cam1btn')].map(e => { const r = e.getBoundingClientRect(); return {t: Math.round(r.top), b: Math.round(r.bottom), l: Math.round(r.left), r: Math.round(r.right), h: Math.round(r.height), w: Math.round(r.width)}; });
  window.scrollTo(0, scrolled);
  return {vw, scrollW: de.scrollWidth, bodyW: document.body.scrollWidth, off: off.slice(0, 8), clipped: clipped.slice(0, 8), ov: ov.slice(0, 8),
          cam: {w: Math.round(a.width), h: Math.round(a.height), l: Math.round(a.left), r: Math.round(a.right), t: Math.round(a.top), b: Math.round(a.bottom)},
          alb: {w: Math.round(b.width), h: Math.round(b.height), l: Math.round(b.left), r: Math.round(b.right), t: Math.round(b.top), b: Math.round(b.bottom)},
          cam1: {w: Math.round(c.width), h: Math.round(c.height), l: Math.round(c.left), r: Math.round(c.right), t: Math.round(c.top), b: Math.round(c.bottom)}, topEls};
}"""

MODAL_JS = r"""() => {
  const vw = innerWidth, vh = innerHeight;
  const q = s => document.querySelector(s);
  const R = el => { const r = el.getBoundingClientRect(); return {l: Math.round(r.left * 10) / 10, t: Math.round(r.top * 10) / 10, r: Math.round(r.right * 10) / 10, b: Math.round(r.bottom * 10) / 10, w: Math.round(r.width * 10) / 10, h: Math.round(r.height * 10) / 10}; };
  const over = [], tight = [], ov = [];
  const root = q('#camModal');
  root.querySelectorAll('*').forEach(el => {
    if (!(el instanceof HTMLElement)) return;
    const cs = getComputedStyle(el); const r = el.getBoundingClientRect();
    if (cs.display === 'none' || cs.visibility === 'hidden' || r.width === 0 || r.height === 0) return;
    if (r.right > vw + 0.5 || r.left < -0.5) over.push({c: String(el.className || el.tagName).slice(0, 30), l: Math.round(r.left), rr: Math.round(r.right)});
    if (el.children.length === 0 && (el.textContent || '').trim() && el.scrollWidth > el.clientWidth + 1 && cs.overflow !== 'visible' && (cs.whiteSpace === 'nowrap' || cs.textOverflow === 'ellipsis'))
      tight.push({c: String(el.className || el.tagName).slice(0, 30), sw: el.scrollWidth, cw: el.clientWidth, t: (el.textContent || '').trim().slice(0, 26)});
  });
  function pair(sel, name) {
    const nodes = [...root.querySelectorAll(sel)].filter(n => { const r = n.getBoundingClientRect(); return r.width > 0 && r.height > 0; });
    for (let i = 0; i < nodes.length; i++) for (let j = i + 1; j < nodes.length; j++) {
      const a = nodes[i].getBoundingClientRect(), b = nodes[j].getBoundingClientRect();
      const ix = Math.min(a.right, b.right) - Math.max(a.left, b.left);
      const iy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
      if (ix > 0.5 && iy > 0.5) ov.push({g: name, i, j, ix: Math.round(ix), iy: Math.round(iy), a: (nodes[i].textContent || '').trim().slice(0, 12), b: (nodes[j].textContent || '').trim().slice(0, 12)});
    }
  }
  ['.camtop > *', '.camctrl > *', '.shotshead > *', '.shotslist > *'].forEach(s => pair(s, s));
  const screen = R(root), top = R(q('.camtop')), view = R(q('.camview')), bottom = R(q('.cambottom')),
        shutter = R(q('.shutter')), done = R(q('.camdone')), sw = R(q('.camswitch')), badge = R(q('.cambadge')), close = R(q('.camclose')), flash = R(q('.camflash')), ctrl = R(q('.camctrl'));
  const thumbs = [...root.querySelectorAll('.shotitem')].map(li => {
    const r = R(li.querySelector('.shotthumb')), x = R(li.querySelector('.shotx'));
    return {thumb: r, x, xInside: x.l >= r.l && x.r <= r.r && x.t >= r.t && x.b <= r.b,
            bg: getComputedStyle(li.querySelector('.shotthumb')).backgroundImage.slice(0, 12)};
  });
  const bottoms = [...root.querySelectorAll('.cambottom *')].map(e => e.getBoundingClientRect().bottom);
  const caps = [...root.querySelectorAll('.shotcap')].map(c => c.textContent.trim());
  return {
    vw, vh, screen, top, view, bottom, shutter, done, sw, badge, close, flash,
    modalH: Math.round(root.scrollHeight), modalVisibleH: Math.round(root.getBoundingClientRect().height),
    shutterCenterOff: Math.abs((shutter.l + shutter.r) / 2 - vw / 2),
    shutterCenterYOff: Math.abs((shutter.t + shutter.b) / 2 - (ctrl.t + ctrl.b) / 2),
    doneRightOfShutter: done.l > shutter.r + 0.5, swLeftOfShutter: sw.r < shutter.l + 0.5,
    doneGreen: getComputedStyle(q('.camdone')).backgroundImage.includes('gradient'),
    thumbs, caps,
    bottomInside: bottoms.every(b => b <= vh + 0.5),
    over: over.slice(0, 8), tight: tight.slice(0, 8), ov: ov.slice(0, 8)
  };
}"""


def measure_tab1(pg, label, w):
    r = pg.evaluate(TAB1_JS)
    chk("1번 탭 가로 넘침 0 (%s · %dpx)" % (label, w), r["scrollW"] <= w and r["bodyW"] <= w and not r["off"], (r["off"], r["scrollW"], r["bodyW"]))
    chk("1번 탭 글자 잘림 0 (%s · %dpx)" % (label, w), not r["clipped"], r["clipped"])
    chk("1번 탭 요소 겹침 0 (%s · %dpx)" % (label, w), not r["ov"], r["ov"])
    return r


def measure_modal(pg, label, w, vh=844):
    r = pg.evaluate(MODAL_JS)
    chk("카메라 모달 화면 꽉 참 (%s · %dpx)" % (label, w),
        abs(r["screen"]["l"]) < 0.6 and abs(r["screen"]["t"]) < 0.6 and abs(r["screen"]["w"] - w) < 0.6 and abs(r["screen"]["h"] - vh) < 0.6,
        r["screen"])
    chk("카메라 모달 가로 넘침 0 (%s · %dpx)" % (label, w), not r["over"], r["over"])
    chk("카메라 모달 글자 잘림 0 (%s · %dpx)" % (label, w), not r["tight"], r["tight"])
    chk("카메라 모달 요소 겹침 0 (%s · %dpx)" % (label, w), not r["ov"], r["ov"])
    chk("셔터가 화면 정중앙 · 완료 오른쪽 · 전환 왼쪽 (%s · %dpx)" % (label, w),
        r["shutterCenterOff"] <= 2 and r["shutterCenterYOff"] <= 2 and r["doneRightOfShutter"] and r["swLeftOfShutter"],
        (r["shutterCenterOff"], r["shutterCenterYOff"], r["doneRightOfShutter"], r["swLeftOfShutter"]))
    chk("하단 컨트롤 화면 안 · 완료 초록 그라데이션 (%s · %dpx)" % (label, w),
        r["bottomInside"] and r["bottom"]["b"] <= vh + 0.5 and r["doneGreen"], r["bottom"])
    if r["thumbs"]:
        chk("썸네일 ✕ 모두 썸네일 안 · blob 이미지 (%s · %dpx)" % (label, w),
            all(t["xInside"] for t in r["thumbs"]) and all(t["bg"].startswith('url("blob:') for t in r["thumbs"]), r["thumbs"][:3])
    return r


def make_ctx(b, w=390, lang="ko"):
    ctx = b.new_context(viewport={"width": w, "height": 844}, locale="ko-KR", timezone_id="Asia/Seoul",
                        accept_downloads=True, service_workers="block", device_scale_factor=2,
                        is_mobile=True, has_touch=True)
    return ctx


def open_page(ctx, tab="capture", lang="ko"):
    pg = ctx.new_page()
    pg.on("console", lambda m: ERRS.append("console:" + m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: ERRS.append("pageerror:" + str(e)))
    pg.on("dialog", lambda d: d.accept())
    for name, body in MODS.items():
        pg.route("**/firebasejs/**/" + name, lambda route, request, body=body: route.fulfill(
            status=200, content_type="application/javascript", headers={"access-control-allow-origin": "*"}, body=body))
    pg.add_init_script("""
        try {
          localStorage.setItem('dkonly_lang', '%s');
          localStorage.removeItem('dkonly_tab_v1');
          localStorage.removeItem('dkonly_items_v1');
          localStorage.removeItem('dkonly_meta_v1');
          window.__shared = [];
          navigator.share = function (o) { window.__shared.push({n: (o.files || []).length}); return Promise.resolve(); };
          navigator.canShare = function (o) { return !!(o && o.files && o.files.length); };
        } catch (e) {}
    """ % lang)
    pg.add_init_script(FAKE_CAM)
    pg.goto(URL + ("?tab=" + tab if tab else ""), wait_until="load")
    pg.wait_for_function("() => window.__dk && window.__dk.sync.mode === 'live'", timeout=25000)
    pg.wait_for_timeout(700)
    return pg


def open_cam(pg):
    pg.click("#stCamCont")
    pg.wait_for_function("() => !document.getElementById('camModal').hidden", timeout=5000)
    pg.wait_for_function("() => { const v = document.getElementById('camVideo'); return v && v.videoWidth > 0 && v.readyState >= 2; }", timeout=10000)
    pg.wait_for_timeout(350)


def shoot(pg, n=1, gap=420):
    for _ in range(n):
        pg.click("#camShutter")
        pg.wait_for_timeout(gap)


def main():
    src = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    sw = open(os.path.join(ROOT, "sw.js"), encoding="utf-8").read()

    # ── 0. 소스 정적 검사 ────────────────────────────────────────────────
    chk("소스에 번장/번개장터/피클 금지 문구 0건", not BAN.search(src), BAN.findall(src)[:5])
    chk("sw 캐시 dream-karrot-only-v11", "dream-karrot-only-v11" in sw and "dream-karrot-only-v10" not in sw.split("const CACHE")[1].split("\n")[0])
    m = re.search(r"  var DICT = (\{.*?\});\n", src, re.S)
    D = json.loads(m.group(1))
    chk("DICT 한·영 키 수 동일 (%d/%d)" % (len(D["th"]), len(D["en"])), len(D["th"]) == len(D["en"]) and len(D["th"]) > 1100)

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
    need = ["연속 카메라", "여러 장 바로 찍기", "기본 카메라로 한 장만 찍기", "연속 촬영 · {n}장", "✕ 닫기", "찍은 사진", "최대 {n}장",
            "정면", "✅ 완료 ({n}장)", "⚡ 자동", "⚡ 켬", "🔄 전환", "옷 전체가 프레임 안에 들어오게 맞춰 주세요", "사진 찍기",
            "카메라 권한을 허락해 주세요 · 기본 카메라로 열게요", "사진을 담지 못했어요 · 다시 눌러 주세요"]
    chk("연속 카메라 번역 키 %d개 th·en 모두 있음" % len(need), all(k in D["th"] and k in D["en"] for k in need), [k for k in need if k not in D["th"] or k not in D["en"]])
    chk("소스에 getUserMedia · facingMode ideal · audio:false · torch · canvas toBlob('image/jpeg')",
        "navigator.mediaDevices.getUserMedia" in src and "facingMode: { ideal: CAM.facing }, width: { ideal: 1920 }, height: { ideal: 1920 } }, audio: false" in src
        and "getCapabilities" in src and "applyConstraints({ advanced: [{ torch: next }] })" in src and "'image/jpeg', 0.92" in src)
    chk("소스에 기존 stCam(capture=environment) 유지 + 연속 카메라 버튼 #stCamCont · 기본 카메라 #stCam1",
        'id="stCam" accept="image/*" capture="environment"' in src and 'id="stCamCont"' in src and 'id="stCam1"' in src)
    chk("카메라 코드가 addFiles(files) 로 일괄 추가 · 완료 시 트랙 stop()",
        "addFiles(files);" in src and "camStopStream();" in src and "CAM.stream.getTracks().forEach(function (t) { try { t.stop(); } catch (e) {} });" in src)

    # ── 1. 390 ko — 1번 탭 버튼 · 모달 · 촬영/삭제/완료 · 폴백 ────────────────
    seed(); ERRS.clear()
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = make_ctx(b, 390, "ko")
        pg = open_page(ctx, "capture", "ko")
        pg.wait_for_selector("#stCamCont")

        chk("1번 탭 — 📸 연속 카메라(여러 장 바로 찍기) 버튼 · 앨범 버튼 유지",
            pg.locator("#stCamCont").is_visible() and "연속 카메라" in pg.locator("#stCamCont").inner_text() and
            "여러 장 바로 찍기" in pg.locator("#stCamCont").inner_text() and
            "앨범에서 여러 장" in pg.locator(".shoot.v2 .shot.album").inner_text())
        stc = pg.evaluate("() => { const e = document.getElementById('stCam'); const r = e.getBoundingClientRect(); return {w: r.width, h: r.height, clip: getComputedStyle(e).clip}; }")
        chk("그 아래 점선 보조 버튼 📷 기본 카메라로 한 장만 찍기 · 기존 #stCam(capture=environment) 숨김 연결",
            pg.locator("#stCam1").is_visible() and pg.locator("#stCam1").inner_text().strip().endswith("기본 카메라로 한 장만 찍기") and
            pg.locator("#stCam").count() == 1 and pg.locator("#stCam").get_attribute("capture") == "environment" and
            pg.locator("#stCam").get_attribute("accept") == "image/*" and stc["w"] <= 1 and stc["h"] <= 1, stc)
        chk("기존 '카메라로 찍기' 문구 사라짐 (보이는 화면)", "카메라로 찍기" not in pg.locator("#viewCapture").inner_text())
        r0 = measure_tab1(pg, "ko", 390)
        chk("연속 카메라·앨범 버튼 같은 줄·같은 크기 (높이 98↑)", r0["cam"]["h"] >= 96 and abs(r0["cam"]["h"] - r0["alb"]["h"]) <= 1 and
            abs(r0["cam"]["w"] - r0["alb"]["w"]) <= 1 and abs(r0["cam"]["t"] - r0["alb"]["t"]) <= 1 and r0["alb"]["l"] > r0["cam"]["r"], (r0["cam"], r0["alb"]))
        chk("기본 카메라 보조 버튼 한 줄 전체 폭", r0["cam1"]["h"] >= 28 and r0["cam1"]["w"] >= 300 and r0["cam1"]["t"] > r0["cam"]["b"])
        pg.screenshot(path=os.path.join(OUT, "v11_01_tab1_cam_390.png"))

        # ── 모달 열기 ──
        open_cam(pg)
        gum = pg.evaluate("() => window.__gum")
        chk("📸 연속 카메라 클릭 → getUserMedia 1회 · facingMode ideal environment · 1920×1920 · audio false",
            len(gum) == 1 and gum[0]["video"]["facingMode"]["ideal"] == "environment" and gum[0]["video"]["width"]["ideal"] == 1920 and
            gum[0]["video"]["height"]["ideal"] == 1920 and gum[0]["audio"] is False, gum[:1])
        chk("상단 바 — ✕ 닫기 · ● 연속 촬영 · 0장 · ⚡ 자동",
            pg.locator("#camClose").inner_text().strip() == "✕ 닫기" and pg.locator("#camBadgeTx").inner_text().strip() == "연속 촬영 · 0장" and
            pg.locator("#camFlash").inner_text().strip() == "⚡ 자동" and pg.locator(".recdot").count() == 1)
        chk("뷰파인더 — 실제 비디오 재생 · 가이드 프레임 · 안내 문구 · 3분할·모서리",
            pg.evaluate("""() => { const v = document.getElementById('camVideo'); return !!v.srcObject && v.videoWidth === 720 && !v.paused; }""") and
            pg.locator("#camModal .vfframe").count() == 1 and pg.locator("#camModal .vfcorner").count() == 4 and pg.locator("#camModal .vfgrid i").count() == 4 and
            pg.locator("#camModal .vftip").inner_text().strip() == "옷 전체가 프레임 안에 들어오게 맞춰 주세요")
        chk("하단 — 찍은 사진 0장 · 최대 6장 · 🔄 전환 · 셔터 · ✅ 완료(비활성)",
            pg.locator("#camCnt").inner_text().strip() == "0장" and pg.locator("#camMax").inner_text().strip() == "최대 6장" and
            pg.locator("#camSwitch").inner_text().strip() == "🔄 전환" and pg.locator("#camShutter").is_visible() and
            pg.locator("#camDone").is_disabled() and pg.locator("#camDone").inner_text().strip() == "✅ 완료" and
            pg.locator("#camHint, .camhint").inner_text().strip() == "셔터를 누르면 한 장씩 담기고, 완료하면 1번 탭에 한꺼번에 올라가요")
        chk("모달 열림 동안 본문 스크롤 잠금(body.lock)", pg.evaluate("() => document.body.classList.contains('lock')"))
        measure_modal(pg, "빈 모달 ko", 390)
        pg.screenshot(path=os.path.join(OUT, "v11_02_cam_modal_empty_390.png"))

        # ── ⚡ 토치 토글 (지원 기기) ──
        pg.click("#camFlash"); pg.wait_for_timeout(250)
        t1 = pg.evaluate("() => window.__torch.slice()")
        chk("⚡ 자동 클릭 → torch 켬(applyConstraints advanced torch:true) · 라벨 '⚡ 켬'",
            len(t1) == 1 and t1[0]["advanced"][0]["torch"] is True and pg.locator("#camFlash").inner_text().strip() == "⚡ 켬" and
            pg.locator("#camFlash").get_attribute("aria-label") == "플래시 켬", t1)
        pg.click("#camFlash"); pg.wait_for_timeout(250)
        t2 = pg.evaluate("() => window.__torch.slice()")
        chk("⚡ 한 번 더 → torch 끔(false) · 라벨 '⚡ 자동'", len(t2) == 2 and t2[1]["advanced"][0]["torch"] is False and
            pg.locator("#camFlash").inner_text().strip() == "⚡ 자동", t2)

        # ── 🔄 전환 (전 → 후 → 전) ──
        pg.click("#camSwitch")
        pg.wait_for_function("() => window.__gum.length === 2 && document.getElementById('camVideo').videoWidth > 0", timeout=8000)
        pg.wait_for_timeout(300)
        gum = pg.evaluate("() => window.__gum")
        st = pg.evaluate("() => ({mirror: document.getElementById('camModal').classList.contains('mirror'), tr: window.__streams.map(s => s.getTracks().map(t => t.readyState))})")
        chk("🔄 전환 → 후면(user) 재요청 · 첫 스트림 트랙 stop(ended) · 미리보기 좌우 반전(mirror)",
            gum[1]["video"]["facingMode"]["ideal"] == "user" and st["mirror"] and st["tr"][0] and all(x == "ended" for x in st["tr"][0]), (gum[1:], st))
        pg.click("#camSwitch")
        pg.wait_for_function("() => window.__gum.length === 3 && document.getElementById('camVideo').videoWidth > 0", timeout=8000)
        pg.wait_for_timeout(300)
        st = pg.evaluate("() => ({mirror: document.getElementById('camModal').classList.contains('mirror'), gum: window.__gum[2]})")
        chk("🔄 다시 전환 → environment · mirror 해제", st["gum"]["video"]["facingMode"]["ideal"] == "environment" and not st["mirror"], st)

        # ── 셔터 3장 → 1장 삭제 → 2장 완료 ──
        shoot(pg, 3)
        pg.wait_for_function("() => document.querySelectorAll('#camShots .shotitem').length === 3", timeout=5000)
        chk("셔터 3번 → 배지 '연속 촬영 · 3장' · 썸네일 3장 · 완료 '✅ 완료 (3장)' 활성",
            pg.locator("#camBadgeTx").inner_text().strip() == "연속 촬영 · 3장" and pg.locator("#camCnt").inner_text().strip() == "3장" and
            pg.locator("#camDone").inner_text().strip() == "✅ 완료 (3장)" and pg.locator("#camDone").is_enabled())
        caps = pg.locator("#camShots .shotcap").all_inner_texts()
        chk("썸네일 1 정면 · 2 뒷면 · 3 디테일 · 각 ✕ 삭제 버튼",
            [c.strip().replace("\n", "") for c in caps] == ["1정면", "2뒷면", "3디테일"] and pg.locator("#camShots .shotx").count() == 3, caps)
        chk("썸네일 이미지는 방금 찍은 blob 미리보기 (캔버스 JPEG)",
            pg.evaluate("""() => [...document.querySelectorAll('#camShots .shotthumb')].every(t => /url\\("blob:/.test(getComputedStyle(t).backgroundImage))"""))
        measure_modal(pg, "3장 ko", 390)
        pg.screenshot(path=os.path.join(OUT, "v11_03_cam_modal_3shots_390.png"))

        pg.locator("#camShots .shotitem").nth(1).locator(".shotx").click()
        pg.wait_for_timeout(250)
        chk("썸네일 ✕ 삭제 → 2장 · 배지 '연속 촬영 · 2장' · 완료 '✅ 완료 (2장)' · 캡션 1정면·2뒷면",
            pg.locator("#camShots .shotitem").count() == 2 and pg.locator("#camBadgeTx").inner_text().strip() == "연속 촬영 · 2장" and
            pg.locator("#camDone").inner_text().strip() == "✅ 완료 (2장)" and
            [c.strip().replace("\n", "") for c in pg.locator("#camShots .shotcap").all_inner_texts()] == ["1정면", "2뒷면"])

        # ── 완료 → 모달 닫힘 · 트랙 stop · addFiles(2장) ──
        pg.click("#camDone")
        pg.wait_for_function("() => document.getElementById('camModal').hidden", timeout=5000)
        pg.wait_for_function("() => window.__dk.photos().length === 2", timeout=20000)
        pg.wait_for_function("() => window.__dk.cuts().length > 0", timeout=30000)
        pg.wait_for_timeout(700)
        ph = pg.evaluate("() => window.__dk.photos().map(p => ({name: p.name, pre: (p.src || '').slice(0, 22), len: (p.src || '').length}))")
        chk("완료 → 1번 탭 photos 2장 (karrot_cam_*.jpg · data:image/jpeg) · #stPGrid 2칸 · '2장'",
            len(ph) == 2 and all(x["name"].startswith("karrot_cam_") and x["name"].endswith(".jpg") and x["pre"].startswith("data:image/jpeg") for x in ph) and
            pg.locator("#stPGrid .pcell").count() == 2 and pg.locator("#stPhotoCnt").inner_text().strip() == "2장", ph)
        chk("자동 분할 7컷 (2장 → 7컷) · 되돌리기 숨김",
            pg.evaluate("() => window.__dk.cuts().length") == 7 and pg.locator("#stUndo").is_hidden())
        trs = pg.evaluate("() => window.__streams.map(s => s.getTracks().map(t => t.readyState))")
        chk("완료 시 스트림 트랙 모두 stop() (모든 트랙 ended) · 모달 닫힘 · body.lock 해제",
            trs and all(x == "ended" for s in trs for x in s) and pg.locator("#camModal").is_hidden() and
            not pg.evaluate("() => document.body.classList.contains('lock')"), trs)
        pg.screenshot(path=os.path.join(OUT, "v11_04_tab1_after_2photos_390.png"))
        measure_tab1(pg, "2장 추가 후 ko", 390)

        # ── 다시 열면 남은 자리(최대 4장) · 4장 채우면 그 이상 막힘 · ✕ 닫기 폐기 ──
        open_cam(pg)
        chk("사진 2장 있는 상태 → 최대 4장(MAX_PHOTOS=6 준수) 표시", pg.locator("#camMax").inner_text().strip() == "최대 4장", pg.locator("#camMax").inner_text())
        shoot(pg, 4)
        pg.wait_for_function("() => document.querySelectorAll('#camShots .shotitem').length === 4", timeout=5000)
        pg.click("#camShutter"); pg.wait_for_timeout(300)
        chk("4장 채운 뒤 셔터 → '사진은 최대 6장까지예요' 안내 · 4장 유지",
            pg.locator("#camShots .shotitem").count() == 4 and "사진은 최대 6장까지예요" in pg.locator("#toast").inner_text().strip(),
            pg.locator("#toast").inner_text())
        measure_modal(pg, "4장 ko", 390)
        pg.screenshot(path=os.path.join(OUT, "v11_05_cam_modal_4shots_390.png"))
        pg.click("#camClose"); pg.wait_for_timeout(350)
        trs = pg.evaluate("() => window.__streams.map(s => s.getTracks().map(t => t.readyState))")
        chk("✕ 닫기 → 모달 닫힘 · 찍던 사진 폐기(여전히 2장) · 트랙 모두 ended",
            pg.locator("#camModal").is_hidden() and pg.evaluate("() => window.__dk.photos().length") == 2 and
            all(x == "ended" for s in trs for x in s) and pg.locator("#camShots .shotitem").count() == 0, trs)

        # ── 권한 거부 → 기본 카메라(stCam) 폴백 + 안내 토스트 ──
        pg.evaluate("() => { window.__gumFail = 'NotAllowedError'; }")
        try:
            with pg.expect_file_chooser(timeout=5000) as fci:
                pg.click("#stCamCont")
            fc = fci.value
            pg.wait_for_timeout(300)
            chk("권한 거부(NotAllowedError) → 모달 닫고 기본 카메라(#stCam) 파일 선택창 열림 · 안내 토스트",
                fc is not None and pg.locator("#camModal").is_hidden() and
                "카메라 권한을 허락해 주세요 · 기본 카메라로 열게요" in pg.locator("#toast").inner_text(), pg.locator("#toast").inner_text())
        except Exception as e:
            chk("권한 거부 → 기본 카메라 폴백", False, str(e)[:200])
        pg.evaluate("() => { window.__gumFail = null; }")

        # ── 📷 기본 카메라 보조 버튼 → #stCam 파일 선택창 ──
        try:
            with pg.expect_file_chooser(timeout=5000) as fci:
                pg.click("#stCam1")
            fc = fci.value
            chk("📷 기본 카메라로 한 장만 찍기 → #stCam 파일 선택창(capture) 열림", fc is not None)
        except Exception as e:
            chk("📷 기본 카메라로 한 장만 찍기 → #stCam 파일 선택창", False, str(e)[:200])

        # ── 미지원 브라우저(navigator.mediaDevices 없음) 폴백 ──
        pg.evaluate("""() => { try { Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: undefined }); } catch (e) {} }""")
        try:
            with pg.expect_file_chooser(timeout=5000) as fci:
                pg.click("#stCamCont")
            fc = fci.value
            pg.wait_for_timeout(300)
            chk("mediaDevices 없는 브라우저 → 기본 카메라 폴백 · 안내 토스트",
                fc is not None and pg.locator("#camModal").is_hidden() and
                "이 브라우저에서는 연속 카메라를 쓸 수 없어요 · 기본 카메라로 열게요" in pg.locator("#toast").inner_text(), pg.locator("#toast").inner_text())
        except Exception as e:
            chk("mediaDevices 없는 브라우저 → 기본 카메라 폴백", False, str(e)[:200])

        chk("콘솔·페이지 에러 0 (390 ko)", not ERRS, ERRS[:5])
        ctx.close()

        # ── 2. 320 ko 모달 레이아웃 (3장) ──
        seed(); ERRS.clear()
        ctx = make_ctx(b, 320, "ko")
        pg = open_page(ctx, "capture", "ko")
        pg.wait_for_selector("#stCamCont")
        r0 = measure_tab1(pg, "ko", 320)
        chk("320px 연속 카메라·앨범 같은 줄·같은 크기", abs(r0["cam"]["h"] - r0["alb"]["h"]) <= 1 and abs(r0["cam"]["w"] - r0["alb"]["w"]) <= 1 and r0["cam"]["h"] >= 96, (r0["cam"], r0["alb"]))
        pg.screenshot(path=os.path.join(OUT, "v11_06_tab1_cam_320.png"))
        open_cam(pg)
        shoot(pg, 3)
        pg.wait_for_function("() => document.querySelectorAll('#camShots .shotitem').length === 3", timeout=5000)
        measure_modal(pg, "3장 ko", 320)
        pg.screenshot(path=os.path.join(OUT, "v11_07_cam_modal_3shots_320.png"))
        chk("콘솔·페이지 에러 0 (320 ko)", not ERRS, ERRS[:5])
        ctx.close()

        # ── 3. 태국어 · 영어 (390 · 320) ──
        for lang, w in (("th", 390), ("en", 390), ("th", 320), ("en", 320)):
            seed(); ERRS.clear()
            ctx = make_ctx(b, w, lang)
            pg = open_page(ctx, "capture", lang)
            pg.wait_for_selector("#stCamCont")
            btn_ok = {"th": ("กล้องต่อเนื่อง", "ถ่ายหลายรูปทันที", "ถ่ายรูปเดียวด้วยกล้องพื้นฐาน"),
                      "en": ("Continuous camera", "Shoot several in a row", "One photo with the default camera")}[lang]
            t_cam = pg.locator("#stCamCont").inner_text()
            t_cam1 = pg.locator("#stCam1").inner_text()
            chk("%s 번역 — 1번 탭 연속 카메라·보조 버튼 (%dpx)" % (lang, w),
                btn_ok[0] in t_cam and btn_ok[1] in t_cam and btn_ok[2] in t_cam1, (t_cam, t_cam1))
            r0 = measure_tab1(pg, lang, w)
            pg.screenshot(path=os.path.join(OUT, "v11_08_tab1_%s_%d.png" % (lang, w)))
            open_cam(pg)
            shoot(pg, 2)
            pg.wait_for_function("() => document.querySelectorAll('#camShots .shotitem').length === 2", timeout=5000)
            txt = pg.evaluate("() => document.getElementById('camModal').innerText")
            hangul = re.findall(r"[가-힣]+", txt)
            chk("%s 번역 — 모달 미번역 한글 0건 (%dpx)" % (lang, w), not hangul, hangul[:8])
            exp = {"th": ("ถ่ายต่อเนื่อง · 2 รูป", "สูงสุด 6 รูป", "✅ เสร็จ (2 รูป)", "🔄 สลับกล้อง", "⚡ อัตโนมัติ", "ด้านหน้า", "ด้านหลัง"),
                   "en": ("Continuous · 2 photos", "Up to 6", "✅ Done (2)", "🔄 Flip", "⚡ Auto", "Front", "Back side")}[lang]
            badge = pg.locator("#camBadgeTx").inner_text().strip()
            mx = pg.locator("#camMax").inner_text().strip()
            dn = pg.locator("#camDone").inner_text().strip()
            swt = pg.locator("#camSwitch").inner_text().strip()
            fl = pg.locator("#camFlash").inner_text().strip()
            caps = [c.strip().replace("\n", "") for c in pg.locator("#camShots .shotcap").all_inner_texts()]
            chk("%s 번역 — 배지·최대·완료·전환·플래시·캡션 (%dpx)" % (lang, w),
                badge == exp[0] and mx == exp[1] and dn == exp[2] and swt == exp[3] and fl == exp[4] and caps == ["1" + exp[5], "2" + exp[6]],
                (badge, mx, dn, swt, fl, caps))
            measure_modal(pg, "%s 2장" % lang, w)
            pg.screenshot(path=os.path.join(OUT, "v11_09_modal_%s_%d.png" % (lang, w)))
            chk("금지 문구 0 (%s · %dpx)" % (lang, w), not BAN.search(pg.locator("body").inner_text()))
            chk("콘솔·페이지 에러 0 (%s · %dpx)" % (lang, w), not ERRS, ERRS[:4])
            ctx.close()

        b.close()

    # ── 4. Firestore 쓰기 경로 안전 (전부 shops/dream-karrot-only/**) ──
    writes = [k for t, k in REQS if t == "write"]
    bad = [k for k in writes if not k.startswith("shops/dream-karrot-only")]
    chk("로컬 목 Firestore 쓰기 전부 shops/dream-karrot-only/** (다른 경로 0건)", not bad, bad[:5])

    out = {"pass": len(PASS), "fail": len(FAIL), "failed": FAIL, "t": round(time.time() - T0, 1)}
    json.dump(out, open(RESULT, "w"), ensure_ascii=False, indent=1)
    print("\n=== v11 RESULT === PASS %d FAIL %d (%.1fs)" % (len(PASS), len(FAIL), time.time() - T0))
    if FAIL:
        print("FAILED:", FAIL)


if __name__ == "__main__":
    main()
