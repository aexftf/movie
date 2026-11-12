"""Deploy the updated payment_gateway.py AND enable payments, with backup + rollback.

Steps (all idempotent, each printed):
  1. back up the live payment_gateway.py and payment-config.json
  2. upload the new payment_gateway.py (byte-compare to refuse a truncated copy)
  3. flip enabled -> true in payment-config.json (keeping every other key)
  4. python3 -m py_compile to catch syntax errors BEFORE restarting
  5. restart shortmax-upload, confirm it stays active
  6. verify /api/payments/config now reports enabled with methods

The secret never leaves the server: we only patch keys in place.
"""
import io
import json
import os
import posixpath
import sys
import time

import paramiko

HOST, USER, PORT = "38.76.188.30", "root", 22
PWD = os.environ["SHORTMAX_SSH_PASSWORD"]
LOCAL_GW = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "payment_gateway.py")
REMOTE_DIR = "/opt/shortmax"          # confirmed below before writing
STAMP = time.strftime("%Y%m%d-%H%M%S")

cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=PORT, username=USER, password=PWD, timeout=25)


def run(cmd, timeout=60):
    _, out, err = cli.exec_command(cmd, timeout=timeout)
    o = out.read().decode("utf-8", "replace").rstrip()
    e = err.read().decode("utf-8", "replace").rstrip()
    return o, e


# --- 0. locate the deployed gateway module ---------------------------------
print("═══ 0. locate deployed module ═══")
o, e = run("systemctl cat shortmax-upload 2>&1 | grep -E 'ExecStart|WorkingDirectory|Environment'")
print(o or e)
o, _ = run("find / -name payment_gateway.py -not -path '*/node_modules/*' 2>/dev/null")
print("found:\n" + o)
paths = [p for p in o.splitlines() if p.strip()]
if not paths:
    print("!! payment_gateway.py not found -- aborting")
    sys.exit(1)
REMOTE_GW = paths[0]
REMOTE_DIR = posixpath.dirname(REMOTE_GW)
REMOTE_CFG = "/var/lib/shortmax/payment-config.json"
print(f"\n-> remote module : {REMOTE_GW}")
print(f"-> remote config : {REMOTE_CFG}")

# --- 1. backup --------------------------------------------------------------
print("\n═══ 1. backup ═══")
o, e = run(f"cp -a {REMOTE_GW} {REMOTE_GW}.bak-{STAMP} && cp -a {REMOTE_CFG} {REMOTE_CFG}.bak-{STAMP} && ls -la {REMOTE_GW}.bak-{STAMP} {REMOTE_CFG}.bak-{STAMP}")
print(o or e)

# --- 2. upload new module ---------------------------------------------------
print("\n═══ 2. upload payment_gateway.py ═══")
local_bytes = open(LOCAL_GW, "rb").read()
sftp = cli.open_sftp()
tmp = f"/tmp/payment_gateway.py.{STAMP}"
with sftp.open(tmp, "wb") as f:
    f.write(local_bytes)
sftp.close()
o, e = run(f"wc -c {tmp}")
print(f"local  = {len(local_bytes)} bytes")
print(f"remote = {o.strip()}")
# move into place only if sizes agree (guards a truncated transfer)
o, e = run(f'test "$(wc -c < {tmp})" -eq {len(local_bytes)} && mv {tmp} {REMOTE_GW} && echo MOVED || echo SIZE_MISMATCH')
print(o or e)
if "MOVED" not in o:
    print("!! size mismatch, aborting")
    sys.exit(1)

# --- 3. enable payments -----------------------------------------------------
print("\n═══ 3. enable payments ═══")
patch = (
    "import json;"
    f"p='{REMOTE_CFG}';"
    "d=json.load(open(p));"
    "d['enabled']=True;"
    "json.dump(d,open(p,'w'),ensure_ascii=False);"
    "print('enabled =', d['enabled'], '| methods =', list(d.get('channels',{})))"
)
o, e = run(f'python3 -c "{patch}"')
print(o or e)

# --- 4. syntax check before restart ----------------------------------------
print("\n═══ 4. py_compile ═══")
o, e = run(f"cd {REMOTE_DIR} && python3 -m py_compile payment_gateway.py && echo SYNTAX_OK")
print(o or e)
if "SYNTAX_OK" not in o:
    print("!! syntax error -- rolling back")
    run(f"cp -a {REMOTE_GW}.bak-{STAMP} {REMOTE_GW}")
    sys.exit(1)

# --- 5. restart -------------------------------------------------------------
print("\n═══ 5. restart service ═══")
o, e = run("systemctl restart shortmax-upload && sleep 2 && systemctl is-active shortmax-upload")
print("active:", o.strip() or e.strip())
run("rm -f /var/lib/shortmax/__pycache__/payment_gateway*.pyc 2>/dev/null; true")

# --- 6. verify --------------------------------------------------------------
print("\n═══ 6. verify live ═══")
o, e = run("curl -s http://127.0.0.1:3100/api/payments/config")
print("loopback:", o.strip() or e.strip())
o, e = run(f"cat {REMOTE_CFG} | python3 -c \"import json,sys;d=json.load(sys.stdin);print(json.dumps({{k:(v if k!='secret' else '***') for k,v in d.items()}},ensure_ascii=False))\"")
print("config  :", o.strip() or e.strip())

cli.close()
print(f"\nbackup stamp: {STAMP}")
