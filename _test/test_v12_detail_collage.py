"""🥕 드림 당근셀러 v12 — '디테일 2컷 / 상하 2컷' 라운드 카드 콜라주 로컬 Playwright 검증

   승인 시안(work/_karrot_split_preview/)대로 1번 탭 분할 엔진을 2컷 콜라주로 개편한다.
     · dream-karrot v43과 같은 v37 9컷 구성 — 메인 → 주요마크 확대 → 상하 2컷 → 디테일 2컷 → 확대 → 뒷면 → 원단 확대 → 소매 확대 → 마지막 컷
       (1~4장 7컷 · 5장 8컷 · 6장 9컷 · 마지막 컷 우측 하단 품번 스탬프는 기존대로)
     · 상하 2컷(3번) = 위 카드(넥라인·후드 줌인) + 아래 카드(주머니·밑단 줌인)
       디테일 2컷(4번) = 왼쪽 카드(넥라인·후드끈 줌인) + 오른쪽 카드(로고·주머니·밑단 줌인)
     · 흰 바탕 · 바깥 여백/카드 간격/라운드 42px(1080×1440 기준 = 720×960이면 28px) · 은은한 그림자 · 1px 테두리
       · 카드 우측 하단 반투명 라벨 알약(한글·태국어·영어) — 시안의 '정중앙 흰 선 분할'이 아니다
     · 라벨/번역: '상하 2컷' · '디테일 2컷' · '넥라인 · 후드' · '주머니 · 밑단' · '넥라인 · 후드끈' · '로고 · 주머니 · 밑단'
       (V37_LABELS · V37_MID · AI_DETAIL_LB · DICT th/en)
     · 390px·320px 가로 넘침·글자 잘림·겹침 0건 · 번장/피클 금지 문구 0건 · 콘솔/페이지 에러 0건
   안전: 운영 Firestore는 건드리지 않는다 — firebase 모듈을 /__fs 목으로 바꿔 끼우고 로컬 서버만 쓴다.
   실행: LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu \\
         python3 work/dream-karrot-only-pwa/_test/test_v12_detail_collage.py
"""
import os, sys, json, time, threading, http.server, base64, re
from urllib.parse import urlparse, parse_qs, unquote
from playwright.sync_api import sync_playwright
from PIL import Image, ImageChops

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(HERE, "shots")
os.makedirs(OUT, exist_ok=True)
FIX = os.path.join(HERE, "fixtures")
PORT = 8892
RESULT = os.path.join(HERE, "v12_result.json")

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

NEW_LABELS = ["메인", "주요마크 확대", "상하 2컷", "디테일 2컷", "확대", "뒷면", "원단 확대", "소매 확대", "마지막 컷"]
LB_KO = ["메인", "주요마크 확대", "상하 2컷", "디테일 2컷", "확대", "뒷면", "원단 확대", "소매 확대", "마지막 컷"]


# ───────────────────────── 로컬 서버 + /__fs 목 (운영 Firestore 무관) ─────────────────────────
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


def seed(quality=None):
    now = int(time.time() * 1000)
    with LOCK:
        STORE.clear()
    STORE["shops/dream-karrot-only/meta/main"] = {"nextNo": "B100", "updatedAt": now}
    REQS.clear()


def make_ctx(b, w=390, lang="ko", quality="720"):
    ctx = b.new_context(viewport={"width": w, "height": 844}, locale="ko-KR", timezone_id="Asia/Seoul",
                        accept_downloads=True, service_workers="block", device_scale_factor=2,
                        is_mobile=True, has_touch=True)
    return ctx


