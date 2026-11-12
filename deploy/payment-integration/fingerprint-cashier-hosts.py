"""Collect cashier-host evidence for the whitelist: resolve + fingerprint each host.

We just observed yh0pn.easycashier.top, a THIRD .top suffix not in the app
whitelist. Gather DNS + TLS + response-header facts so the whitelist entry can
be justified by evidence rather than a guess, and re-scan the whole order table
for any other suffix we might have missed.
"""
import json
import os
import socket
import ssl
import urllib.request

HOSTS = [
    "yh0pn.easycashier.top",
    "yh0pn.easycheckout.top",
    "iz8nx.easycheckout.top",
    "yh0pn.onepaycheckout.top",
    "r888.rain82.cn",
]

print("═══ DNS + TLS fingerprint ═══")
for h in HOSTS:
    try:
        ip = socket.gethostbyname(h)
    except Exception as e:
        print(f"{h:<26} DNS FAIL {type(e).__name__}")
        continue
    tls = ""
    try:
        ctx = ssl.create_default_context()
        with socket.create_connection((h, 443), timeout=15) as s:
            with ctx.wrap_socket(s, server_hostname=h) as ss:
                tls = ss.version() or ""
    except Exception as e:
        tls = f"TLS {type(e).__name__}"
    print(f"{h:<26} -> {ip:<16} {tls}")

print("\n═══ HTTP fingerprint (response headers, no token needed) ═══")
for h in HOSTS:
    for path in ("/", "/pay/l/x"):
        try:
            req = urllib.request.Request(f"https://{h}{path}", method="GET",
                                         headers={"User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36"})
            with urllib.request.urlopen(req, timeout=20) as r:
                hdrs = {k: v for k, v in r.headers.items() if k.lower() in
                        ("server", "cf-ray", "x-powered-by", "content-type", "location", "via")}
                print(f"{h}{path} -> {r.status} {hdrs}")
        except urllib.error.HTTPError as e:
            hdrs = {k: v for k, v in e.headers.items() if k.lower() in
                    ("server", "cf-ray", "x-powered-by", "content-type", "location")}
            print(f"{h}{path} -> {e.code} {hdrs}")
        except Exception as e:
            print(f"{h}{path} -> {type(e).__name__}: {str(e)[:60]}")

cli = None
print("\n═══ scan ALL recorded orders for distinct cashier hosts ═══")
try:
    import paramiko
    HOST, USER, PORT = "38.76.188.30", "root", 22
    PWD = os.environ["SHORTMAX_SSH_PASSWORD"]
    cli = paramiko.SSHClient()
    cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    cli.connect(HOST, port=PORT, username=USER, password=PWD, timeout=25)
    script = r'''
import json, collections
from urllib.parse import urlsplit
d = json.load(open("/var/lib/shortmax/users.json"))
c = collections.Counter()
detail = collections.defaultdict(int)
for o in d.get("paymentOrders", {}).values():
    u = o.get("payUrl")
    if u:
        h = urlsplit(u).netloc
        c[h] += 1
        detail[urlsplit(u).path.rsplit("/",1)[0]] += 1
print("hosts:", dict(c))
print("path prefixes:", dict(detail))
print("total orders:", len(d.get("paymentOrders", {})))
'''
    sftp = cli.open_sftp()
    with sftp.open("/tmp/scan_hosts.py", "w") as f:
        f.write(script)
    sftp.close()
    _, out, err = cli.exec_command("python3 /tmp/scan_hosts.py 2>&1", timeout=60)
    print(out.read().decode("utf-8", "replace").rstrip())
    e = err.read().decode("utf-8", "replace").rstrip()
    if e:
        print("[stderr]", e)
except Exception as exc:
    print("ssh scan skipped:", exc)
finally:
    if cli:
        cli.close()
