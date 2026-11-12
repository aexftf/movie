"""End-to-end proof that a REAL production order works through the LIVE server.

Creates the order via the public API (exactly as the app does), then:
  - reports the payUrl host (cashier domain),
  - queries the order back to confirm state,
  - prints what a user would actually experience.
This does not enable payments; it only exercises one tier to show the current
behaviour and capture the cashier URL for the whitelist evidence trail.

Usage: set SHORTMAX_TOKEN (a logged-in user's token) or it will register a temp user.
"""
import json
import os
import sys
import urllib.request

BASE = "http://38.76.188.30"
TIER = sys.argv[1] if len(sys.argv) > 1 else "diamond"   # 6000 -- known good


def call(path, body=None, token=None, method=None):
    url = BASE + path
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json", "User-Agent": "ShortMax-E2E/1.0"}
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(url, data=data, method=method or ("POST" if data else "GET"),
                                 headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, raw[:300]


# 1. payments config as seen by a client
print("1) GET /api/payments/config")
print("   ", call("/api/payments/config"))

# 2. register a throwaway account (cheap, isolated)
import random
# /api/register requires phone to match ^1\d{10}$ (11 digits) and username 2-30 chars.
# NOTE: this writes a throwaway account into the LIVE users.json; the script
# prints the account name so it can be removed afterwards.
user = f"probe{random.randint(10**8, 10**9-1)}"
phone = f"1{random.choice('3456789')}{random.randint(10**8, 10**9-1)}"
print(f"\n2) register username={user} phone={phone}")
st, res = call("/api/register", {"username": user, "password": "probe1234", "phone": phone})
print("   ", st, json.dumps(res, ensure_ascii=False)[:200])
token = (res or {}).get("token") if isinstance(res, dict) else None
if not token:
    print("   !! no token -- cannot continue; printing raw above")
    sys.exit(1)

# 3. create an order for the chosen tier via the real API
print(f"\n3) POST /api/payments/orders  level={TIER}")
st, res = call("/api/payments/orders", {"level": TIER, "method": "bank"}, token=token)
print("   ", st, json.dumps(res, ensure_ascii=False)[:500])
order = (res or {}).get("order") or {}
oid = order.get("id")

# 4. query it back
if oid:
    print(f"\n4) GET /api/payments/order?id={oid}")
    st, res = call(f"/api/payments/order?id={oid}", token=token)
    print("   ", st, json.dumps(res, ensure_ascii=False)[:500])
    pu = (order.get("payUrl") or "")
    if pu:
        from urllib.parse import urlsplit
        print(f"\n5) cashier host = {urlsplit(pu).hostname}   path = {urlsplit(pu).path}")
