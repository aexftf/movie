// 诊断 ERR_CONNECTION_CLOSED：查最近请求 + TLS 握手失败记录
const { Client } = require('ssh2');
const CMD = `
echo "=== [1] access.log 最近 30 行 ==="
tail -30 /var/log/nginx/access.log

echo ""
echo "=== [2] error.log 最近 25 行 ==="
tail -25 /var/log/nginx/error.log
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
