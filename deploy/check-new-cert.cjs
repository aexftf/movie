// 步骤2：检查新证书链 + 补全 ISRG Root X1（如需）
const { Client } = require('ssh2');

const CMD = `
echo "=== [1] dx70.axeb.cn 证书链 ==="
openssl crl2pkcs7 -nocrl -certfile /etc/letsencrypt/live/dx70.axeb.cn/fullchain.pem 2>/dev/null | openssl pkcs7 -print_certs -noout 2>/dev/null | grep "subject="
echo "证书数量: $(grep -c 'BEGIN CERTIFICATE' /etc/letsencrypt/live/dx70.axeb.cn/fullchain.pem)"

echo ""
echo "=== [2] 是否已含 ISRG Root X1 ==="
if grep -q "ISRG Root X1" <(openssl crl2pkcs7 -nocrl -certfile /etc/letsencrypt/live/dx70.axeb.cn/fullchain.pem 2>/dev/null | openssl pkcs7 -print_certs -noout 2>/dev/null | grep "subject="); then
  echo "已包含 ISRG Root X1  ✅"
  NEED_FIX=0
else
  echo "缺少 ISRG Root X1  → 需要补全"
  NEED_FIX=1
fi

echo ""
echo "=== [3] 检查签发时用的链（certbot 日志） ==="
grep -iE "preferred|chain" /var/log/letsencrypt/letsencrypt.log 2>/dev/null | tail -10

echo ""
echo "=== [4] renewal 配置 ==="
cat /etc/letsencrypt/renewal/dx70.axeb.cn.conf 2>/dev/null | grep -v "^#" | grep -v "^$"

echo ""
echo "=== [5] 清理预检文件 ==="
rm -f /var/www/shortmax/.well-known/acme-challenge/precheck.txt /var/www/shortmax/.well-known/acme-challenge/testfile
ls -la /var/www/shortmax/.well-known/acme-challenge/ 2>/dev/null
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
