"""Hypothesis: the channel matches PRESET amount slots, not continuous ranges.

Observation: 2000 accepts but 2001 rejects. 3000 rejects but 3010 accepts.
That is not a range boundary -- a range would accept 2001 too. It looks like the
upstream only serves a fixed set of "denomination" slots, and our arbitrary
amounts only land on one by luck.

Test: take the amounts that succeeded and probe their neighbourhoods. If only
round numbers (or multiples of a unit) pass, it is a slot rule.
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
    p = {"mchOrderNo": f"SLOT{int(time.time()*1000)}{tag}", "product": PRODUCT,
         "amount": yuan * 100, "mchUserId": f"S{int(time.time()*1000)}{tag}", "notifyUrl": NOTIFY}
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


print("── A. 千位整数（可能的档位）──")
for y in (1000, 2000, 3000, 4000, 5000, 6000, 8000, 10000, 15000, 20000):
    print(f"  ¥{y:<6} {'✅' if init(y, f'K{y}') else '❌'}")
    time.sleep(1.1)

print("\n── B. 500 的倍数 ──")
for y in (1500, 2500, 3500, 4500, 5500):
    print(f"  ¥{y:<6} {'✅' if init(y, f'H{y}') else '❌'}")
    time.sleep(1.1)

print("\n── C. 同区间内小额扰动（若区间规则应全过）──")
for y in (1998, 1999, 2000, 2001, 2002, 2005):
    print(f"  ¥{y:<6} {'✅' if init(y, f'R{y}') else '❌'}")
    time.sleep(1.1)
