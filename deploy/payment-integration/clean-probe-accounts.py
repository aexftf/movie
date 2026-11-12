"""Remove the throwaway probe accounts created during verification.

Deletes only usernames listed in probe-accounts.txt (plus any stray 'probe' user
we registered), and their orders/tokens. Refuses to touch non-probe accounts.
Backs up users.json first.
"""
import json
import os
import time

import paramiko

HOST, USER, PORT = "38.76.188.30", "root", 22
PWD = os.environ["SHORTMAX_SSH_PASSWORD"]
USERS = "/var/lib/shortmax/users.json"
STAMP = time.strftime("%Y%m%d-%H%M%S")

here = os.path.dirname(os.path.abspath(__file__))
try:
    extra = [l.strip() for l in open(os.path.join(here, "probe-accounts.txt")) if l.strip()]
except OSError:
    extra = []

cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=PORT, username=USER, password=PWD, timeout=25)


def run(cmd, timeout=60):
    _, out, err = cli.exec_command(cmd, timeout=timeout)
    return out.read().decode("utf-8", "replace").rstrip(), err.read().decode("utf-8", "replace").rstrip()


print("═══ backup users.json ═══")
o, e = run(f"cp -a {USERS} {USERS}.bak-probeclean-{STAMP} && ls -la {USERS}.bak-probeclean-{STAMP}")
print(o or e)

script = f'''
import json, time
p = "{USERS}"
extra = {json.dumps(extra)}
d = json.load(open(p))
users = d.get("users", [])
# A probe account is one we created: username starts with 'probe' followed by digits.
def is_probe(u):
    n = str(u.get("username") or "")
    return (n.startswith("probe") and n[5:].isdigit()) or n in extra

victims = [u for u in users if is_probe(u)]
ids = {{u["id"] for u in victims}}
names = [u.get("username") for u in victims]

d["users"] = [u for u in users if u["id"] not in ids]
d["tokens"] = {{t: uid for t, uid in d.get("tokens", {{}}).items() if uid not in ids}}
orders = d.get("paymentOrders", {{}})
before = len(orders)
d["paymentOrders"] = {{k: v for k, v in orders.items() if v.get("userId") not in ids}}
print("removed users:", names)
print("removed orders:", before - len(d["paymentOrders"]))
print("remaining users:", len(d["users"]))
json.dump(d, open(p, "w"), ensure_ascii=False)
'''
sftp = cli.open_sftp()
with sftp.open("/tmp/clean_probes.py", "w") as f:
    f.write(script)
sftp.close()

print("\n═══ delete probe accounts ═══")
o, e = run("python3 /tmp/clean_probes.py 2>&1")
print(o or e)

print("\n═══ fix ownership (script ran as root) ═══")
o, e = run(f"chown www-data:www-data {USERS} && chmod 600 {USERS} && ls -la {USERS}")
print(o or e)

print("\n═══ restart + verify service healthy ═══")
o, e = run("systemctl restart shortmax-upload && sleep 3 && systemctl is-active shortmax-upload")
print("active:", o.strip() or e.strip())
o, e = run("curl -s http://127.0.0.1:3100/api/payments/config")
print("payments config:", o.strip() or e.strip())

cli.close()
