// 2026-09-29: 查日志里各域名(Host)的请求分布 + 报错设备记录
// 目的：确认那台报错手机到底在访问哪个域名（旧 38.rqez.cn 还是新 dx70.axeb.cn）
const { Client } = require('ssh2');
const CMD = `
LOG=/var/log/nginx/access.log

echo "=== [0] log_format 定义 ==="
grep -n "log_format" /etc/nginx/nginx.conf | head -5

echo ""
echo "=== [1] 服务器时间 ==="
date '+%Y-%m-%d %H:%M:%S %Z'

echo ""
echo "=== [2] 日志总行数 / 首行 / 末行时间 ==="
wc -l < "\$LOG"
head -1 "\$LOG" | awk '{print "FIRST:", \$4}'
tail -1 "\$LOG" | awk '{print "LAST :", \$4}'

echo ""
echo "=== [3] 全量日志按 Host 分组（第 6 字段通常是 host）==="
awk '{print \$6}' "\$LOG" | sort | uniq -c | sort -rn | head -15

echo ""
echo "=== [4] 末行原始样例（判断字段顺序）==="
tail -2 "\$LOG"

echo ""
echo "=== [5] 福建电信 110.86.198.190 全部记录（时间/路径/状态）==="
grep -F "110.86.198.190" "\$LOG" | tail -20 | awk '{print \$4, \$6, \$7, \$9, \$11}'

echo ""
echo "=== [6] 120.43.39.162 最近 10 条 ==="
grep -F "120.43.39.162" "\$LOG" | tail -10 | awk '{print \$4, \$6, \$7, \$9}'

echo ""
echo "=== [7] 最近 200 行中出现的所有 IP ==="
tail -200 "\$LOG" | awk '{print \$1}' | sort | uniq -c | sort -rn | head -12

echo ""
echo "=== [8] 是否有 38.rqez.cn 的请求（旧域名）==="
grep -c "38.rqez.cn" "\$LOG" || echo 0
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
