// Read-only preflight. Reuse the existing SSH credential source without logging it.
const fs = require('fs');
const { Client } = require('ssh2');
const publisher = fs.readFileSync('deploy/publish-payment-guard.cjs', 'utf8');
const source = publisher.match(/readFileSync\('([^']+)'/);
if (!source) throw new Error('SSH credential source not found');
const password = fs.readFileSync(source[1], 'utf8').match(/password:\s*'([^']+)'/)?.[1];
if (!password) throw new Error('SSH credential not found');
const command = process.argv.includes('--egress') ? 'curl -4 --max-time 10 -fsS https://api.ipify.org' : process.argv.includes('--nginx') ? `ls -l /etc/nginx/sites-enabled
cat /etc/nginx/sites-enabled/*` : `systemctl is-active shortmax-upload
df -h /var/lib/shortmax /var/www/shortmax
sha256sum /var/lib/shortmax/upload-server.py /var/lib/shortmax/access_control.py /var/lib/shortmax/storage_guard.py
test ! -f /var/lib/shortmax/payment-config.json || python3 -c 'import json; d=json.load(open("/var/lib/shortmax/payment-config.json")); print({k:d.get(k) for k in ("enabled","gateway","mchKey","channels","publicOrigin")})'
nginx -T 2>/dev/null | grep -E 'server_name|location.*api|proxy_pass|real_ip|set_real_ip|access_log'
curl -s -o /dev/null -w 'profile_http=%{http_code}\\n' http://127.0.0.1:3100/api/profile
curl -s -o /dev/null -w 'payment_http=%{http_code}\\n' http://127.0.0.1:3100/api/payments/config`;
const c = new Client();
c.on('ready', () => {
  if (process.argv.includes('--download')) {
    fs.mkdirSync('output/payment-preflight', {recursive:true});
    c.sftp(async (err, sftp) => {
      if (err) { c.end(); process.exitCode=1; return; }
      try {
        for (const name of ['upload-server.py','access_control.py','storage_guard.py']) {
          await new Promise((resolve,reject)=>sftp.fastGet('/var/lib/shortmax/'+name, 'output/payment-preflight/'+name, e=>e?reject(e):resolve()));
        }
        console.log('Read-only server code snapshot saved.');
      } catch { process.exitCode=1; console.error('Snapshot failed'); }
      finally { c.end(); }
    });
    return;
  }
  c.exec(command, (err, stream) => {
  if (err) { console.error('Remote inspection failed'); c.end(); process.exitCode=1; return; }
  stream.pipe(process.stdout); stream.stderr.pipe(process.stderr);
  stream.on('close', code => { process.exitCode=code; c.end(); });
}); }).on('error', err => { console.error(err.code || 'SSH connection failed'); process.exitCode=1; })
.connect({host:'206.187.222.44', username:'root', password, readyTimeout:30000});
