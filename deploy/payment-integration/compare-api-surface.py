"""Compare API surface BEFORE vs NOW by diffing the deployed modules.

The server keeps a pre-change backup (payment_gateway.py.bak-20260928-180415) and
the v1.0.4-era frontend still exists locally. Extract the /api/ route strings from
each version and diff them, so the "how many interfaces, before vs after" answer is
evidence-based rather than recalled.
"""
import os
import re
import sys

import paramiko

HOST, USER, PORT = "38.76.188.30", "root", 22
PWD = os.environ["SHORTMAX_SSH_PASSWORD"]

cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=PORT, username=USER, password=PWD, timeout=25)


def run(cmd, timeout=60):
    _, out, err = cli.exec_command(cmd, timeout=timeout)
    return out.read().decode("utf-8", "replace"), err.read().decode("utf-8", "replace")


ROUTE = re.compile(r"/api/[a-zA-Z0-9/_.-]*")


def routes(text):
    out = set()
    for m in ROUTE.findall(text):
        m = m.rstrip("/.")
        if m and m != "/api":
            out.add(m)
    return out


print("═══ 服务器上的文件 ═══")
o, _ = run("ls -la /var/lib/shortmax/*.bak-* /var/lib/shortmax/payment_gateway.py 2>/dev/null")
print(o)

# current deployed module
o, _ = run("cat /var/lib/shortmax/payment_gateway.py")
now_gw = routes(o)

# pre-change backup of the same module
o, _ = run("cat /var/lib/shortmax/payment_gateway.py.bak-20260928-180415 2>/dev/null")
before_gw = routes(o)

print(f"\n支付模块路由数  改前 {len(before_gw)}  →  改后 {len(now_gw)}")
print("新增:", sorted(now_gw - before_gw) or "（无）")
print("移除:", sorted(before_gw - now_gw) or "（无）")

# whole-server: count distinct routes across all deployed modules
o, _ = run("cat /var/lib/shortmax/upload-server.py /var/lib/shortmax/payment_gateway.py "
           "/var/lib/shortmax/access_control.py /var/lib/shortmax/storage_guard.py 2>/dev/null")
all_now = routes(o)
print(f"\n服务端全部路由（当前）: {len(all_now)}")
for r in sorted(all_now):
    print("   ", r)

cli.close()
