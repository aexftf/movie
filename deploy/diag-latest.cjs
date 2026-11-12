// 查最新日志与时间对齐
const { Client } = require('ssh2');
const CMD = `
LOG=/var/log/nginx/access.log
echo "=== [1] 服务器当前时间 ==="
date -u '+%Y-%m-%d %H:%M:%S UTC'
date '+%Y-%m-%d %H:%M:%S %Z'

echo ""
echo "=== [2] access.log 最新 3 行 ==="
tail -3 "$LOG" | awk '{print $1, $4, $6, $7, $9}'

echo ""
echo "=== [3] CHZ-AL00 最后 5 条 ==="
grep -F "CHZ-AL00" "$LOG" | tail -5 | awk '{print $1, $4, $7, $9}'

echo ""
echo "=== [4] 最近 800 行的 IP 统计 ==="
tail -800 "$LOG" | awk '{print $1}' | sort | uniq -c | sort -rn | head -8

echo ""
echo "=== [5] 最近 800 行里的非 2xx/3xx ==="
tail -800 "$LOG" | awk '$9 !~ /^[23]/ {print $1, $4, $7, $9}' | tail -10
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
