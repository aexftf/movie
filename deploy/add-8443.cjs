// 给 dx70.axeb.cn 增加 8443 备用端口（验证是否 443 被针对性拦截）
const { Client } = require('ssh2');

const PY = String.raw`
import shutil, time, sys
CFG = '/etc/nginx/sites-enabled/shortmax'
shutil.copy2(CFG, '/root/shortmax-nginx-%d.bak' % int(time.time()))
src = open(CFG, encoding='utf-8').read()
OLD = """    listen 443 ssl http2 default_server;
    listen [::]:443 ssl http2 default_server;
    server_name dx70.axeb.cn;"""
NEW = """    listen 443 ssl http2 default_server;
    listen [::]:443 ssl http2 default_server;
    # 2026-09-29: 备用端口。部分网络对 443 做针对性拦截
    # （表现为 ERR_CONNECTION_RESET/CLOSED 且服务端无任何日志），换端口可绕过。
    listen 8443 ssl http2;
    listen [::]:8443 ssl http2;
    server_name dx70.axeb.cn;"""
if OLD not in src:
    print('!! 未找到目标片段'); sys.exit(1)
open(CFG, 'w', encoding='utf-8').write(src.replace(OLD, NEW, 1))
print('配置已更新')
`;

const b64 = Buffer.from(PY, 'utf8').toString('base64');

const CMD = [
  `echo '${b64}' | base64 -d > /root/patch8443.py`,
  'python3 /root/patch8443.py',
  'nginx -t',
  'systemctl reload nginx && echo RELOAD_OK',
  'sleep 1',
  'ss -lntp | grep -E ":443|:8443"',
].join(' && ');

const conn = new Client();
conn.on('ready', () => {
  conn.exec(CMD, (err, stream) => {
    if (err) { console.error('EXEC ERR:', err.message); conn.end(); return; }
    stream.on('data', d => process.stdout.write(d.toString()));
    stream.stderr.on('data', d => process.stdout.write(d.toString()));
    stream.on('close', () => conn.end());
  });
});
conn.on('error', e => { console.error('SSH ERROR:', e.message); process.exit(1); });
conn.connect({ host: '206.187.222.44', username: 'root', password: 'Aa6991573', readyTimeout: 60000, keepaliveInterval: 10000 });
