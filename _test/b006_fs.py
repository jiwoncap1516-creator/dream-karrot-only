"""B006 등록 전/후 Firestore 상태 확인 (shops/dream-karrot-only 전용, 읽기 위주)
   실행: python3 work/dream-karrot-only-pwa/_test/b006_fs.py [dump]
"""
import json
import sys
import urllib.request
import urllib.error

SRV_KEY = "AIzaSyCoZde-lypuS1SPmrItZVVDjgeOl_7FV0A"
PROJECT = "dream-karrot-shop"
SHOP = "dream-karrot-only"
DOCS = "https://firestore.googleapis.com/v1/projects/%s/databases/(default)/documents/" % PROJECT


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


def ls(path, tok):
    st, j = http(DOCS + path + "?pageSize=200", headers={"Authorization": "Bearer " + tok})
    return j.get("documents", []) if st == 200 else []


def plain(v):
    if not isinstance(v, dict):
        return v
    for k in ("stringValue", "integerValue", "doubleValue", "booleanValue", "timestampValue"):
        if k in v:
            return v[k]
    if "mapValue" in v:
        return {kk: plain(vv) for kk, vv in (v["mapValue"].get("fields") or {}).items()}
    return list(v.keys())


def rows(path, tok):
    out = []
    for d in ls(path, tok):
        f = d.get("fields") or {}
        out.append({k: plain(v) for k, v in f.items() if k != "src"})
    return out


def main():
    tok = token()
    for c in ("items", "share", "dispatches", "done"):
        rr = rows("shops/%s/%s" % (SHOP, c), tok)
        print("[%s] %d" % (c, len(rr)))
        for r in rr:
            print("   ", json.dumps(r, ensure_ascii=False)[:400])
    st, j = http(DOCS + "shops/%s/sales/main" % SHOP, headers={"Authorization": "Bearer " + tok})
    print("[sales/main]", json.dumps({k: plain(v) for k, v in (j.get("fields") or {}).items()}, ensure_ascii=False) if st == 200 else st)
    st, j = http(DOCS + "shops/%s/meta/main" % SHOP, headers={"Authorization": "Bearer " + tok})
    print("[meta/main]", st, json.dumps({k: plain(v) for k, v in (j.get("fields") or {}).items()}, ensure_ascii=False)[:300] if st == 200 else "")
    print("[shops/dream/items] %d (다른 앱 — 건드리면 안 됨)" % len(ls("shops/dream/items", tok)))


if __name__ == "__main__":
    main()
