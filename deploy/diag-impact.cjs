// 统计今天「仍在使用旧域名 38.rqez.cn」的独立 IP —— 评估影响面
const { Client } = require('ssh2');
const CMD = `
LOG=/var/log/nginx/access.log
echo "=== [1] 今天 referer 含 38.rqez.cn 的独立 IP（按请求数排序）==="
grep "38.rqez.cn" "\$LOG" | awk '{print \$1}' | sort | uniq -c | sort -rn | head -20

echo ""
echo "=== [2] 今天 referer 含 dx70.axeb.cn 的独立 IP ==="
grep "dx70.axeb.cn" "\$LOG" | awk '{print \$1}' | sort | uniq -c | sort -rn | head -20

echo ""
echo "=== [3] 今天 referer 含 206.187.222.44（裸IP）的独立 IP ==="
grep "206.187.222.44" "\$LOG" | awk '{print \$1}' | sort | uniq -c | sort -rn | head -10

echo ""
echo "=== [4] 今天所有 UA 含 wv) 的独立 IP（= App 内 WebView）==="
grep "wv)" "\$LOG" | awk '{print \$1}' | sort | uniq -c | sort -rn | head -15

echo ""
echo "=== [5] 38.rqez.cn referer 请求的时间跨度 ==="
grep "38.rqez.cn" "\$LOG" | head -1 | awk '{print "FIRST:", \$4}'
grep "38.rqez.cn" "\$LOG" | tail -1 | awk '{print "LAST :", \$4}'

echo ""
echo "=== [6] 昨天(access.log.1) 里 110.86.198.190 的最后一条 ==="
grep "110.86.198.190" /var/log/nginx/access.log.1 | tail -1

echo ""
echo "=== [7] 昨天(access.log.1) 里下载 v1.0.7 的记录 ==="
grep "ShortMax-v1.0.7.apk" /var/log/nginx/access.log.1 | awk '{print \$1, \$4, \$9}'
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
