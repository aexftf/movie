"""Ask the gateway for channel metadata instead of guessing from refusals.

Try the documented merchant endpoints and any plausible product/channel listing.
Print raw bodies so an unpublished field is not silently dropped. Everything here
is read-only; no orders are created.
"""
import hashlib
import json
import secrets
import time
import urllib.parse
import urllib.request

CFG = json.load(open("payment-config.130.live.json", encoding="utf-8"))
GW = CFG["gateway"].rstrip("/")
SECRET, MCH = CFG["secret"], CFG["mchKey"]


def sign(p):
    items = sorted((k, v) for k, v in p.items() if k != "sign" and v != "" and v is not None)
    return hashlib.md5(("&".join(f"{k}={v}" for k, v in items) + SECRET).encode()).hexdigest()


def call(path, method="GET", extra=None):
    p = dict(extra or {}, mchKey=MCH, nonce=secrets.token_hex(16), timestamp=str(int(time.time() * 1000)))
    p["sign"] = sign(p)
    url = GW + path
    body = None
    if method == "GET":
        url += "?" + urllib.parse.urlencode(p)
    else:
        body = json.dumps(p).encode()
    req = urllib.request.Request(url, data=body, method=method,
                                 headers={"Content-Type": "application/json",
                                          "Accept": "application/json",
                                          "User-Agent": "ShortMax/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            return r.status, r.read().decode("utf-8", "replace")[:900]
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:400]
    except Exception as e:
        return "ERR", f"{type(e).__name__}: {e}"


ENDPOINTS = [
    ("GET", "/api/v1/merchant/info"),
    ("GET", "/api/v1/merchant/account"),
    ("GET", "/api/v1/payment/products"),
    ("GET", "/api/v1/payment/product/list"),
    ("GET", "/api/v1/payment/channels"),
    ("GET", "/api/v1/merchant/products"),
    ("GET", "/api/v1/merchant/channels"),
    ("POST", "/api/v1/payment/products"),
]

for method, path in ENDPOINTS:
    st, body = call(path, method)
    print(f"───── {method} {path} ─────")
    print(f"HTTP {st}")
    print(body)
    print()
