"""Complete the acceptance map for product 9999.

Confirmed so far:
  <100 / >20000  -> code=610 (out of declared range)
  100..1000      -> 608  reject
  1400..2000     -> 200  ACCEPT
  2010..2100     -> 608  reject
  3200..3600     -> 200  ACCEPT

Missing: where does the first band start (1000-1400)? where does the second
band end (3600-20000)? Fill those edges so the map is complete and usable.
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
    p = {"mchOrderNo": f"MAP{int(time.time()*1000)}{tag}", "product": PRODUCT,
         "amount": yuan * 100, "mchUserId": f"M{int(time.time()*1000)}{tag}", "notifyUrl": NOTIFY}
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
        return str(d.get("code")) == "200" and bool((dd.get("url") or {}).get("payUrl"))
    except Exception:
        return False


print("── 第一区间下边界（1000-1400）──")
for y in (1050, 1100, 1150, 1200, 1250, 1300, 1350, 1390):
    print(f"  ¥{y:<7} {'✅' if init(y, f'A{y}') else '❌'}")
    time.sleep(1.1)

print("\n── 第二区间上边界（3700-20000）──")
for y in (3700, 4000, 5000, 6000, 8000, 10000, 12000, 15000, 18000, 20000):
    print(f"  ¥{y:<7} {'✅' if init(y, f'B{y}') else '❌'}")
    time.sleep(1.1)

print("\n── 间隔区复测（2200-3200）──")
for y in (2200, 2400, 2600, 2900, 3000, 3100):
    print(f"  ¥{y:<7} {'✅' if init(y, f'C{y}') else '❌'}")
    time.sleep(1.1)
