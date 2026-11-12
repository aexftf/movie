// 查 CHZ-AL00 的 IP 分布与时间范围
const { Client } = require('ssh2');
const CMD = `
LOG=/var/log/nginx/access.log
echo "=== [1] CHZ-AL00 按 IP 分组 ==="
grep -F "CHZ-AL00" "$LOG" | awk '{print $1}' | sort | uniq -c | sort -rn

echo ""
echo "=== [2] CHZ-AL00 最早 8 条 ==="
grep -F "CHZ-AL00" "$LOG" | head -8 | awk '{print $1, $4, $6, $7, $9}'

echo ""
echo "=== [3] CHZ-AL00 时间范围 ==="
echo "最早: $(grep -F 'CHZ-AL00' "$LOG" | head -1 | awk '{print $4}')"
echo "最新: $(grep -F 'CHZ-AL00' "$LOG" | tail -1 | awk '{print $4}')"

echo ""
echo "=== [4] 全部 401/403/4xx 明细 ==="
grep -F "CHZ-AL00" "$LOG" | awk '$9 !~ /^2/ {print $1, $4, $7, $9}' | head -10

echo ""
echo "=== [5] 其他华为机型/鸿蒙 UA 的记录 ==="
grep -iE "HUAWEI|HarmonyOS|OpenHarmony" "$LOG" | awk '{print $1, $4, $7, $9}' | tail -15

echo ""
echo "=== [6] 最近 10 分钟所有非 2xx/3xx 记录 ==="
tail -3000 "$LOG" | awk '$9 !~ /^[23]/ {print $1, $4, $7, $9}' | tail -15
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