def open_page(ctx, lang="ko", quality="720"):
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
          localStorage.removeItem('dkonly_capture_draft_v1');
          if ('%s' === '1080') localStorage.setItem('dkonly_meta_v1', JSON.stringify({quality: '1080'}));
        } catch (e) {}
    """ % (lang, quality))
    pg.goto(URL, wait_until="load")
    pg.wait_for_function("() => window.__dk && window.__dk.sync.mode === 'live'", timeout=25000)
    pg.wait_for_timeout(600)
    return pg


def add_photos(pg, n):
    files = [os.path.join(FIX, "g%d.jpg" % (i + 1)) for i in range(n)]
    pg.set_input_files("#stAlbum", files)
    pg.wait_for_function("() => window.__dk.photos().length === %d" % n, timeout=20000)
    pg.wait_for_timeout(150)
    pg.wait_for_function("() => window.__dk.cuts().length > 0", timeout=30000)
    pg.wait_for_timeout(500)


def save_cut(pg, idx, name):
    d = pg.evaluate("(i) => window.__dk.cuts()[i].src", idx)
    path = os.path.join(OUT, name)
    with open(path, "wb") as f:
        f.write(base64.b64decode(d.split(",", 1)[1]))
    return path


# ───────────────────────── 레이아웃 계측 ─────────────────────────
OVER_JS = r"""(sel) => {
  const vw = innerWidth, de = document.documentElement;
  const off = [], clipped = [], ov = [];
  const root = document.querySelector(sel);
  if (!root) return {missing: true};
  const els = [...root.querySelectorAll('*')].filter(el => el instanceof HTMLElement);
  els.forEach(el => {
    const cs = getComputedStyle(el); const r = el.getBoundingClientRect();
    if (cs.display === 'none' || cs.visibility === 'hidden' || r.width === 0 || r.height === 0) return;
    if (el.closest('#zoomBox') && sel !== '#zoomBox') return;
    if (el.closest('#camModal')) return;
    if (r.right > vw + 0.5 || r.left < -0.5) off.push({c: String(el.className || el.tagName).slice(0, 30), l: Math.round(r.left), rr: Math.round(r.right)});
    if (el.children.length === 0 && (el.textContent || '').trim() && el.scrollWidth > el.clientWidth + 1 && cs.overflow !== 'visible' && cs.whiteSpace === 'nowrap')
      clipped.push({c: String(el.className || el.tagName).slice(0, 30), sw: el.scrollWidth, cw: el.clientWidth, t: (el.textContent || '').trim().slice(0, 24)});
  });
  function pair(sel2, name) {
    const nodes = [...root.querySelectorAll(sel2)].filter(n => { const r = n.getBoundingClientRect(); return r.width > 0 && r.height > 0; });
    for (let i = 0; i < nodes.length; i++) for (let j = i + 1; j < nodes.length; j++) {
      const a = nodes[i].getBoundingClientRect(), b = nodes[j].getBoundingClientRect();
      const ix = Math.min(a.right, b.right) - Math.max(a.left, b.left);
      const iy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
      if (ix > 0.5 && iy > 0.5) ov.push({g: name, i, j, ix: Math.round(ix), iy: Math.round(iy), a: (nodes[i].textContent || '').trim().slice(0, 12), b: (nodes[j].textContent || '').trim().slice(0, 12)});
    }
  }
  pair('.rgrid .rcard', '.rcard');
  pair('.v37-grid .v37-cut, .v37-grid .v37-maincut, .v37-grid .v37-bigcut', '.v37 tile');
  return {vw, scrollW: de.scrollWidth, bodyW: document.body.scrollWidth, off: off.slice(0, 8), clipped: clipped.slice(0, 8), ov: ov.slice(0, 8)};
}"""


def no_overflow(pg, sel, label, w):
    r = pg.evaluate(OVER_JS, sel)
    chk("%s 가로 넘침 0 (%s · %dpx)" % (sel, label, w), not r.get("missing") and r["scrollW"] <= w and r["bodyW"] <= w and not r["off"], r)
    chk("%s 글자 잘림 0 (%s · %dpx)" % (sel, label, w), not r.get("missing") and not r["clipped"], r.get("clipped"))
    chk("%s 요소 겹침 0 (%s · %dpx)" % (sel, label, w), not r.get("missing") and not r["ov"], r.get("ov"))


MODAL_JS = r"""() => {
  const vw = innerWidth, vh = innerHeight;
  const root = document.querySelector('#zoomBox'); const rr = root.getBoundingClientRect();
  const off = [], tight = [], ov = [];
  root.querySelectorAll('*').forEach(el => {
    if (!(el instanceof HTMLElement)) return;
    const cs = getComputedStyle(el); const r = el.getBoundingClientRect();
    if (cs.display === 'none' || cs.visibility === 'hidden' || r.width === 0 || r.height === 0) return;
    if (r.right > vw + 0.5 || r.left < -0.5) off.push({c: String(el.className || el.tagName).slice(0, 30), l: Math.round(r.left), rr: Math.round(r.right)});
    if (el.children.length === 0 && (el.textContent || '').trim() && el.scrollWidth > el.clientWidth + 1 && cs.overflow !== 'visible' && cs.whiteSpace === 'nowrap')
      tight.push({c: String(el.className || el.tagName).slice(0, 30), sw: el.scrollWidth, cw: el.clientWidth, t: (el.textContent || '').trim().slice(0, 24)});
  });
  function pair(sel, name) {
    const nodes = [...root.querySelectorAll(sel)].filter(n => { const r = n.getBoundingClientRect(); return r.width > 0 && r.height > 0; });
    for (let i = 0; i < nodes.length; i++) for (let j = i + 1; j < nodes.length; j++) {
      const a = nodes[i].getBoundingClientRect(), b = nodes[j].getBoundingClientRect();
      const ix = Math.min(a.right, b.right) - Math.max(a.left, b.left);
      const iy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
      if (ix > 0.5 && iy > 0.5) ov.push({g: name, i, j, a: (nodes[i].textContent || '').trim().slice(0, 12), b: (nodes[j].textContent || '').trim().slice(0, 12)});
    }
  }
  ['.zbar > *', '.zthumbs > *', '.zacts > *', '.v38-zcap > *'].forEach(s => pair(s, s));
  const img = document.querySelector('#zoomImg').getBoundingClientRect();
  const zacts = document.querySelector('#zoomActs').getBoundingClientRect();
  return {vw, vh, w: Math.round(rr.width), h: Math.round(rr.height), off: off.slice(0, 8), tight: tight.slice(0, 8), ov: ov.slice(0, 8),
          imgW: Math.round(img.width), imgH: Math.round(img.height), actsBottom: Math.round(zacts.bottom)};
}"""


def no_modal_overflow(pg, label, w):
    r = pg.evaluate(MODAL_JS)
    chk("크게 보기 모달 가로 넘침 0 (%s · %dpx)" % (label, w), not r["off"], r["off"])
    chk("크게 보기 모달 글자 잘림 0 (%s · %dpx)" % (label, w), not r["tight"], r["tight"])
    chk("크게 보기 모달 요소 겹침 0 (%s · %dpx)" % (label, w), not r["ov"], r["ov"])
    return r


# ───────────────────────── 콜라주 픽셀 분석 ─────────────────────────
def near_white(p, t=225):
    return min(p[:3]) >= t


def count_dark(im, box, thr=95):
    px = im.load()
    n = 0
    for y in range(box[1], box[3]):
        for x in range(box[0], box[2]):
            if max(px[x, y][:3]) < thr:
                n += 1
    return n


def analyze_collage(path, vertical, ref_w):
    """vertical=True → 상하 2컷(위/아래), False → 디테일 2컷(왼쪽/오른쪽). ref_w=1080이면 42px · 720이면 28px."""
    im = Image.open(path).convert("RGB")
    W, H = im.size
    px = im.load()
    P = round(42 * W / 1080.0)
    G = P
    R = P
    out = {"w": W, "h": H, "P": P, "corner": [list(px[0, 0]), list(px[W - 1, 0]), list(px[0, H - 1]), list(px[W - 1, H - 1])]}
    out["cornersWhite"] = all(near_white(px[x, y], 248) for x, y in [(0, 0), (W - 1, 0), (0, H - 1), (W - 1, H - 1)])
    # 바깥 흰 여백 — 왼쪽 가장자리 중단(x=0..P/2) 이 흰색
    out["marginLeftWhite"] = all(near_white(px[x, H // 2], 240) for x in range(0, max(4, P // 2)))
    out["marginTopWhite"] = all(near_white(px[W // 4, y], 240) for y in range(0, max(4, P // 2)))
    if vertical:
        # 카드 세로 배치: 위 카드 y=P .. H-P-G-... / 아래 카드 y=P+ch+G ..
        ch = (H - P * 2 - G) // 2
        cw = W - P * 2
        top = (P, P, cw, ch)
        bot = (P, P + ch + G, cw, ch)
        # 가운데 흰 간격 (x=W/4 열, y=H/2 부근)
        xs = W // 4
        run = [y for y in range(H // 2 - 40, H // 2 + 40) if near_white(px[xs, y], 225)]
        out["gap"] = len(run)
        out["gapCenter"] = (min(run) + max(run)) / 2.0 if run else -1
        # 위 카드 아래 모서리(라운드) — 모서리 픽셀은 흰색, 안쪽은 사진
        out["roundCorner"] = list(px[P + 1, top[1] + top[3] - 3])
        out["roundInside"] = list(px[P + R + 4, top[1] + top[3] - R - 4])
        boxes = [top, bot]
    else:
        cw = (W - P * 2 - G) // 2
        ch = H - P * 2
        left = (P, P, cw, ch)
        right = (P + cw + G, P, W - P * 2 - cw - G, ch)
        ys = H // 4
        run = [x for x in range(W // 2 - 40, W // 2 + 40) if near_white(px[x, ys], 225)]
        out["gap"] = len(run)
        out["gapCenter"] = (min(run) + max(run)) / 2.0 if run else -1
        out["roundCorner"] = list(px[right[0] + 2, P + 2])
        out["roundInside"] = list(px[right[0] + R + 4, P + R + 4])
        boxes = [left, right]
    # 카드 안에 사진이 꽉 찼는지 — 첫 카드 가운데는 흰색 여백이 아니다
    b0 = boxes[0]
    out["card0Center"] = list(px[b0[0] + b0[2] // 2, b0[1] + b0[3] // 3])
    out["card0Filled"] = not near_white(out["card0Center"], 246)
    # 우측 하단 라벨 알약(어두운 픽셀 덩어리) — 두 카드 모두
    pills = []
    for (x, y, w, h) in boxes:
        box = (x + w - min(w - 8, 150), y + h - 52, x + w - 8, y + h - 8)
        pills.append(count_dark(im, box))
    out["pills"] = pills
    # 두 카드가 서로 다른 부위인지 — 카드 안 내용 비교 (평균 절대차)
    im0 = im.crop((boxes[0][0] + R + 6, boxes[0][1] + R + 6, boxes[0][0] + boxes[0][2] - R - 6, boxes[0][1] + boxes[0][3] - R - 6)).resize((60, 80))
    im1 = im.crop((boxes[1][0] + R + 6, boxes[1][1] + R + 6, boxes[1][0] + boxes[1][2] - R - 6, boxes[1][1] + boxes[1][3] - R - 6)).resize((60, 80))
    d = ImageChops.difference(im0, im1)
    hist = d.histogram()
    tot = float(60 * 80 * 3)
    mean_diff = sum((i % 256) * v for i, v in enumerate(hist)) / tot
    out["cardDiff"] = round(mean_diff, 2)
    return out


def main():
    src = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    sw = open(os.path.join(ROOT, "sw.js"), encoding="utf-8").read()

    # ── 0. 소스 정적 검사 ────────────────────────────────────────────────
    chk("소스에 번장/번개장터/피클 금지 문구 0건", not BAN.search(src), BAN.findall(src)[:5])
    chk("sw 캐시 dream-karrot-only-v12", "dream-karrot-only-v12" in sw and "const CACHE = 'dream-karrot-only-v12'" in sw and "'dream-karrot-only-v11';" not in sw)
    m = re.search(r"  var DICT = (\{.*?\});\n", src, re.S)
    D = json.loads(m.group(1))
    chk("DICT 한·영 키 수 동일 (%d/%d)" % (len(D["th"]), len(D["en"])), len(D["th"]) == len(D["en"]) and len(D["th"]) > 1100)
    m12 = re.search(r"var DICT_V12 = \{(.*?)\n  \};", src, re.S)
    blk = m12.group(1) if m12 else ""
    need = ["디테일 2컷", "상하 2컷", "넥라인 · 후드끈", "로고 · 주머니 · 밑단", "넥라인 · 후드", "주머니 · 밑단"]
    chk("DICT_V12 라벨 번역 키 %d개 th·en 모두 있음" % len(need),
        bool(blk) and all(blk.count('"%s":' % k) == 2 for k in need), [k for k in need if blk.count('"%s":' % k) != 2])
    chk("DICT_V12 번역값 — 디테일 2컷=ดีเทล 2 ภาพ/Detail 2-up · 상하 2컷=บน-ล่าง 2 ภาพ/Top/bottom 2-up",
        '"디테일 2컷": "ดีเทล 2 ภาพ"' in blk and '"상하 2컷": "บน-ล่าง 2 ภาพ"' in blk and
        '"디테일 2컷": "Detail 2-up"' in blk and '"상하 2컷": "Top/bottom 2-up"' in blk, blk[:200])
    chk("DICT_V12 병합 코드 — DICT 에 th·en 합친 뒤 REV 생성", "Object.keys(DICT_V12).forEach" in src and src.index("DICT_V12") < src.index("var REV = { th: {}, en: {} };"))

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

    chk("V37_LABELS — 상하 2컷 · 디테일 2컷 (예전 '상하 분할'/'좌우 분할' 라벨 없음)",
        "splitH: '상하 2컷', splitV: '디테일 2컷'" in src and "splitH: '상하 분할'" not in src)
    chk("V37_MID = ['주요마크 확대', '상하 2컷', '디테일 2컷', '확대', '뒷면', '원단 확대', '소매 확대']",
        "var V37_MID = ['주요마크 확대', '상하 2컷', '디테일 2컷', '확대', '뒷면', '원단 확대', '소매 확대'];" in src)
    chk("AI_DETAIL_LB 에 '상하 2컷' · '디테일 2컷' 포함", "'상하 2컷', '디테일 2컷'" in src.split("var AI_DETAIL_LB")[1].split(";")[0])
    chk("분할 엔진 — drawSplit(2컷 콜라주) · V43_COLLAGE(pad/gap/rad 42 · refW 1080) · V43_SPLIT_LB 4개 라벨",
        "function drawSplit(ctx, img, rgs, labels, W, H, vertical)" in src and "pad: 42, gap: 42, rad: 42, refW: 1080" in src and
        "splitTop: '넥라인 · 후드', splitBot: '주머니 · 밑단'" in src and "splitL: '넥라인 · 후드끈', splitR: '로고 · 주머니 · 밑단'" in src)
    chk("drawSplit — 흰 바탕(#ffffff) · 라운드 클리핑(roundRect+clip) · 그림자(shadowBlur) · 1px 테두리(stroke) · 라벨 알약(T(label))",
        "ctx.fillStyle = '#ffffff';" in src and "roundRect(ctx, x, y, w, h, R);\n      ctx.clip();" in src and
        "ctx.shadowColor = V43_COLLAGE.shadowColor;" in src and "ctx.strokeStyle = V43_COLLAGE.borderColor;" in src and
        "var txt = label ? T(label) : '';" in src)
    chk("buildCuts — splitH/splitV 는 drawSplit(vertical) 으로 그리고 라벨·rgs 저장 · 마지막 컷만 품번 스탬프(기존대로)",
        "spec.mode === 'splitH') drawSplit(ctx, src, spec.rgs, spec.lbls, size.w, size.h, true)" in src and
        "spec.mode === 'splitV') drawSplit(ctx, src, spec.rgs, spec.lbls, size.w, size.h, false)" in src and
        "at: spec.at, mode: spec.mode, rg: spec.rg, rgs: spec.rgs" in src and
        "if (k === specs.length - 1 && stampNo) {" in src)
    chk("예전 v29 확대 배열(ZOOMS)·'원본 N' 컷 라벨 제거", "var ZOOMS = [" not in src and "label: 'upper'" not in src)
    chk("v37 9컷 구성 — 메인 · 주요마크 확대 · 상하 2컷 · 디테일 2컷 · 확대 · 뒷면 · 원단 확대 · 소매 확대 · 마지막 컷 (7/8/9컷)",
        "label: V37_LABELS.main, mode: 'fit'" in src and "label: V37_LABELS.mark" in src and "label: V37_LABELS.splitH" in src and
        "label: V37_LABELS.splitV" in src and "label: V37_LABELS.zoom" in src and "label: V37_LABELS.back" in src and
        "label: V37_LABELS.fabric" in src and "label: V37_LABELS.sleeve" in src and "label: V37_LABELS.last" in src)
    chk("V37_RG — 디테일 2컷 왼쪽 0.21~0.50·0.025~0.63 / 오른쪽 0.57~0.94·0.23~0.99 (시안 좌표)",
        "splitL:   { x0: 0.21, y0: 0.025, x1: 0.50, y1: 0.63 }" in src and "splitR:   { x0: 0.57, y0: 0.23, x1: 0.94, y1: 0.99 }" in src and
        "splitTop: { x0: 0.51, y0: 0.08, x1: 0.90, y1: 0.27 }" in src and "splitBot: { x0: 0.51, y0: 0.65, x1: 0.98, y1: 0.88 }" in src)
    chk("V37_LABEL_ALIAS — 저장된 옛 라벨 '상하 분할'→'상하 2컷' · '좌우 분할'→'디테일 2컷'",
        "V37_LABEL_ALIAS = { '상하 분할': '상하 2컷', '좌우 분할': '디테일 2컷' }" in src and "var lb = v37LabelName(r.lb || '');" in src)

    with sync_playwright() as p:
        b = p.chromium.launch()

        # ── 1. 390 ko — 2장 업로드 → 7컷 · 라벨 · 콜라주 픽셀 ────────────────
        seed(); ERRS.clear()
        ctx = make_ctx(b, 390, "ko")
        pg = open_page(ctx, "ko")
        add_photos(pg, 2)
        info = pg.evaluate("() => window.__dk.cuts().map(c => ({label:c.label, mode:c.mode, at:c.at, hasRgs: !!c.rgs, n: (c.rgs||[]).length}))")
        chk("2장 업로드 → 7컷", len(info) == 7, len(info))
        chk("컷 라벨 — 메인·주요마크 확대·상하 2컷·디테일 2컷·확대·뒷면·마지막 컷",
            [x["label"] for x in info] == ["메인", "주요마크 확대", "상하 2컷", "디테일 2컷", "확대", "뒷면", "마지막 컷"], [x["label"] for x in info])
        chk("컷 모드 — fit·crop·splitH·splitV·crop·fit·crop (3번 상하 2컷 · 4번 디테일 2컷)",
            [x["mode"] for x in info] == ["fit", "crop", "splitH", "splitV", "crop", "fit", "crop"], [x["mode"] for x in info])
        chk("splitH / splitV 컷에 서로 다른 부위 크롭 좌표 2개(rgs) 저장",
            info[2]["hasRgs"] and info[2]["n"] == 2 and info[3]["hasRgs"] and info[3]["n"] == 2, info[2:4])
        rl = pg.locator("#stRGrid .rpic .rlab").all_inner_texts()
        chk("1번 탭 분할 미리보기 라벨에 '상하 2컷' · '디테일 2컷' 표시 · 옛 라벨(상단·하단·디테일 1) 없음",
            rl == ["메인", "주요마크 확대", "상하 2컷", "디테일 2컷", "확대", "뒷면", "마지막 컷"] and not any(("상단" in x or "하단" in x or "디테일 1" in x) for x in rl), rl)
        cur_no = pg.locator("#stNoInput").input_value().strip()
        chk("1번 탭 분할 미리보기 하단 — 7컷 · 마지막 컷 🏷 %s 찍힘" % cur_no,
            "7컷" in pg.locator("#stCutsCnt").inner_text() and ("🏷 %s 찍힘" % cur_no) in pg.locator("#stRGrid").inner_text(), cur_no)
        no_overflow(pg, "#viewCapture", "ko 1번 탭", 390)
        pg.screenshot(path=os.path.join(OUT, "v12_01_tab1_collage_390.png"), full_page=True)

        p3 = save_cut(pg, 2, "v12_cut3_splitH_720.png")
        p4 = save_cut(pg, 3, "v12_cut4_detailV_720.png")
        a3 = analyze_collage(p3, True, 720)
        a4 = analyze_collage(p4, False, 720)
        print("   splitH:", json.dumps(a3, ensure_ascii=False))
        print("   detail:", json.dumps(a4, ensure_ascii=False))
        for nm, a, vert in (("상하 2컷(3번)", a3, True), ("디테일 2컷(4번)", a4, False)):
            chk("%s — 720×960 (3:4) · 네 모서리 순백(흰 바탕)" % nm, a["w"] == 720 and a["h"] == 960 and a["cornersWhite"], a["corner"])
            chk("%s — 바깥 흰 여백 28px (왼쪽·위 가장자리 흰색)" % nm, a["marginLeftWhite"] and a["marginTopWhite"])
            chk("%s — 카드 사이 흰 간격 약 28px · 화면 정중앙(x=%.0f)에 자리" % (nm, 720 / 2 if not vert else 960 / 2),
                abs(a["gap"] - 28) <= 8 and abs(a["gapCenter"] - (960 / 2 if vert else 720 / 2)) <= 6, (a["gap"], a["gapCenter"]))
            chk("%s — 라운드 모서리 (모서리 픽셀 흰색 · 안쪽은 사진)" % nm,
                min(a["roundCorner"]) >= 200 and min(a["roundInside"]) < 170, (a["roundCorner"], a["roundInside"]))
            chk("%s — 카드 안 사진 꽉 참(가운데가 흰 여백 아니다) · 두 카드 모두 우측 하단 라벨 알약(어두운 픽셀)" % nm,
                a["card0Filled"] and a["pills"][0] >= 800 and a["pills"][1] >= 800, (a["card0Filled"], a["pills"]))
            chk("%s — 두 카드가 서로 다른 부위 (내용 차이 %.1f)" % (nm, a["cardDiff"]), a["cardDiff"] >= 3.0, a["cardDiff"])

        # 1080 화질 — 여백/간격/라운드 42px 로 비례
        pg.evaluate("() => { const s=document.getElementById('stQuality'); s.value='1080'; s.dispatchEvent(new Event('change',{bubbles:true})); }")
        pg.wait_for_function("() => window.__dk.cuts().length === 7 && window.__dk.cuts()[2] && window.__dk.cuts()[2].src.length > 40000", timeout=30000)
        pg.wait_for_timeout(500)
        p3h = save_cut(pg, 2, "v12_cut3_splitH_1080.png")
        p4h = save_cut(pg, 3, "v12_cut4_detailV_1080.png")
        a3h = analyze_collage(p3h, True, 1080)
        a4h = analyze_collage(p4h, False, 1080)
        print("   splitH1080:", json.dumps(a3h, ensure_ascii=False))
        print("   detail1080:", json.dumps(a4h, ensure_ascii=False))
        chk("1080 화질 — 1080×1440 · 상하/디테일 2컷 여백·간격 약 42px · 라운드 42px · 라벨 알약",
            a3h["w"] == 1080 and a3h["h"] == 1440 and a4h["w"] == 1080 and a4h["h"] == 1440 and
            abs(a3h["gap"] - 42) <= 8 and abs(a4h["gap"] - 42) <= 8 and
            min(a3h["roundCorner"]) >= 200 and min(a4h["roundCorner"]) >= 200 and
            a3h["pills"][0] >= 1500 and a3h["pills"][1] >= 1500 and a4h["pills"][0] >= 1500 and a4h["pills"][1] >= 1500,
            (a3h, a4h))
        pg.evaluate("() => { const s=document.getElementById('stQuality'); s.value='720'; s.dispatchEvent(new Event('change',{bubbles:true})); }")
        pg.wait_for_function("() => window.__dk.cuts().length === 7", timeout=30000)
        pg.wait_for_timeout(500)

        # ── 2번 탭 저장 → 격자 라벨 · 크게 보기 모달 캡션 ──
        pg.evaluate("() => { const i=document.getElementById('stNoInput'); i.value='B777'; i.dispatchEvent(new Event('input',{bubbles:true})); }")
        pg.wait_for_timeout(300)
        pg.click("#stSave")
        pg.wait_for_function("() => window.__dk.state.tab === 'share' && window.__dk.share.items.length > 0", timeout=30000)
        pg.wait_for_timeout(1200)
        grid_lb = pg.locator(".v37-cutlb").all_inner_texts()
        chk("2번 탭 격자 컷 라벨 — 주요마크 확대 · 상하 2컷 · 디테일 2컷 (메인·마지막 컷 배지 포함 7컷)",
            pg.locator(".v37-cutlb").count() == 5 and grid_lb == ["주요마크 확대", "상하 2컷", "디테일 2컷", "확대", "뒷면"] and
            "메인" in pg.locator(".v37-mainbd").inner_text() and "마지막 컷" in pg.locator(".v37-bnum").inner_text(), grid_lb)
        pg.screenshot(path=os.path.join(OUT, "v12_02_tab2_grid_390.png"), full_page=True)
        no_overflow(pg, "#viewShare", "ko 2번 탭", 390)

        pg.locator(".v37-cutlb").filter(has_text="디테일 2컷").first.click()
        pg.wait_for_function("() => document.getElementById('zoomBox').classList.contains('on')", timeout=5000)
        pg.wait_for_timeout(700)
        chk("디테일 2컷 크게 보기 모달 — 캡션 '4번 · 디테일 2컷' · 품번 B777",
            pg.locator("#zoomCapName").inner_text().strip() == "4번 · 디테일 2컷" and
            pg.locator("#zoomCapNo").inner_text().strip() == "B777", (pg.locator("#zoomCapName").inner_text(), pg.locator("#zoomCapNo").inner_text()))
        mr = no_modal_overflow(pg, "ko 디테일 2컷", 390)
        chk("모달 이미지 비율 3:4 유지 · 하단 버튼 화면 안", abs(mr["imgW"] / max(1, mr["imgH"]) - 0.75) <= 0.03 and mr["actsBottom"] <= 844, mr)
        pg.screenshot(path=os.path.join(OUT, "v12_03_modal_detail_ko_390.png"))
        pg.locator("#zoomActs button.x").click()
        pg.wait_for_timeout(350)

        # 3번 상하 2컷 모달
        pg.locator(".v37-cutlb").filter(has_text="상하 2컷").first.click()
        pg.wait_for_function("() => document.getElementById('zoomBox').classList.contains('on')", timeout=5000)
        pg.wait_for_timeout(700)
        chk("상하 2컷 크게 보기 모달 — 캡션 '3번 · 상하 2컷'",
            pg.locator("#zoomCapName").inner_text().strip() == "3번 · 상하 2컷", pg.locator("#zoomCapName").inner_text())
        no_modal_overflow(pg, "ko 상하 2컷", 390)
        pg.screenshot(path=os.path.join(OUT, "v12_04_modal_splitH_ko_390.png"))
        pg.locator("#zoomActs button.x").click()
        pg.wait_for_timeout(350)

        chk("금지 문구 0 (ko 390)", not BAN.search(pg.locator("body").inner_text()))
        chk("콘솔·페이지 에러 0 (ko 390)", not ERRS, ERRS[:5])
        ctx.close()

        # ── 2. 컷 수 — 1장 7컷 · 5장 8컷 · 6장 9컷 ────────────────────────
        for n, exp in ((1, ["메인", "주요마크 확대", "상하 2컷", "디테일 2컷", "확대", "뒷면", "마지막 컷"]),
                       (5, ["메인", "주요마크 확대", "상하 2컷", "디테일 2컷", "확대", "뒷면", "원단 확대", "마지막 컷"]),
                       (6, ["메인", "주요마크 확대", "상하 2컷", "디테일 2컷", "확대", "뒷면", "원단 확대", "소매 확대", "마지막 컷"])):
            seed(); ERRS.clear()
            ctx = make_ctx(b, 390, "ko")
            pg = open_page(ctx, "ko")
            add_photos(pg, n)
            lbs = pg.evaluate("() => window.__dk.cuts().map(c => c.label)")
            modes = pg.evaluate("() => window.__dk.cuts().map(c => c.mode)")
            chk("%d장 업로드 → %d컷 · 라벨 순서 %s" % (n, len(exp), " · ".join(exp[:4]) + " …"), lbs == exp and len(modes) == len(exp), lbs)
            chk("%d장 — 3번 상하 2컷(splitH) · 4번 디테일 2컷(splitV)" % n, modes[2] == "splitH" and modes[3] == "splitV", modes)
            chk("%d장 — 콘솔·페이지 에러 0" % n, not ERRS, ERRS[:4])
            if n == 6:
                pg.screenshot(path=os.path.join(OUT, "v12_05_tab1_9cuts_390.png"), full_page=True)
            ctx.close()

        # ── 3. 320px ko — 넘침·겹침 0 ──────────────────────────────────────
        seed(); ERRS.clear()
        ctx = make_ctx(b, 320, "ko")
        pg = open_page(ctx, "ko")
        add_photos(pg, 2)
        no_overflow(pg, "#viewCapture", "ko 1번 탭", 320)
        pg.screenshot(path=os.path.join(OUT, "v12_06_tab1_320.png"), full_page=True)
        pg.click("#stSave")
        pg.wait_for_function("() => window.__dk.state.tab === 'share' && window.__dk.share.items.length > 0", timeout=30000)
        pg.wait_for_timeout(1200)
        no_overflow(pg, "#viewShare", "ko 2번 탭", 320)
        pg.screenshot(path=os.path.join(OUT, "v12_07_tab2_320.png"), full_page=True)
        pg.locator(".v37-cutlb").filter(has_text="디테일 2컷").first.click()
        pg.wait_for_function("() => document.getElementById('zoomBox').classList.contains('on')", timeout=5000)
        pg.wait_for_timeout(700)
        no_modal_overflow(pg, "ko 디테일 2컷", 320)
        pg.screenshot(path=os.path.join(OUT, "v12_08_modal_320.png"))
        chk("320px — 콘솔·페이지 에러 0", not ERRS, ERRS[:4])
        ctx.close()

        # ── 4. 태국어 · 영어 (390) — 라벨 번역 · 모달 캡션 · 콜라주 알약 ──────
        TR = {"th": {"grid": "ดีเทล 2 ภาพ", "grid2": "บน-ล่าง 2 ภาพ", "cap": "4 · ดีเทล 2 ภาพ", "capH": "3 · บน-ล่าง 2 ภาพ",
                     "pilL": "คอเสื้อ · สายฮู้ด", "pilR": "โลโก้ · กระเป๋า · ชายเสื้อ", "pilT": "คอเสื้อ · ฮู้ด", "pilB": "กระเป๋า · ชายเสื้อ"},
              "en": {"grid": "Detail 2-up", "grid2": "Top/bottom 2-up", "cap": "No. 4 · Detail 2-up", "capH": "No. 3 · Top/bottom 2-up",
                     "pilL": "Neckline · Drawstring", "pilR": "Logo · Pocket · Hem", "pilT": "Neckline · Hood", "pilB": "Pocket · Hem"}}
        for lang in ("th", "en"):
            seed(); ERRS.clear()
            ctx = make_ctx(b, 390, lang)
            pg = open_page(ctx, lang)
            add_photos(pg, 2)
            rl = pg.locator("#stRGrid .rpic .rlab").all_inner_texts()
            chk("%s — 1번 탭 컷 라벨 번역 (디테일 2컷·상하 2컷 포함 · 한글 0건)" % lang,
                TR[lang]["grid"] in rl and TR[lang]["grid2"] in rl and not re.search("[가-힣]", " ".join(rl)), rl)
            pth = save_cut(pg, 3, "v12_cut4_detailV_%s_720.png" % lang)
            ph = save_cut(pg, 2, "v12_cut3_splitH_%s_720.png" % lang)
            ath = analyze_collage(pth, False, 720)
            apt = analyze_collage(ph, True, 720)
            chk("%s — 라운드 카드 콜라주 픽셀 유지 (여백·간격·라운드·라벨 알약)" % lang,
                ath["cornersWhite"] and abs(ath["gap"] - 28) <= 8 and ath["pills"][0] >= 800 and ath["pills"][1] >= 800 and
                apt["pills"][0] >= 800 and apt["pills"][1] >= 800 and min(apt["roundCorner"]) >= 200, (ath["gap"], ath["pills"], apt["pills"]))
            # 굽힌 라벨 알약 글자가 한국어 컷과 다르다(번역된 글자로 그려짐)
            im_ko = Image.open(os.path.join(OUT, "v12_cut4_detailV_720.png")).convert("RGB")
            im_lg = Image.open(pth).convert("RGB")
            diff = ImageChops.difference(im_ko.crop((190, 932 - 56, 342, 934)), im_lg.crop((190, 932 - 56, 342, 934))).convert("L")
            chk("%s — 카드 라벨 알약이 번역 글자로 구워짐 (한국어 컷 알약과 다름)" % lang, diff.getbbox() is not None and sum(diff.histogram()[20:]) > 50)
            no_overflow(pg, "#viewCapture", "%s 1번 탭" % lang, 390)
            pg.click("#stSave")
            pg.wait_for_function("() => window.__dk.state.tab === 'share' && window.__dk.share.items.length > 0", timeout=30000)
            pg.wait_for_timeout(1200)
            glb = [x.strip() for x in pg.locator(".v37-cutlb").all_inner_texts()]
            chk("%s — 2번 탭 격자 라벨 번역" % lang, TR[lang]["grid"] in glb and TR[lang]["grid2"] in glb and not re.search("[가-힣]", " ".join(glb)), glb)
            no_overflow(pg, "#viewShare", "%s 2번 탭" % lang, 390)
            pg.screenshot(path=os.path.join(OUT, "v12_09_tab2_%s_390.png" % lang), full_page=True)
            pg.locator(".v37-cutlb").filter(has_text=TR[lang]["grid"]).first.click()
            pg.wait_for_function("() => document.getElementById('zoomBox').classList.contains('on')", timeout=5000)
            pg.wait_for_timeout(700)
            cap = pg.locator("#zoomCapName").inner_text().strip()
            chk("%s — 크게 보기 모달 캡션 '%s'" % (lang, TR[lang]["cap"]), cap == TR[lang]["cap"], cap)
            no_modal_overflow(pg, "%s 디테일 2컷" % lang, 390)
            pg.screenshot(path=os.path.join(OUT, "v12_10_modal_detail_%s_390.png" % lang))
            pg.locator("#zoomActs button.x").click(); pg.wait_for_timeout(350)
            chk("금지 문구 0 (%s 390)" % lang, not BAN.search(pg.locator("body").inner_text()))
            chk("콘솔·페이지 에러 0 (%s 390)" % lang, not ERRS, ERRS[:4])
            ctx.close()

        # ── 4b. 태국어 · 영어 320px — 좁은 폰 넘침·겹침 0 ──────────────────
        for lang in ("th", "en"):
            seed(); ERRS.clear()
            ctx = make_ctx(b, 320, lang)
            pg = open_page(ctx, lang)
            add_photos(pg, 2)
            no_overflow(pg, "#viewCapture", "%s 1번 탭" % lang, 320)
            pg.click("#stSave")
            pg.wait_for_function("() => window.__dk.state.tab === 'share' && window.__dk.share.items.length > 0", timeout=30000)
            pg.wait_for_timeout(1200)
            no_overflow(pg, "#viewShare", "%s 2번 탭" % lang, 320)
            pg.screenshot(path=os.path.join(OUT, "v12_11_tab2_%s_320.png" % lang), full_page=True)
            pg.locator(".v37-cutlb").filter(has_text=TR[lang]["grid"]).first.click()
            pg.wait_for_function("() => document.getElementById('zoomBox').classList.contains('on')", timeout=5000)
            pg.wait_for_timeout(700)
            no_modal_overflow(pg, "%s 디테일 2컷" % lang, 320)
            pg.screenshot(path=os.path.join(OUT, "v12_12_modal_%s_320.png" % lang))
            chk("320px %s — 콘솔·페이지 에러 0" % lang, not ERRS, ERRS[:4])
            ctx.close()

        b.close()

    # ── 5. Firestore 쓰기 경로 안전 (전부 shops/dream-karrot-only/**) ──
    writes = [k for t, k in REQS if t == "write"]
    chk("로컬 목 Firestore 쓰기 전부 shops/dream-karrot-only/** (다른 경로 0건)", not [k for k in writes if not k.startswith("shops/dream-karrot-only")], writes[:5])

    out = {"pass": len(PASS), "fail": len(FAIL), "failed": FAIL, "t": round(time.time() - T0, 1)}
    json.dump(out, open(RESULT, "w"), ensure_ascii=False, indent=1)
    print("\n=== v12 RESULT === PASS %d FAIL %d (%.1fs)" % (len(PASS), len(FAIL), time.time() - T0))
    if FAIL:
        print("FAILED:", FAIL)


if __name__ == "__main__":
    main()
