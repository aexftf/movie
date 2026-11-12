"""Diagnose WHY nginx returns 403 for the notify callback -- read-only.

Collects: nginx server blocks, location rules for /api, access logs for the probe,
and a direct loopback call that BYPASSES nginx (straight to the python service on
3100). Comparing the two tells us whether the app handles /api/payments/notify at
all, and whether nginx is the only blocker.
"""
import os
import sys

import paramiko

HOST, USER, PORT = "38.76.188.30", "root", 22
PWD = os.environ["SHORTMAX_SSH_PASSWORD"]

cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=PORT, username=USER, password=PWD, timeout=25)

CMDS = [
    ("nginx sites", "ls -la /etc/nginx/sites-enabled/ /etc/nginx/conf.d/ 2>&1"),
    ("/api rules", "grep -rn -A6 'location.*/api' /etc/nginx/sites-enabled/ /etc/nginx/conf.d/ 2>&1 | head -60"),
    ("server_name/root", "grep -rn -E 'server_name|listen |root |deny |allow ' /etc/nginx/sites-enabled/ /etc/nginx/conf.d/ 2>&1 | head -50"),
    ("LOOPBACK bypass nginx (3100)",
     "curl -s -o /dev/null -w 'HTTP %{http_code}\\n' -X POST http://127.0.0.1:3100/api/payments/notify "
     "-H 'Content-Type: application/json' -d '{\"mchOrderNo\":\"X\",\"sign\":\"00\"}' 2>&1"),
    ("LOOPBACK via nginx (80)",
     "curl -s -o /dev/null -w 'HTTP %{http_code}\\n' -X POST http://127.0.0.1/api/payments/notify "
     "-H 'Content-Type: application/json' -d '{\"mchOrderNo\":\"X\",\"sign\":\"00\"}' 2>&1"),
    ("service", "systemctl is-active shortmax-upload 2>&1; ss -ltnp 2>/dev/null | grep -E ':(80|443|3100)' "),
    ("recent 403 log", "tail -20 /var/log/nginx/access.log 2>&1"),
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
