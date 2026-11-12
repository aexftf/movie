"""Replicate the exact in-process call chain to surface the swallowed exception.

The API answers {"enabled": false} while `import payment_gateway; config()`
returns True. The only branch that yields False is the `except PaymentError`
inside install()'s handler wrapper. So run the REAL handler closure here, in the
same interpreter/cwd as the service, and print whatever exception it swallows.
"""
import os

import paramiko

HOST, USER, PORT = "38.76.188.30", "root", 22
PWD = os.environ["SHORTMAX_SSH_PASSWORD"]

cli = paramiko.SSHClient()
cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
cli.connect(HOST, port=PORT, username=USER, password=PWD, timeout=25)

script = r'''
import sys, os, json, traceback
sys.path.insert(0, "/var/lib/shortmax")
os.chdir("/var/lib/shortmax")

import payment_gateway as pg

# 1) raw module config
try:
    c = pg.config()
    print("config()       -> enabled =", c["enabled"], "| channels =", c["channels"])
except Exception as e:
    print("config() RAISED:", type(e).__name__, e)
    traceback.print_exc()

# 2) reproduce install()'s own try/except body verbatim
try:
    settings = pg.config()
    payload = {"enabled": True, "methods": list(settings["channels"]),
               "methodLabels": {k: str(v)[:30] for k, v in settings.get("methodLabels", {}).items()
                                if k in settings["channels"]}}
    print("handler payload ->", payload)
except pg.PaymentError as e:
    print("handler caught PaymentError:", e, "| status =", e.status)
except Exception as e:
    print("handler caught OTHER:", type(e).__name__, e)
    traceback.print_exc()

# 3) is the module the same file the service loaded?
print("module file    ->", pg.__file__)
print("has GatewayRejected ->", hasattr(pg, "GatewayRejected"))
print("cwd            ->", os.getcwd())
print("env SHORTMAX_PAYMENT_CONFIG ->", os.environ.get("SHORTMAX_PAYMENT_CONFIG"))
'''

sftp = cli.open_sftp()
with sftp.open("/tmp/repro_config.py", "w") as f:
    f.write(script)
sftp.close()

_, out, err = cli.exec_command("cd /var/lib/shortmax && python3 /tmp/repro_config.py 2>&1", timeout=60)
print(out.read().decode("utf-8", "replace"))
e = err.read().decode("utf-8", "replace").rstrip()
if e:
    print("[stderr]", e)

cli.close()
