// 检查 nginx 配置是否真的生效
const { Client } = require('ssh2');
const CMD = `
echo "=== [1] 443 块实际内容 ==="
sed -n '/HTTPS (443)/,/^}/p' /etc/nginx/sites-enabled/shortmax | head -40

echo ""
echo "=== [2] nginx -T 中该 server 块的 server_name 与证书 ==="
nginx -T 2>/dev/null | grep -nE "server_name|ssl_certificate|listen 443" 

echo ""
echo "=== [3] dx70.axeb.cn 当前 DNS ==="
dig +short dx70.axeb.cn 2>/dev/null || nslookup dx70.axeb.cn 2>&1 | tail -3

echo ""
echo "=== [4] 服务器本地直连测试（绕过 DNS） ==="
echo "--- SNI=dx70.axeb.cn ---"
echo | openssl s_client -connect 127.0.0.1:443 -servername dx70.axeb.cn 2>/dev/null | openssl x509 -noout -subject 2>/dev/null
echo "--- SNI=38.rqez.cn ---"
echo | openssl s_client -connect 127.0.0.1:443 -servername 38.rqez.cn 2>/dev/null | openssl x509 -noout -subject 2>/dev/null
echo "--- 无 SNI ---"
echo | openssl s_client -connect 127.0.0.1:443 2>/dev/null | openssl x509 -noout -subject 2>/dev/null

echo ""
echo "=== [5] 证书文件确认存在 ==="
ls -la /etc/letsencrypt/live/dx70.axeb.cn/
echo "--- 证书主题 ---"
openssl x509 -in /etc/letsencrypt/live/dx70.axeb.cn/cert.pem -noout -subject 2>/dev/null

echo ""
echo "=== [6] nginx 进程与 reload 时间 ==="
systemctl status nginx --no-pager 2>/dev/null | head -12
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
