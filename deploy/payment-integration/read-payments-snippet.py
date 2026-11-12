"""Read the payments nginx snippet -- and test what a PUBLIC request actually matches.

The site config includes /etc/nginx/snippets/shortmax-payments.conf but public
POSTs to /api/payments/notify return 403 while loopback returns 503. That means
the snippet's rules are not matching for external traffic (or match differently
depending on Host / client IP). Dump it with line numbers and check for
geo/map/if conditions keyed on client address.
"""
import os

import paramiko

HOST, USER, PORT = "38.76.188.30", "root", 22
PWD = os.environ["SHORTMAX_SSH_PASSWORD"]

cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=PORT, username=USER, password=PWD, timeout=25)

CMDS = [
    ("snippet exists?", "ls -la /etc/nginx/snippets/ 2>&1"),
    ("snippet content", "cat -n /etc/nginx/snippets/shortmax-payments.conf 2>&1"),
    ("main nginx.conf includes", "grep -n 'include' /etc/nginx/nginx.conf 2>&1"),
    ("any geo/map directives", "grep -rn -E '^\\s*(geo|map)\\b' /etc/nginx/ 2>&1 | head -20"),
]

for label, cmd in CMDS:
    print(f"═════ {label} ═════")
    _, out, err = cli.exec_command(cmd, timeout=30)
    print(out.read().decode("utf-8", "replace").rstrip())
    e = err.read().decode("utf-8", "replace").rstrip()
    if e:
        print(f"[stderr] {e}")
    print()

cli.close()
