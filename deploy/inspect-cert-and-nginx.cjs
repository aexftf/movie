// 检查证书链锚点 + 读取完整 nginx 配置
const { Client } = require('ssh2');

const CMD = `
echo "=== [1] chain.pem 中各证书 subject / issuer ==="
openssl crl2pkcs7 -nocrl -certfile /etc/letsencrypt/live/dx70.axeb.cn/chain.pem 2>/dev/null | openssl pkcs7 -print_certs -noout 2>/dev/null | grep -E "subject=|issuer="

echo ""
echo "=== [2] 站点证书 issuer ==="
openssl x509 -in /etc/letsencrypt/live/dx70.axeb.cn/cert.pem -noout -issuer

echo ""
echo "=== [3] 用系统 CA 存储验证（关键：老设备能否验证） ==="
openssl verify -CAfile /etc/ssl/certs/ca-certificates.crt /etc/letsencrypt/live/dx70.axeb.cn/fullchain.pem 2>&1

echo ""
echo "=== [4] 系统信任库中是否有 ISRG Root X1 / X2 ==="
for f in /etc/ssl/certs/*.pem; do
  s=$(openssl x509 -in "$f" -noout -subject 2>/dev/null)
  case "$s" in
    *"ISRG Root X1"*) echo "  X1 命中: $f" ;;
    *"ISRG Root X2"*) echo "  X2 命中: $f" ;;
    *"Root YR"*)      echo "  Root YR 命中: $f" ;;
    *"Root YE"*)      echo "  Root YE 命中: $f" ;;
  esac
done

echo ""
echo "=== [5] 完整 nginx 配置文件 ==="
cat -n /etc/nginx/sites-enabled/shortmax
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
