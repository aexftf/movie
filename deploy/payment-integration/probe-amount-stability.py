"""Is the accepted-amount set STABLE or DRIFTING?

The 199/200 boundary and the 2000-vs-2500 jump look like an upstream matching
rule, not a fixed whitelist. Test: repeat the same amounts several times and see
whether the outcome for a given amount ever flips. If a value flips within one
run, the pool is dynamic; if it is rock-steady across runs, it is a fixed rule.

Amounts chosen on both sides of every observed boundary, plus the two production
tiers that actually matter (300, 3000).
"""
import hashlib
import json
import secrets
import time
import urllib.request

CFG = json.load(open("payment-config.130.live.json", encoding="utf-8"))
GW = CFG["gateway"].rstrip("/")
SECRET, MCH = CFG["secret"], CFG["mchKey"]
PRODUCT = CFG["channels"]["bank"]
NOTIFY = CFG["publicOrigin"].rstrip("/") + "/api/payments/notify"


def sign(p):
    items = sorted((k, v) for k, v in p.items() if k != "sign" and v != "" and v is not None)
    return hashlib.md5(("&".join(f"{k}={v}" for k, v in items) + SECRET).encode()).hexdigest()


def init(yuan, tag):
    p = {"mchOrderNo": f"REP{int(time.time()*1000)}{tag}", "product": PRODUCT,
         "amount": yuan * 100, "mchUserId": f"P{int(time.time()*1000)}{tag}", "notifyUrl": NOTIFY}
    p = dict(p, mchKey=MCH, nonce=secrets.token_hex(16), timestamp=str(int(time.time() * 1000)))
    p["sign"] = sign(p)
    req = urllib.request.Request(f"{GW}/api/v1/payment/init",
                                 data=json.dumps(p).encode(), method="POST",
                                 headers={"Content-Type": "application/json",
                                          "Accept": "application/json",
                                          "User-Agent": "ShortMax/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=50) as r:
            d = json.loads(r.read())
        dd = d.get("data") or {}
        return str(d.get("code")) == "200" and bool((dd.get("url") or {}).get("payUrl")), str(d.get("code"))
    except Exception as e:
        return False, f"ERR:{type(e).__name__}"


AMOUNTS = [199, 200, 300, 1000, 1500, 2000, 2500, 3000, 3500, 6000]
ROUNDS = 3

print(f"product={PRODUCT}  {ROUNDS} rounds each\n")
meta = {}
for r in range(ROUNDS):
    line = []
    for i, y in enumerate(AMOUNTS):
        ok, code = init(y, f"R{r}A{i}")
        line.append(f"¥{y}={'OK' if ok else code}")
        time.sleep(1.1)
    print(f"round {r+1}: " + "  ".join(line))

print("\n判定：同一金额若在不同轮次结果一致 -> 固定规则；出现翻转 -> 动态池")
