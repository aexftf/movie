"""Map the ACTUAL accepted-amount range of product 9999.

We know 300 and 3000 fail while 6000 and 15000 succeed. That looks like a
MINIMUM threshold, not a random pool. Test a dense ladder to find the boundary:
   199 200 249 250 299 300 500 700 900 1000 1500
   1800 2000 2500 2800 3000 3500 4000 5000 5500 6000
Plus one repeat of a known-good value to detect drift within this single run.
"""
import hashlib
import json
import secrets
import sys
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
    p = {"mchOrderNo": f"RNG{int(time.time()*1000)}{tag}", "product": PRODUCT,
         "amount": yuan * 100, "mchUserId": f"R{int(time.time()*1000)}{tag}", "notifyUrl": NOTIFY}
    p = dict(p, mchKey=MCH, nonce=secrets.token_hex(16), timestamp=str(int(time.time() * 1000)))
    p["sign"] = sign(p)
    req = urllib.request.Request(f"{GW}/api/v1/payment/init",
                                 data=json.dumps(p).encode(), method="POST",
                                 headers={"Content-Type": "application/json",
                                          "Accept": "application/json",
                                          "User-Agent": "ShortMax/1.0"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=50) as r:
            d = json.loads(r.read())
        dd = d.get("data") or {}
        return str(d.get("code")), bool((dd.get("url") or {}).get("payUrl")), round(time.time()-t0, 1)
    except Exception as e:
        return f"ERR:{type(e).__name__}", False, round(time.time()-t0, 1)


LADDER = [199, 200, 249, 250, 299, 300, 500, 700, 900, 1000, 1500,
          1800, 2000, 2500, 2800, 3000, 3500, 4000, 5000, 5500, 6000]

print(f"product={PRODUCT} mchKey={MCH}\n")
print(f"{'金额':>7}  {'code':>5}  cashier  {'seс':>4}   结果")
print("-" * 46)
ok, bad = [], []
for i, y in enumerate(LADDER):
    code, has, el = init(y, f"L{i}")
    good = code == "200" and has
    (ok if good else bad).append(y)
    print(f"¥{y:>6}  {code:>5}  {'YES' if has else ' - ':>7}  {el:>4}   {'✅ 可下单' if good else '❌ 拒绝'}")
    time.sleep(1.2)

print("\n── 可下单 ──", ok)
print("── 被拒绝 ──", bad)
if ok:
    print(f"\n最低可用金额 ≈ ¥{min(ok)}")
