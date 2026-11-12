// 清理前：dump 当前 nginx 配置 + 证书 + downloads 目录
const { Client } = require('ssh2');
const CMD = `
echo "=== [1] sites-enabled/shortmax 全文 ==="
cat -n /etc/nginx/sites-enabled/shortmax

echo ""
echo "=== [2] certbot 证书清单 ==="
ls -la /etc/letsencrypt/live/ 2>/dev/null
echo "--- renewal 配置 ---"
ls -la /etc/letsencrypt/renewal/ 2>/dev/null

echo ""
echo "=== [3] downloads 目录 ==="
ls -la /var/www/shortmax/downloads/

echo ""
echo "=== [4] snippet 是否含域名硬编码 ==="
grep -n "rqez\\|axeb" /etc/nginx/snippets/shortmax-site.conf 2>/dev/null || echo "(无域名硬编码)"

echo ""
echo "=== [5] 是否有 certbot 定时续期 ==="
systemctl list-timers 2>/dev/null | grep -i certbot || echo "(无 certbot timer)"
ls /etc/cron.d/ 2>/dev/null | head
`;

(async () => {
  const conn = new Client();
  conn.on('ready', () => {
    conn.exec(CMD, (err, stream) => {
      if (err) { console.error('EXEC ERR:', err.message); conn.end(); return; }
      stream.on('data', d => process.stdout.write(d.toString()));
      stream.stderr.on('data', d => process.stderr.write(d.toString()));
      stream.on('close', () => conn.end());
    });
  });
  conn.on('error', e => { console.error('SSH ERROR:', e.message); process.exit(1); });
  conn.connect({ host: '206.187.222.44', username: 'root', password: 'Aa6991573', readyTimeout: 60000, keepaliveInterval: 10000 });
})();
