"""Live probe: what amounts does product 9999 actually accept right now?

Sends real signed 'init' requests to the gateway for a ladder of amounts and
records code + message for each. Answers the user's question directly:
is 9999 a fixed floor (100) or a drifting availability pool?
"""
import hashlib
import json
import secrets
import time
import urllib.request

CFG = json.load(open("payment-config.130.live.json", encoding="utf-8"))
GW = CFG["gateway"].rstrip("/")
SECRET = CFG["secret"]
MCH = CFG["mchKey"]
PRODUCT = CFG["channels"]["bank"]
NOTIFY = CFG["publicOrigin"].rstrip("/") + "/api/payments/notify"


def sign(params):
    items = sorted((k, v) for k, v in params.items() if k != "sign" and v != "" and v is not None)
    raw = "&".join(f"{k}={v}" for k, v in items) + SECRET
    return hashlib.md5(raw.encode("utf-8")).hexdigest()


def init(amount_fen, tag):
    params = {
        "mchOrderNo": f"PROBE{int(time.time()*1000)}{tag}",
        "product": PRODUCT,
        "amount": amount_fen,
        "mchUserId": f"U{int(time.time()*1000)}{tag}",   # unique -> avoid 601 重复建单
        "notifyUrl": NOTIFY,
    }
    # mirror call_gateway(): it injects mchKey + nonce + ms timestamp
    params = dict(params, mchKey=MCH, nonce=secrets.token_hex(16),
                  timestamp=str(int(time.time() * 1000)))
    params["sign"] = sign(params)
    body = json.dumps(params).encode("utf-8")
    req = urllib.request.Request(
        f"{GW}/api/v1/payment/init", data=body, method="POST",
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            # Cloudflare edge rejects requests without a User-Agent
            # (error code: 1010 browser_signature_banned). See call_gateway().
            "User-Agent": "ShortMax/1.0",
        },
    )
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=50) as r:
            data = json.loads(r.read())
    except urllib.error.HTTPError as e:
        return {"amount_yuan": amount_fen / 100, "err": f"HTTP {e.code}",
                "body": e.read().decode("utf-8", "replace")[:200], "elapsed": round(time.time()-t0, 1)}
    except Exception as e:
        return {"amount_yuan": amount_fen / 100, "err": f"{type(e).__name__}: {e}", "elapsed": round(time.time()-t0, 1)}
    d = data.get("data", {}) or {}
    return {
        "amount_yuan": amount_fen / 100,
        "code": data.get("code"),
        "msg": data.get("message") or data.get("msg"),
        "payStatus": d.get("payStatus"),
        "hasPayUrl": bool((d.get("url") or {}).get("payUrl")),
        "serial": d.get("serialOrderNo"),
        "elapsed": round(time.time()-t0, 1),
    }


print(f"product={PRODUCT}  mchKey={MCH}  gateway={GW}\n")

# The ladder: declared floor (100), my earlier observations, and the big tiers
LADDER = [100, 150, 300, 500, 1000, 2000, 3000]

for i, yuan in enumerate(LADDER):
    res = init(yuan * 100, f"A{i}")
    print(json.dumps(res, ensure_ascii=False))
    time.sleep(1.5)
