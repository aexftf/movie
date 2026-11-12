// 查 CHZ-AL00 设备的全部访问记录
const { Client } = require('ssh2');
const CMD = `
LOG=/var/log/nginx/access.log
echo "=== [1] CHZ-AL00 最近 40 条 ==="
grep -F "CHZ-AL00" "$LOG" | tail -40

echo ""
echo "=== [2] CHZ-AL00 统计 ==="
echo "总请求数: $(grep -Fc 'CHZ-AL00' "$LOG")"
echo "状态码分布:"
grep -F "CHZ-AL00" "$LOG" | awk '{print $9}' | sort | uniq -c | sort -rn
echo "协议分布:"
grep -F "CHZ-AL00" "$LOG" | awk '{print $8}' | sort | uniq -c
echo "访问的 URL:"
grep -F "CHZ-AL00" "$LOG" | awk '{print $7}' | sed 's/?.*//' | sort | uniq -c | sort -rn | head -20

echo ""
echo "=== [3] 请求过 dx70.axeb.cn 的 Referer 统计 ==="
grep -F 'https://dx70.axeb.cn/' "$LOG" | awk -F'"' '{print $4}' | sort | uniq -c | sort -rn | head -10

echo ""
echo "=== [4] 是否有 TLS 握手失败/连接关闭记录 ==="
grep -iE "SSL_do_handshake|handshake|connection reset|connection closed|client closed" /var/log/nginx/error.log 2>/dev/null | tail -15 || echo "(无)"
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
