"""Why does the API still say enabled=false after flipping the config file?

Checks, in order of likelihood:
  a) stale __pycache__ shadowing the new module
  b) the server imports payment_gateway from a DIFFERENT path (sys.path order)
  c) the process did not actually restart (start time / pid)
  d) SHORTMAX_PAYMENT_CONFIG env var points somewhere else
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
    ("process start time", "ps -o pid,lstart,cmd -p $(systemctl show -p MainPID --value shortmax-upload) 2>&1"),
    ("env of service", "systemctl show shortmax-upload -p Environment 2>&1; tr '\\0' '\\n' < /proc/$(systemctl show -p MainPID --value shortmax-upload)/environ 2>/dev/null | grep -i shortmax"),
    ("pycache", "ls -la /var/lib/shortmax/__pycache__/ 2>&1 | head"),
    ("which module wins", "cd /var/lib/shortmax && python3 -c \"import sys;sys.path.insert(0,'.');import payment_gateway as p;print('loaded from', p.__file__);print('has GatewayRejected:', hasattr(p,'GatewayRejected'))\" 2>&1"),
    ("read config via module", "cd /var/lib/shortmax && python3 -c \"import sys;sys.path.insert(0,'.');import payment_gateway as p;c=p.config();print('module sees enabled =', c['enabled'], c['channels'])\" 2>&1"),
    ("raw file", "cat /var/lib/shortmax/payment-config.json | head -c 200; echo"),
    ("imports in server", "grep -n 'payment_gateway\\|import ' /var/lib/shortmax/upload-server.py | head -25"),
    ("journal tail", "journalctl -u shortmax-upload -n 25 --no-pager 2>&1 | tail -25"),
]

for label, cmd in CMDS:
    print(f"═════ {label} ═════")
    o, e = run(cmd)
    print(o or "(no stdout)")
    if e:
        print(f"[stderr] {e}")
    print()

cli.close()
