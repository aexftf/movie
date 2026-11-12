"""Confirm the permission theory: www-data cannot read the 0600 root config.

config() swallows OSError and returns {} -> install() reports enabled=false.
That perfectly explains: root-run probes read enabled=true, the service (User=
www-data) reports false. Prove it by reading the file AS www-data.
"""
import os

import paramiko

HOST, USER, PORT = "38.76.188.30", "root", 22
PWD = os.environ["SHORTMAX_SSH_PASSWORD"]

cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=PORT, username=USER, password=PWD, timeout=25)


def run(cmd, timeout=60):
    _, out, err = cli.exec_command(cmd, timeout=timeout)
    return out.read().decode("utf-8", "replace").rstrip(), err.read().decode("utf-8", "replace").rstrip()


CMDS = [
    ("file perms", "ls -la /var/lib/shortmax/payment-config.json /var/lib/shortmax/payment_gateway.py"),
    ("can www-data read config?", "sudo -u www-data cat /var/lib/shortmax/payment-config.json >/dev/null 2>&1 && echo READABLE || echo DENIED"),
    ("www-data runs config()", "cd /var/lib/shortmax && sudo -u www-data python3 -c \"import sys;sys.path.insert(0,'.');import payment_gateway as p;print('enabled =', p.config()['enabled'])\" 2>&1"),
    ("www-data raw open", "cd /var/lib/shortmax && sudo -u www-data python3 -c \"import os; print(os.access('/var/lib/shortmax/payment-config.json', os.R_OK))\" 2>&1"),
    ("dir perms", "ls -ld /var/lib/shortmax"),
    ("what did the OLD config look like", "ls -la /var/lib/shortmax/payment-config.json.bak-* 2>/dev/null | tail -5"),
]

for label, cmd in CMDS:
    print(f"═════ {label} ═════")
    o, e = run(cmd)
    print(o or "(no stdout)")
    if e:
        print(f"[stderr] {e}")
    print()

cli.close()
