// 检查线上 download.html + downloads 目录 + error.log
const { Client } = require('ssh2');
const CMD = `
echo "=== [1] download.html 内容 ==="
cat /var/www/shortmax/download.html

echo ""
echo "=== [2] downloads 目录 ==="
ls -la /var/www/shortmax/downloads/

echo ""
echo "=== [3] error.log 内容（今日）==="
cat /var/log/nginx/error.log

echo ""
echo "=== [4] 当前 nginx 监听端口 ==="
ss -lntp | grep -E ':80|:443|:8443'

echo ""
echo "=== [5] 各域名的 nginx server_name 汇总 ==="
grep -rn "server_name\|listen " /etc/nginx/sites-enabled/ 2>/dev/null | head -40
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
