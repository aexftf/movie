// 强制重启 nginx 并重新测试 SNI 证书选择
const { Client } = require('ssh2');
const CMD = `
echo "=== [1] 清理临时脚本 ==="
rm -f /root/patch-nginx.py && echo "已清理"

echo ""
echo "=== [2] 强制重启 nginx ==="
systemctl restart nginx && echo "restart OK"
sleep 2
systemctl is-active nginx

echo ""
echo "=== [3] 重启后 SNI 证书选择测试 ==="
for sni in dx70.axeb.cn 38.rqez.cn nonexistent.example.com; do
  printf "SNI=%-28s -> " "$sni"
  echo | openssl s_client -connect 127.0.0.1:443 -servername "$sni" 2>/dev/null | openssl x509 -noout -subject 2>/dev/null | sed 's/subject=//'
done

echo ""
echo "=== [4] 从外网 IP 测试（走真实链路） ==="
for sni in dx70.axeb.cn 38.rqez.cn; do
  printf "SNI=%-28s -> " "$sni"
  echo | openssl s_client -connect 206.187.222.44:443 -servername "$sni" 2>/dev/null | openssl x509 -noout -subject 2>/dev/null | sed 's/subject=//'
done

echo ""
echo "=== [5] worker 进程状态 ==="
ps aux | grep "nginx: worker" | grep -v grep | wc -l
echo "个 worker 进程"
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
