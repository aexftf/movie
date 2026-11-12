// 深挖：报错设备 110.86.198.190 历史记录 + CHZ-AL00 今日记录 + 38.rqez.cn 匹配来源
const { Client } = require('ssh2');
const CMD = `
cd /var/log/nginx
echo "=== [1] 日志文件清单 ==="
ls -la /var/log/nginx/ | head -20

echo ""
echo "=== [2] 110.86.198.190 在所有日志里的记录数 ==="
for f in /var/log/nginx/*.log /var/log/nginx/*.gz; do
  [ -f "\$f" ] || continue
  case "\$f" in
    *.gz) n=\$(zgrep -c "110.86.198.190" "\$f" 2>/dev/null || echo 0);;
    *)    n=\$(grep -c "110.86.198.190" "\$f" 2>/dev/null || echo 0);;
  esac
  echo "\$n  \$f"
done

echo ""
echo "=== [3] 该 IP 最近 15 条原始日志（任意日志文件）==="
grep -h "110.86.198.190" /var/log/nginx/access.log* 2>/dev/null | tail -15

echo ""
echo "=== [4] 今日 CHZ-AL00 记录数 + 最后 5 条 ==="
grep -c "CHZ-AL00" /var/log/nginx/access.log
grep "CHZ-AL00" /var/log/nginx/access.log | tail -5 | awk '{print \$1, \$4, \$7, \$9}'

echo ""
echo "=== [5] 38.rqez.cn 的 697 次匹配，看几条原文 ==="
grep "38.rqez.cn" /var/log/nginx/access.log | tail -5

echo ""
echo "=== [6] 38.rqez.cn 出现在哪个字段？统计 ==="
echo "-- 出现在 referer(第11字段起) 的行数 --"
awk '/38.rqez.cn/ && \$7 !~ /38.rqez.cn/' /var/log/nginx/access.log | wc -l
echo "-- 出现在 request(第7字段) 的行数 --"
awk '/38.rqez.cn/ && \$7 ~ /38.rqez.cn/' /var/log/nginx/access.log | wc -l

echo ""
echo "=== [7] nginx 里所有 access_log 指令 ==="
grep -rn "access_log" /etc/nginx/nginx.conf /etc/nginx/sites-enabled/ /etc/nginx/snippets/ 2>/dev/null

echo ""
echo "=== [8] 今天 dx70.axeb.cn 的 HTTPS 请求数（靠 referer 判断）==="
grep -c 'https://dx70.axeb.cn' /var/log/nginx/access.log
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
