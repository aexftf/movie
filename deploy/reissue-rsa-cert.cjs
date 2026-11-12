// 步骤3：改用 RSA 证书（链以 ISRG Root X1 结尾，兼容性最好）
const { Client } = require('ssh2');

const CMD = `
echo "=== [1] 重新签发 RSA 证书（覆盖 ECDSA 版） ==="
certbot certonly --webroot -w /var/www/shortmax -d dx70.axeb.cn \\
  --key-type rsa --rsa-key-size 2048 \\
  --cert-name dx70.axeb.cn --force-renewal \\
  --non-interactive --agree-tos 2>&1 | tail -15

echo ""
echo "=== [2] 新证书链构成 ==="
openssl crl2pkcs7 -nocrl -certfile /etc/letsencrypt/live/dx70.axeb.cn/fullchain.pem 2>/dev/null | openssl pkcs7 -print_certs -noout 2>/dev/null | grep "subject="
echo "证书数量: $(grep -c 'BEGIN CERTIFICATE' /etc/letsencrypt/live/dx70.axeb.cn/fullchain.pem)"

echo ""
echo "=== [3] 链尾是否为 ISRG Root X1 ==="
if openssl crl2pkcs7 -nocrl -certfile /etc/letsencrypt/live/dx70.axeb.cn/fullchain.pem 2>/dev/null | openssl pkcs7 -print_certs -noout 2>/dev/null | grep "subject=" | tail -1 | grep -q "ISRG Root X1"; then
  echo "✅ 链以 ISRG Root X1 结尾（最佳兼容性）"
else
  echo "⚠️ 链尾不是 ISRG Root X1，实际为:"
  openssl crl2pkcs7 -nocrl -certfile /etc/letsencrypt/live/dx70.axeb.cn/fullchain.pem 2>/dev/null | openssl pkcs7 -print_certs -noout 2>/dev/null | grep "subject=" | tail -1
fi

echo ""
echo "=== [4] 证书有效期与算法 ==="
openssl x509 -in /etc/letsencrypt/live/dx70.axeb.cn/cert.pem -noout -subject -dates
echo "公钥算法: $(openssl x509 -in /etc/letsencrypt/live/dx70.axeb.cn/cert.pem -noout -text | grep -A1 'Public Key Algorithm' | head -1 | awk '{print $NF}')"

echo ""
echo "=== [5] 中间证书算法 ==="
openssl x509 -in /etc/letsencrypt/live/dx70.axeb.cn/chain.pem -noout -subject 2>/dev/null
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
