"""Is the download link in download.html actually served?

download.html advertises /downloads/ShortMax-v1.0.3.apk but /downloads/ returned 403.
Check the file on disk, its permissions, the nginx location block, and the real
HTTP response for the exact URL the page links to.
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
    ("downloads 目录内容", "ls -la /var/www/shortmax/downloads/ 2>&1"),
    ("downloads 目录权限", "ls -ld /var/www/shortmax/downloads 2>&1"),
    ("www 根目录", "ls -la /var/www/shortmax/ 2>&1 | head -30"),
    ("nginx downloads 规则", "grep -n -A4 'downloads' /etc/nginx/sites-enabled/shortmax 2>&1"),
    ("直接请求 APK", "curl -s -o /dev/null -w 'HTTP %{http_code} size=%{size_download} type=%{content_type}\\n' http://127.0.0.1/downloads/ShortMax-v1.0.3.apk"),
    ("请求 /downloads/ 目录", "curl -s -o /dev/null -w 'HTTP %{http_code}\\n' http://127.0.0.1/downloads/"),
    ("download-qr.png", "curl -s -o /dev/null -w 'HTTP %{http_code} size=%{size_download}\\n' http://127.0.0.1/download-qr.png"),
    ("mobileconfig", "curl -s -o /dev/null -w 'HTTP %{http_code} size=%{size_download}\\n' http://127.0.0.1/shortmax.mobileconfig"),
]

for label, cmd in CMDS:
    print(f"═════ {label} ═════")
    o, e = run(cmd)
    print(o or "(no stdout)")
    if e:
        print(f"[stderr] {e}")
    print()

cli.close()
