"""Pre-change audit before pointing payments + downloads at 38.rqez.cn.

Things that MUST be checked first:
  1. nginx server_name -- if it is '_', any host header works. Adding a real
     domain is fine, but confirm nothing depends on the catch-all.
  2. Current payment publicOrigin -- used to build notifyUrl AND returnUrl.
     Changing it means the gateway will call the NEW host. If the gateway's IP
     whitelist is per-host it still works, but we must re-verify reachability.
  3. The notify location has an IP allowlist; confirm it is host-independent.
  4. Download page links -- enumerate what needs rewriting.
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
    ("nginx listen/server_name", "grep -nE 'listen|server_name|server {' /etc/nginx/sites-enabled/shortmax | head"),
    ("nginx 完整 conf", "grep -c '' /etc/nginx/sites-enabled/shortmax"),
    ("是否有其他 server 块", "grep -rn 'server_name' /etc/nginx/sites-enabled/ /etc/nginx/conf.d/ 2>&1"),
    ("当前支付配置", "cat /var/lib/shortmax/payment-config.json | python3 -c \"import json,sys;d=json.load(sys.stdin);d['secret']='***';print(json.dumps(d,ensure_ascii=False,indent=2))\""),
    ("nginx payments snippet", "cat /etc/nginx/snippets/shortmax-payments.conf"),
    ("download.html 里的链接", "grep -oE 'href=\"[^\"]+\"' /var/www/shortmax/download.html"),
    ("download.html 版本字样", "grep -oE '1\\.0\\.[0-9]' /var/www/shortmax/download.html | sort -u"),
    ("APK 文件", "ls -la /var/www/shortmax/downloads/"),
    ("mobileconfig 里的域名", "grep -oE 'https?://[a-zA-Z0-9./_-]+' /var/www/shortmax/shortmax.mobileconfig | sort -u | head"),
]

for label, cmd in CMDS:
    print(f"═════ {label} ═════")
    o, e = run(cmd)
    print(o or "(no stdout)")
    if e:
        print(f"[stderr] {e}")
    print()

cli.close()
