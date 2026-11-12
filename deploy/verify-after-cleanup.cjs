// 清理后验证
const { Client } = require('ssh2');
const CMD = `
echo "=== [1] live/38.rqez.cn 是否为空目录 ==="
ls -la /etc/letsencrypt/live/38.rqez.cn/ 2>&1
echo "--- archive ---"
ls -la /etc/letsencrypt/archive/38.rqez.cn/ 2>&1 | head -5

echo ""
echo "=== [2] 若为空则清理空目录 ==="
if [ -d /etc/letsencrypt/live/38.rqez.cn ] && [ -z "\$(ls -A /etc/letsencrypt/live/38.rqez.cn 2>/dev/null)" ]; then
  rmdir /etc/letsencrypt/live/38.rqez.cn && echo "已删除空目录 live/38.rqez.cn"
else
  echo "非空，保留待查"
fi

echo ""
echo "=== [3] 最终 live 目录 ==="
ls -la /etc/letsencrypt/live/

echo ""
echo "=== [4] 443 证书（SNI=dx70.axeb.cn）==="
echo | openssl s_client -connect 127.0.0.1:443 -servername dx70.axeb.cn 2>/dev/null | openssl x509 -noout -subject -issuer -dates

echo ""
echo "=== [5] 无 SNI 时落到哪个证书 ==="
echo | openssl s_client -connect 127.0.0.1:443 2>/dev/null | openssl x509 -noout -subject

echo ""
echo "=== [6] 证书自动续期配置（应只剩 dx70）==="
ls /etc/letsencrypt/renewal/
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
