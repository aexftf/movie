"""Final edge confirmation for the two production tiers that fail.

Key cut points still fuzzy:
  band1 lower edge: between 1000(reject) and 1050(accept)
  band2 lower edge: between 3000(reject) and 3100(accept)
  band1 upper edge: between 2000(accept) and 2010(reject)

Also re-test 300 and 3000 several times, since those are the two numbers the
user actually cares about, and confirm they are firmly outside.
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
    p = {"mchOrderNo": f"FIN{int(time.time()*1000)}{tag}", "product": PRODUCT,
         "amount": yuan * 100, "mchUserId": f"F{int(time.time()*1000)}{tag}", "notifyUrl": NOTIFY}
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


print("── 区间1下边界 1000→1050 ──")
for y in (1000, 1001, 1010, 1020, 1030, 1040, 1050):
    print(f"  ¥{y:<6} {'✅' if init(y, f'a{y}') else '❌'}")
    time.sleep(1.1)

print("\n── 区间2下边界 3000→3100 ──")
for y in (3000, 3010, 3020, 3040, 3060, 3080, 3100):
    print(f"  ¥{y:<6} {'✅' if init(y, f'b{y}') else '❌'}")
    time.sleep(1.1)

print("\n── 区间1上边界 2000→2010 ──")
for y in (2000, 2001, 2005, 2008, 2010):
    print(f"  ¥{y:<6} {'✅' if init(y, f'c{y}') else '❌'}")
    time.sleep(1.1)

print("\n── 用户关心的两个数，各测 3 次确认稳定拒绝 ──")
for y in (300, 3000):
    r = []
    for i in range(3):
        r.append("✅" if init(y, f"d{y}n{i}") else "❌")
        time.sleep(1.1)
    print(f"  ¥{y:<6} {' '.join(r)}")
