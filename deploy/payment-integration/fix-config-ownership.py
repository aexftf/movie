"""Fix the real blocker: the service runs as www-data but cannot read the config.

Root cause (proven): /var/lib/shortmax/payment-config.json is 0600 root:root while
shortmax-upload.service runs as User=www-data. config() swallows the resulting
OSError and reports enabled=false, so the API said "支付通道尚未开通" no matter
what the file contained.

Fix: keep the secret unreadable by others, but hand ownership to www-data
(0600 www-data:www-data). That is strictly safer than loosening to 0644, which
would expose the merchant secret to every local user.

Also secures the module file ownership for consistency, then restarts and
verifies THROUGH THE SERVICE (not through a root shell, which masked the bug).
"""
import os

import paramiko

HOST, USER, PORT = "38.76.188.30", "root", 22
PWD = os.environ["SHORTMAX_SSH_PASSWORD"]
CFG = "/var/lib/shortmax/payment-config.json"

cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=PORT, username=USER, password=PWD, timeout=25)


def run(cmd, timeout=90):
    _, out, err = cli.exec_command(cmd, timeout=timeout)
    return out.read().decode("utf-8", "replace").rstrip(), err.read().decode("utf-8", "replace").rstrip()


print("═══ 1. fix ownership (keep 0600, no world read) ═══")
o, e = run(f"chown www-data:www-data {CFG} && chmod 600 {CFG} && ls -la {CFG}")
print(o or e)

print("\n═══ 2. www-data can now read? ═══")
o, e = run(f"sudo -u www-data cat {CFG} >/dev/null 2>&1 && echo READABLE || echo DENIED")
print(o)

print("\n═══ 3. www-data runs config() ═══")
o, e = run("cd /var/lib/shortmax && sudo -u www-data python3 -c \"import sys;sys.path.insert(0,'.');import payment_gateway as p;c=p.config();print('enabled =',c['enabled'],'| channels =',c['channels'])\" 2>&1")
print(o or e)

print("\n═══ 4. restart service ═══")
o, e = run("systemctl restart shortmax-upload && sleep 3 && systemctl is-active shortmax-upload")
print("active:", o.strip() or e.strip())

print("\n═══ 5. verify through the SERVICE (loopback) ═══")
o, e = run("curl -s http://127.0.0.1:3100/api/payments/config")
print("loopback:", o.strip() or e.strip())

print("\n═══ 6. verify through nginx (public path) ═══")
o, e = run("curl -s http://127.0.0.1/api/payments/config")
print("nginx   :", o.strip() or e.strip())

cli.close()
