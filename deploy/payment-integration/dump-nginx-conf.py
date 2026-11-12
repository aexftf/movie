"""Dump the FULL nginx site config for shortmax, plus test nginx -T resolution.

We saw: 127.0.0.1 -> 503 (reached app), public IP -> 403 (blocked by nginx).
That asymmetry must be explained by the actual location blocks. Print the whole
file, and ask nginx itself which location a public POST would match.
"""
import os

import paramiko

HOST, USER, PORT = "38.76.188.30", "root", 22
PWD = os.environ["SHORTMAX_SSH_PASSWORD"]

cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=PORT, username=USER, password=PWD, timeout=25)

CMDS = [
    ("FULL shortmax nginx conf", "cat -n /etc/nginx/sites-enabled/shortmax"),
    ("nginx version", "nginx -v 2>&1"),
    ("any access/deny rules", "grep -rn -E 'deny|allow|internal|return 403' /etc/nginx/nginx.conf /etc/nginx/sites-enabled/ 2>&1"),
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
