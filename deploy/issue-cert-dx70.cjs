// 步骤1：验证 webroot 路径可达 + 为 dx70.axeb.cn 签发证书
const { Client } = require('ssh2');

const CMD = `
set -e
echo "=== [1] 测试 ACME 验证路径是否可达 ==="
echo "acme-test-$(date +%s)" > /var/www/shortmax/.well-known/acme-challenge/precheck.txt
chown www-data:www-data /var/www/shortmax/.well-known/acme-challenge/precheck.txt
chmod 644 /var/www/shortmax/.well-known/acme-challenge/precheck.txt
echo "本地文件内容: $(cat /var/www/shortmax/.well-known/acme-challenge/precheck.txt)"
echo "--- 通过新域名访问 ---"
curl -s -m 10 "http://dx70.axeb.cn/.well-known/acme-challenge/precheck.txt" && echo "  <- 可达 OK" || echo "  <- 不可达 FAIL"
echo "--- 通过旧域名访问 ---"
curl -s -m 10 "http://38.rqez.cn/.well-known/acme-challenge/precheck.txt" && echo "  <- 可达 OK" || echo "  <- 不可达 FAIL"

echo ""
echo "=== [2] 当前证书链情况（作为对比基准） ==="
openssl crl2pkcs7 -nocrl -certfile /etc/letsencrypt/live/38.rqez.cn/fullchain.pem 2>/dev/null | openssl pkcs7 -print_certs -noout 2>/dev/null | grep "subject="

echo ""
echo "=== [3] 签发 dx70.axeb.cn 证书（尝试 preferred-chain ISRG Root X1） ==="
certbot certonly --webroot -w /var/www/shortmax -d dx70.axeb.cn \\
  --non-interactive --agree-tos --key-type ecdsa \\
  --preferred-chain "ISRG Root X1" \\
  --cert-name dx70.axeb.cn 2>&1 | tail -20
echo "退出码: $?"

echo ""
echo "=== [4] 签发结果 === "
ls -la /etc/letsencrypt/live/ 2>/dev/null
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
