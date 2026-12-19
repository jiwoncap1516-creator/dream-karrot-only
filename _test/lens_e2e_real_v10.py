"""🥕 dream-karrot-only v10 — 🔍 렌즈 403 해결 실제 구글 서버 E2E (가로채기 없음)

로컬 서버(http://127.0.0.1:8895 — github.io 처럼 non-null origin)에서 실제 index.html 을 열고
window.__dk.shareLensOpen(실제 JPEG data URL) 로 실제 https://lens.google.com/v3/upload 에 제출한다.

  before: 페이지에서 직접 form POST → Origin: http://127.0.0.1:8895 → HTTP 403
  after : 앱 shareLensOpen → sandbox iframe(Origin: null) → HTTP 303 → www.google.com/search?...&udm=26

주의: 이 실행 환경 IP(데이터센터)는 구글 검색을 /sorry(reCAPTCHA)로 보낸다 — 평범한 google.com/search?q= 도 같음.
      그래서 최종 화면이 /sorry 인 것은 환경 요인이며, 실제 구글 303 → search(udm=26) 200 도달로 확인한다.

실행: LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \
      python3 work/dream-karrot-only-pwa/_test/lens_e2e_real_v10.py
"""
import os, sys, json, time, base64, threading, http.server

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(HERE, "shots")
os.makedirs(OUT, exist_ok=True)
PORT = 8895
RESULT = os.path.join(HERE, "v10_lens_e2e_real_result.json")


class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ROOT, **kw)

    def log_message(self, *a):
        pass


srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()

from playwright.sync_api import sync_playwright

raw = open(os.path.join(HERE, "fixtures", "g1.jpg"), "rb").read()
DATA_URL = "data:image/jpeg;base64," + base64.b64encode(raw).decode()
STEPS = []


def step(name, ok, extra=None):
    STEPS.append({"name": name, "ok": bool(ok), "extra": extra})
    print(("[PASS] " if ok else "[FAIL] ") + name + ("" if extra is None else " :: " + json.dumps(extra, ensure_ascii=False)[:500]), flush=True)


DIRECT_JS = r"""(src) => {
  const m = /^data:([^;,]+)?(;base64)?,([\s\S]*)$/i.exec(src);
  const mime = m[1] || 'image/jpeg';
  const bin = atob(m[3].replace(/\s+/g, ''));
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  const file = new File([bytes], 'main.jpg', { type: mime });
  const dt = new DataTransfer(); dt.items.add(file);
  const inp = document.createElement('input'); inp.type = 'file'; inp.name = 'encoded_image'; inp.files = dt.files;
  const form = document.createElement('form');
  form.method = 'POST'; form.enctype = 'multipart/form-data';
  form.action = 'https://lens.google.com/v3/upload?stcs=' + Date.now() + '&hl=ko';
  form.target = '_blank';
  form.appendChild(inp); document.body.appendChild(form); form.submit();
  return true;
}"""


