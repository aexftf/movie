// 修复证书链：强制使用 ISRG Root X1 链（兼容旧设备/华为鸿蒙）
const { Client } = require('ssh2');

const FIX_CMD = `
set -e
echo "=== Step 1: 备份当前证书 ==="
cp /etc/letsencrypt/live/38.rqez.cn/fullchain.pem /etc/letsencrypt/live/38.rqez.cn/fullchain.pem.bak-$(date +%s)

echo "=== Step 2: 获取 ISRG Root X1 交叉签名证书 ==="
curl -s https://letsencrypt.org/certs/isrg-root-x1-cross-signed.pem -o /tmp/isrg-root-x1-cross.pem
openssl x509 -in /tmp/isrg-root-x1-cross.pem -noout -subject -issuer

echo "=== Step 3: 重建 fullchain（站点证书 + 中间证书 + ISRG Root X1） ==="
# 提取站点证书
cat /etc/letsencrypt/live/38.rqez.cn/cert.pem > /tmp/new-fullchain.pem
echo "" >> /tmp/new-fullchain.pem

# 提取中间证书链（YE2）
cat /etc/letsencrypt/live/38.rqez.cn/chain.pem >> /tmp/new-fullchain.pem
echo "" >> /tmp/new-fullchain.pem

# 追加 ISRG Root X1 交叉签名证书
cat /tmp/isrg-root-x1-cross.pem >> /tmp/new-fullchain.pem

echo "=== Step 4: 验证新链 ==="
# 先更新系统 CA 存储
update-ca-certificates --fresh >/dev/null 2>&1

# 验证
openssl verify -CAfile /etc/ssl/certs/ca-certificates.crt /tmp/new-fullchain.pem 2>&1 || true

echo "=== Step 5: 替换并重启 nginx ==="
cp /tmp/new-fullchain.pem /etc/letsencrypt/live/38.rqez.cn/fullchain.pem
nginx -t && systemctl reload nginx

echo "=== Step 6: 验证线上证书 ==="
sleep 1
echo | openssl s_client -connect 38.rqez.cn:443 -servername 38.rqez.cn 2>/dev/null | grep -E "Verify return code|depth|subject="

echo "=== Done ==="
`;

(async () => {
  const conn = new Client();
  conn.on('ready', () => {
    conn.exec(FIX_CMD, (err, stream) => {
      if (err) { console.error('EXEC ERR:', err.message); conn.end(); return; }
      stream.on('data', d => process.stdout.write(d.toString()));
      stream.stderr.on('data', d => process.stderr.write(d.toString()));
      stream.on('close', () => conn.end());
    });
  });
  conn.on('error', e => { console.error('SSH ERROR:', e.message); process.exit(1); });
  conn.connect({ host: '206.187.222.44', username: 'root', password: 'Aa6991573', readyTimeout: 60000, keepaliveInterval: 10000 });
})();
