"""Is there a STALE process still bound to 3100 (or shadowing it)?

The service restart looked clean, but /api/payments/config kept answering
enabled=false while the module reads the file as enabled=true. That smells like
two processes: one serving, one holding the old code. Enumerate listeners and
diff their start times, then query each PID's actual behaviour.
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
    ("all listeners :3100", "ss -ltnp 2>/dev/null | grep 3100 || echo NONE"),
    ("all python3 procs", "ps -eo pid,lstart,etime,cmd | grep -E 'python3.*(upload-server|shortmax)' | grep -v grep"),
    ("service MainPID", "systemctl show -p MainPID --value shortmax-upload"),
    ("service state", "systemctl status shortmax-upload --no-pager 2>&1 | head -8"),
    ("loopback now", "curl -s http://127.0.0.1:3100/api/payments/config; echo"),
    ("loopback retry", "sleep 1; curl -s http://127.0.0.1:3100/api/payments/config; echo"),
    ("journal since restart", "journalctl -u shortmax-upload --since '2 min ago' --no-pager 2>&1 | tail -20"),
]

for label, cmd in CMDS:
    print(f"═════ {label} ═════")
    o, e = run(cmd)
    print(o or "(no stdout)")
    if e:
        print(f"[stderr] {e}")
    print()

cli.close()
