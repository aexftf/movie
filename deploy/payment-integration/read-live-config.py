"""Read the REAL live payment config from the server via SSH (read-only).

We have a local copy (payment-config.130.live.json) but it points at a cpolar
tunnel origin, which would be stale. Need ground truth before touching anything.
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import paramiko  # noqa: E402  (may not exist; fall back to ssh via subprocess)

HOST, USER, PORT = "38.76.188.30", "root", 22
PWD = os.environ.get("SHORTMAX_SSH_PASSWORD", "")

if not PWD:
    print("NO_PASSWORD"); sys.exit(1)

cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=PORT, username=USER, password=PWD, timeout=25)

for label, cmd in [
    ("config-file", "cat /var/lib/shortmax/payment-config.json 2>&1 | head -60"),
    ("perm", "ls -la /var/lib/shortmax/payment-config.json 2>&1"),
    ("api", "curl -s http://127.0.0.1:3100/api/payments/config 2>&1"),
]:
    print(f"───── {label} ─────")
    _, out, err = cli.exec_command(cmd, timeout=30)
    print(out.read().decode("utf-8", "replace").rstrip())
    e = err.read().decode("utf-8", "replace").rstrip()
    if e:
        print(f"[stderr] {e}")
    print()

cli.close()