def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=["--no-sandbox"])
        ctx = b.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR", timezone_id="Asia/Seoul",
                            service_workers="block")
        pg = ctx.new_page()
        REC = {"reqs": [], "resps": []}

        def on_req(r):
            if "lens.google.com" in r.url or "google.com" in r.url:
                REC["reqs"].append({"url": r.url[:200], "method": r.method,
                                    "origin": r.headers.get("origin", ""), "referer": r.headers.get("referer", ""),
                                    "ct": r.headers.get("content-type", "")})

        def on_resp(r):
            if "lens.google.com" in r.url or "google.com" in r.url:
                REC["resps"].append({"url": r.url[:200], "status": r.status,
                                     "location": r.headers.get("location", "")[:900]})

        ctx.on("request", on_req)
        ctx.on("response", on_resp)
        pg.goto("http://127.0.0.1:%d/index.html" % PORT, wait_until="load")
        pg.wait_for_function("() => window.__dk && typeof window.__dk.shareLensOpen === 'function'", timeout=20000)
        pg.wait_for_timeout(800)
        origin = pg.evaluate("location.origin")
        step("앱 페이지가 non-null origin 에서 열림 (github.io 와 같은 조건)", origin.startswith("http://127.0.0.1"), origin)

        # before: 직접 POST → 403
        REC["reqs"].clear(); REC["resps"].clear()
        with ctx.expect_page(timeout=15000) as pi:
            pg.evaluate(DIRECT_JS, DATA_URL)
        popA = pi.value
        deadline = time.time() + 30
        while time.time() < deadline and not any(x["status"] == 403 for x in REC["resps"]):
            pg.wait_for_timeout(300)
        try:
            popA.wait_for_load_state("domcontentloaded", timeout=15000)
        except Exception:
            pass
        postA = next((x for x in REC["reqs"] if x["method"] == "POST" and "lens.google.com/v3/upload" in x["url"]), None)
        rA = next((x for x in REC["resps"] if "lens.google.com/v3/upload" in x["url"]), None)
        step("(before) 페이지에서 직접 POST — Origin: %s → lens.google.com/v3/upload HTTP 403" % (postA and postA["origin"]),
             bool(postA) and postA["origin"] == origin and rA is not None and rA["status"] == 403,
             {"req_origin": postA and postA["origin"], "resp": rA})
        try:
            popA.screenshot(path=os.path.join(OUT, "v10_e2e_before_403.png"))
        except Exception:
            pass
        popA.close()
        pg.wait_for_timeout(300)

        # after: 앱 shareLensOpen → sandbox iframe → 303
        REC["reqs"].clear(); REC["resps"].clear()
        with ctx.expect_page(timeout=15000) as pi2:
            ok = pg.evaluate("(src) => window.__dk.shareLensOpen(src)", DATA_URL)
        step("(after) 앱 shareLensOpen(sandbox iframe) 호출 true 반환", ok is True, ok)
        popB = pi2.value
        deadline = time.time() + 40
        while time.time() < deadline and not any("google.com/search" in x["url"] for x in REC["resps"]):
            pg.wait_for_timeout(300)
        try:
            popB.wait_for_load_state("domcontentloaded", timeout=20000)
        except Exception:
            pass
        popB.wait_for_timeout(2500)
        postB = next((x for x in REC["reqs"] if x["method"] == "POST" and "lens.google.com/v3/upload" in x["url"]), None)
        rB = next((x for x in REC["resps"] if "lens.google.com/v3/upload" in x["url"]), None)
        searchB = next((x for x in REC["resps"] if "google.com/search" in x["url"]), None)
        step("(after) POST Origin: null · Referer 없음 (sandbox iframe opaque origin)", bool(postB) and postB["origin"] == "null" and not postB["referer"], postB)
        step("(after) 실제 lens.google.com/v3/upload → HTTP 303 · Location = www.google.com/search?...&udm=26",
             rB is not None and rB["status"] == 303 and "www.google.com/search?" in rB["location"] and "udm=26" in rB["location"],
             {"status": rB and rB["status"], "has_vsrid": "vsrid=" in (rB or {}).get("location", ""),
              "has_udm26": "udm=26" in (rB or {}).get("location", "")})
        step("(after) 새 탭이 www.google.com/search?...&udm=26 로 이동 (실제 구글 응답 %s)" % (searchB and searchB["status"]),
             searchB is not None and searchB["status"] in (200, 302), searchB)
        final_url = popB.url
        step("(after) 새 탭 최종 URL — google.com (이 환경 IP 는 /sorry 로봇검사로 보냄)", "google.com" in final_url, final_url[:220])
        try:
            popB.screenshot(path=os.path.join(OUT, "v10_e2e_after_lens_search.png"))
        except Exception:
            pass
        try:
            body = popB.inner_text("body")[:200]
        except Exception:
            body = ""
        step("(after) 새 탭 본문 기록", len(body) > 0, body.replace("\n", " | ")[:180])

        json.dump({"steps": STEPS, "origin": origin,
                   "before": {"req": postA, "resp": rA},
                   "after": {"req": postB, "resp": rB, "search": searchB, "final_url": final_url, "body": body}},
                  open(RESULT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        b.close()
    srv.shutdown()
    passed = sum(1 for s in STEPS if s["ok"])
    print("\n==== v10 LENS REAL E2E: %d / %d PASS ====" % (passed, len(STEPS)))
    return 0 if passed == len(STEPS) else 1


if __name__ == "__main__":
    sys.exit(main())
