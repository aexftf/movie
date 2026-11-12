"""Live probe: do the 4 PRODUCTION price tiers actually get a cashier right now?

PRICES in payment_gateway.py = {experience:300, gold:3000, diamond:6000, honor:15000}

Earlier findings said the 9999 pool drifts, so a single sample proves nothing.
This runs N rounds per tier and reports a success rate, so we can decide whether
enabling the payment switch would actually let users pay -- or would just show
them a "608 未匹配到通道" error after tapping 充值.

Any order we accidentally create is left PROCESSING upstream and simply expires;
mchUserId is unique per attempt so the gateway never returns 601 (duplicate).
"""
import hashlib
import json
import secrets
import sys
import time
import urllib.request

CFG = json.load(open("payment-config.130.live.json", encoding="utf-8"))
GW = CFG["gateway"].rstrip("/")
SECRET = CFG["secret"]
MCH = CFG["mchKey"]
PRODUCT = CFG["channels"]["bank"]
NOTIFY = CFG["publicOrigin"].rstrip("/") + "/api/payments/notify"

ROUNDS = int(sys.argv[1]) if len(sys.argv) > 1 else 3
TIERS = [("体验版", 300), ("黄金", 3000), ("钻石", 6000), ("荣耀", 15000)]


def sign(params):
    items = sorted((k, v) for k, v in params.items() if k != "sign" and v != "" and v is not None)
    raw = "&".join(f"{k}={v}" for k, v in items) + SECRET
    return hashlib.md5(raw.encode("utf-8")).hexdigest()


def init(amount_fen, tag):
    params = {
        "mchOrderNo": f"TIER{int(time.time()*1000)}{tag}",
        "product": PRODUCT,
        "amount": amount_fen,
        "mchUserId": f"T{int(time.time()*1000)}{tag}",
        "notifyUrl": NOTIFY,
    }
    params = dict(params, mchKey=MCH, nonce=secrets.token_hex(16),
                  timestamp=str(int(time.time() * 1000)))
    params["sign"] = sign(params)
    body = json.dumps(params).encode("utf-8")
    req = urllib.request.Request(
        f"{GW}/api/v1/payment/init", data=body, method="POST",
        headers={"Content-Type": "application/json", "Accept": "application/json",
                 "User-Agent": "ShortMax/1.0"},
    )
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=50) as r:
            data = json.loads(r.read())
    except urllib.error.HTTPError as e:
        return {"err": f"HTTP {e.code}", "elapsed": round(time.time()-t0, 1)}
    except Exception as e:
        return {"err": f"{type(e).__name__}", "elapsed": round(time.time()-t0, 1)}
    d = data.get("data", {}) or {}
    return {"code": str(data.get("code")), "msg": data.get("message") or data.get("msg"),
            "hasPayUrl": bool((d.get("url") or {}).get("payUrl")),
            "serial": d.get("serialOrderNo"), "elapsed": round(time.time()-t0, 1)}


print(f"product={PRODUCT}  mchKey={MCH}  rounds={ROUNDS}\n")
summary = {}
for label, yuan in TIERS:
    ok = 0
    for i in range(ROUNDS):
        res = init(yuan * 100, f"{yuan}R{i}")
        good = res.get("code") == "200" and res.get("hasPayUrl")
        ok += 1 if good else 0
        mark = "OK " if good else "FAIL"
        print(f"[{mark}] ¥{yuan:<6} {label:<4} {json.dumps(res, ensure_ascii=False)}")
        time.sleep(1.5)
    summary[f"¥{yuan} {label}"] = f"{ok}/{ROUNDS}"
    print()
print("── 汇总 ──")
for k, v in summary.items():
    print(f"{k:<18} {v}")
