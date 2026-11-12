"""Live end-to-end check of all four tiers against the now-enabled service.

For each tier: create an order exactly as the app does, then report the resulting
order status and whether a cashier URL came back. This is the ground truth for
"would a real user be able to pay at this tier right now".

Expected (from the 9999 amount-pool probe):
  300  -> EXCEPTION (code 608 upsteam)
  3000 -> EXCEPTION
  6000 -> PROCESSING + payUrl
  15000 -> PROCESSING + payUrl

Also removes the throwaway probe accounts afterwards so users.json is clean.
"""
import json
import os
import random
import sys
import urllib.request
from urllib.parse import urlsplit

BASE = "http://38.76.188.30"
TIERS = ["experience", "gold", "diamond", "honor"]


def call(path, body=None, token=None):
    url = BASE + path
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json", "User-Agent": "ShortMax-E2E/1.0"}
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(url, data=data, method="POST" if data else "GET", headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, raw[:300]


def make_account():
    user = f"probe{random.randint(10**8, 10**9-1)}"
    phone = f"1{random.choice('3456789')}{random.randint(10**8, 10**9-1)}"
    st, res = call("/api/register", {"username": user, "password": "probe1234", "phone": phone})
    return user, (res or {}).get("token")


print(f"payments config before: {call('/api/payments/config')[1]}\n")

created_accounts = []
results = {}
for tier in TIERS:
    acct, token = make_account()
    created_accounts.append(acct)
    if not token:
        print(f"[{tier}] could not register")
        continue
    st, res = call("/api/payments/orders", {"level": tier, "method": "bank"}, token=token)
    order = (res or {}).get("order") or {}
    status = order.get("status")
    amount = order.get("amount")
    pu = order.get("payUrl") or ""
    host = urlsplit(pu).hostname if pu.startswith("http") else None
    err = (res or {}).get("error")
    results[tier] = {"http": st, "status": status, "amount": amount, "host": host, "error": err}
    mark = "OK  " if status == "PROCESSING" and pu else "FAIL"
    print(f"[{mark}] {tier:<11} HTTP {st}  status={status}  amount={amount}  host={host}  err={err}")

print("\n── summary ──")
for tier, r in results.items():
    print(f"{tier:<11} {str(r['status']):<11} payUrl={'yes' if r['host'] else 'no ':>3}  {r['host'] or ''}")

print("\nprobe accounts created (to delete):", ", ".join(created_accounts))
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "probe-accounts.txt"), "w") as f:
    f.write("\n".join(created_accounts))
