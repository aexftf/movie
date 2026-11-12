"""Nail it: what config file is the RUNNING process actually reading?

Bypass all inference -- inspect the live process directly:
  - its full environment (EnvironmentFile values included)
  - its open file descriptors pointing at a payment-config
  - run the module's own config() INSIDE that process's cwd/pythonpath
  - strace-free check: readlink /proc/<pid>/cwd and /proc/<pid>/environ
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
    ("unit file (raw)", "cat /etc/systemd/system/shortmax-upload.service"),
    ("proc cwd", "readlink -f /proc/36904/cwd"),
    ("proc environ", "tr '\\0' '\\n' < /proc/36904/environ | sort"),
    ("open fds -> config", "ls -l /proc/36904/fd 2>/dev/null | grep -i -E 'config|json' || echo 'none open'"),
    ("all payment-config files", "find / -name 'payment-config*.json' 2>/dev/null | head -20"),
    ("their contents (enabled)", "for f in $(find / -name 'payment-config*.json' -not -name '*.bak*' 2>/dev/null | head -10); do echo \"$f -> $(python3 -c \"import json,sys;print(json.load(open('$f')).get('enabled'))\" 2>/dev/null)\"; done"),
    ("module config() in-service-cwd",
     "cd /var/lib/shortmax && env -i PATH=/usr/bin:/bin python3 -c \"import sys;sys.path.insert(0,'/var/lib/shortmax');import payment_gateway as p;print('enabled =', p.config()['enabled'])\" 2>&1"),
    ("simulate install() lookup", "cd /var/lib/shortmax && python3 -c \"from payment_gateway import install;print('install imported ok')\" 2>&1"),
]

for label, cmd in CMDS:
    print(f"═════ {label} ═════")
    o, e = run(cmd)
    print(o or "(no stdout)")
    if e:
        print(f"[stderr] {e}")
    print()

cli.close()
