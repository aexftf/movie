"""Deploy a payment-disabled release with drift checks and program-only rollback."""
import hashlib
import json
import os
from pathlib import Path
import py_compile
import shutil
import subprocess
import sys
import tarfile
import time
from urllib.request import urlopen

stage = Path(sys.argv[1]).resolve()
if stage.parent != Path('/var/lib/shortmax') or not stage.name.startswith('payment-release.'):
    raise SystemExit('Invalid release directory')
base = Path('/var/lib/shortmax')
web = Path('/var/www/shortmax')
nginx = Path('/etc/nginx/sites-enabled/shortmax')
snippet = Path('/etc/nginx/snippets/shortmax-payments.conf')
baseline = json.loads((stage / 'baseline.json').read_text())
for name, expected in baseline.items():
    if hashlib.sha256((base / name).read_bytes()).hexdigest() != expected:
        raise SystemExit('Server code changed since preflight: ' + name)
for name in ('upload-server.py', 'access_control.py', 'payment_gateway.py', 'storage_guard.py'):
    py_compile.compile(str(stage / name), doraise=True)
settings = json.loads((stage / 'payment-config.json').read_text())
if settings['enabled'] or settings['secret'] or settings['mchKey'] != '130':
    raise SystemExit('This publisher only stages the disabled merchant 130 configuration')
if (base / 'payment-config.json').exists():
    raise SystemExit('Existing payment configuration must be reviewed before replacing')

static = stage / 'static'
static.mkdir()
with tarfile.open(stage / 'h5.tar.gz') as archive:
    for item in archive.getmembers():
        parts = Path(item.name).parts
        if not parts or parts[0] not in ('assets', 'index.html') or '..' in parts or item.issym() or item.islnk():
            raise SystemExit('Unexpected archive path')
    archive.extractall(static)

backup = stage / 'backup'
backup.mkdir(mode=0o700)
targets = [(base / n, stage / n) for n in ('upload-server.py','access_control.py','payment_gateway.py','storage_guard.py')]
targets += [(base / 'payment-config.json', stage / 'payment-config.json'), (snippet, stage / 'shortmax-payments.nginx.conf')]
include = '    include /etc/nginx/snippets/shortmax-payments.conf;\n'
old_nginx = nginx.read_text()
new_nginx = old_nginx if include in old_nginx else old_nginx.replace('server {\n', 'server {\n' + include, 1)
if new_nginx == old_nginx and include not in old_nginx:
    raise SystemExit('Nginx server block not found')
(stage / 'nginx.conf').write_text(new_nginx)
targets += [(nginx, stage / 'nginx.conf'), (web / 'index.html', static / 'index.html')]
originals = []
for index, (target, _) in enumerate(targets):
    saved = backup / str(index)
    exists = target.exists()
    if exists:
        shutil.copy2(target, saved)
    originals.append((target, saved, exists))
# Keep a recovery snapshot, but never automatically restore live financial data.
shutil.copy2(base / 'users.json', backup / 'users.json')
(backup / 'targets.json').write_text(json.dumps([{'target':str(t), 'backup':str(s), 'existed':e} for t,s,e in originals]))

def replace(source, target):
    temporary = target.with_name(target.name + '.payment-new')
    shutil.copy2(source, temporary)
    os.replace(temporary, target)

try:
    # Retain old hashed assets for browsers using the previous cached index.
    shutil.copytree(static / 'assets', web / 'assets', dirs_exist_ok=True)
    for target, source in targets:
        replace(source, target)
    os.chmod(base / 'payment-config.json', 0o600)
    subprocess.run(['nginx','-t'], check=True)
    subprocess.run(['systemctl','restart','shortmax-upload'], check=True)
    healthy = False
    for _ in range(10):
        try:
            with urlopen('http://127.0.0.1:3100/api/payments/config', timeout=2) as result:
                healthy = json.load(result) == {'enabled':False, 'methods':[]}
            if healthy:
                break
        except Exception:
            time.sleep(1)
    if not healthy:
        raise RuntimeError('Disabled payment service health check failed')
    subprocess.run(['systemctl','reload','nginx'], check=True)
    # systemctl reload returns before Nginx's replacement workers are ready.
    routed = False
    for _ in range(10):
        try:
            with urlopen('http://127.0.0.1/api/payments/config', timeout=2) as result:
                routed = json.load(result) == {'enabled':False, 'methods':[]}
            if routed:
                break
        except Exception:
            pass
        time.sleep(1)
    if not routed:
        raise RuntimeError('Nginx payment route health check failed')
    subprocess.run(['systemctl','is-active','shortmax-upload'], check=True)
    print(json.dumps({'deployed':True, 'paymentsEnabled':False, 'backup':str(backup)}))
except Exception:
    for target, saved, existed in originals:
        if existed:
            replace(saved, target)
        elif target.exists():
            target.unlink()  # Only new, exact files created by this release.
    subprocess.run(['systemctl','restart','shortmax-upload'], check=False)
    subprocess.run(['nginx','-t'], check=False)
    subprocess.run(['systemctl','reload','nginx'], check=False)
    raise
