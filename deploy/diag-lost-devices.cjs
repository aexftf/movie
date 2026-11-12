// 存量设备影响面：昨天能连、今天消失的设备 = 已失效
const { Client } = require('ssh2');
const CMD = `
Y=/var/log/nginx/access.log.1
T=/var/log/nginx/access.log

echo "=== [1] 昨天 App 内 WebView（UA 含 wv)）的独立 IP ==="
grep "wv)" "\$Y" | awk '{print \$1}' | sort -u > /tmp/ips_y.txt
grep "wv)" "\$Y" | awk '{print \$1}' | sort | uniq -c | sort -rn | head -20

echo ""
echo "=== [2] 今天 App 内 WebView 的独立 IP ==="
grep "wv)" "\$T" | awk '{print \$1}' | sort -u > /tmp/ips_t.txt
grep "wv)" "\$T" | awk '{print \$1}' | sort | uniq -c | sort -rn | head -20

echo ""
echo "=== [3] ★ 昨天出现过、今天消失的设备 IP（= 已失效）==="
comm -23 /tmp/ips_y.txt /tmp/ips_t.txt | while read ip; do
  cnt=\$(grep -c "^\$ip " "\$Y")
  last=\$(grep "^\$ip " "\$Y" | tail -1 | awk '{print \$4}')
  echo "\$ip  昨天 \$cnt 次  最后 \$last"
done

echo ""
echo "=== [4] 今天仍在用旧域名 referer 的设备（定时炸弹）==="
grep "38.rqez.cn" "\$T" | awk '{print \$1}' | sort | uniq -c | sort -rn

echo ""
echo "=== [5] 昨天访问 38.rqez.cn 的独立 IP 总数 ==="
grep "38.rqez.cn" "\$Y" | awk '{print \$1}' | sort -u | wc -l

echo ""
echo "=== [6] 今天访问 dx70.axeb.cn 的独立 IP 总数 ==="
grep "dx70.axeb.cn" "\$T" | awk '{print \$1}' | sort -u | wc -l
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
