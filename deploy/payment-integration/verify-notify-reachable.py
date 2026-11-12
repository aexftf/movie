"""Verify the notify callback endpoint is reachable from OUTSIDE (public internet).

The gateway will POST to {publicOrigin}/api/payments/notify. If that URL is not
reachable from the public internet, a real payment will never activate membership
-- the user pays and stays a normal member. This checks reachability + method
semantics without needing any secret.
"""
import json
import urllib.request

ORIGIN = "http://38.76.188.30"
NOTIFY = ORIGIN + "/api/payments/notify"

print(f"target: {NOTIFY}\n")

# 1. Reachability + how it rejects an unsigned body (must be 403, not 404/502).
body = json.dumps({"mchOrderNo": "PROBE_NONEXISTENT", "sign": "0" * 32}).encode()
req = urllib.request.Request(NOTIFY, data=body, method="POST",
                             headers={"Content-Type": "application/json",
                                      "User-Agent": "ShortMax-Probe/1.0"})
try:
    with urllib.request.urlopen(req, timeout=20) as r:
        print(f"POST unsigned -> HTTP {r.status} body={r.read()[:200]!r}")
except urllib.error.HTTPError as e:
    print(f"POST unsigned -> HTTP {e.code} body={e.read().decode('utf-8','replace')[:300]!r}")
except Exception as e:
    print(f"POST unsigned -> {type(e).__name__}: {e}")

# 2. Is the plain-HTTP origin also reachable over HTTPS? (gateway may insist on https)
https = "https://38.76.188.30/api/payments/notify"
req2 = urllib.request.Request(https, data=body, method="POST",
                              headers={"Content-Type": "application/json",
                                       "User-Agent": "ShortMax-Probe/1.0"})
try:
    with urllib.request.urlopen(req2, timeout=20) as r:
        print(f"HTTPS probe   -> HTTP {r.status}")
except urllib.error.HTTPError as e:
    print(f"HTTPS probe   -> HTTP {e.code} (endpoint alive over TLS)")
except Exception as e:
    print(f"HTTPS probe   -> {type(e).__name__}: {e}  (no TLS listener?)")
