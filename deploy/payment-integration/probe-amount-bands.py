"""Pin down the real acceptance rule for product 9999.

Facts so far (stable across 3 rounds, zero flips):
  300  X   1000 X   1500 O   2000 O   2500 X   3000 X   3500 O   6000 O

The X/O pattern is not a floor. Two candidate explanations:
  (a) the channel accepts only specific BANDS (e.g. 1500-2000, >=3500)
  (b) there is a declared per-band minimum and 2500-3000 falls in a dead band

Test a fine sweep to expose band edges, and force code=610 by going out of the
declared range (below 100 / above 20000) to read the gateway's own statement.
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
    p = {"mchOrderNo": f"EDGE{int(time.time()*1000)}{tag}", "product": PRODUCT,
         "amount": yuan * 100, "mchUserId": f"E{int(time.time()*1000)}{tag}", "notifyUrl": NOTIFY}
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
        ok = str(d.get("code")) == "200" and bool((dd.get("url") or {}).get("payUrl"))
        return ok, str(d.get("code")), (d.get("message") or d.get("msg") or "")[:70]
    except Exception as e:
        return False, f"ERR", f"{type(e).__name__}"


print("── A. 越界探测：让网关自己说出区间（期望 code=610）──")
for y in (99, 1, 20001, 30000):
    ok, code, msg = init(y, f"O{y}")
    print(f"  ¥{y:<7} code={code:<5} {msg}")
    time.sleep(1.1)

print("\n── B. 细扫 1400-2100（找下边界）──")
for y in (1400, 1450, 1480, 1490, 1499, 1500, 1510, 1600, 1900, 1999, 2000, 2010, 2100):
    ok, code, msg = init(y, f"L{y}")
    print(f"  ¥{y:<7} {'✅' if ok else '❌'} code={code}  {msg}")
    time.sleep(1.1)

print("\n── C. 细扫 3300-3600（空洞上边界）──")
for y in (3200, 3300, 3400, 3499, 3500, 3600):
    ok, code, msg = init(y, f"U{y}")
    print(f"  ¥{y:<7} {'✅' if ok else '❌'} code={code}  {msg}")
    time.sleep(1.1)
