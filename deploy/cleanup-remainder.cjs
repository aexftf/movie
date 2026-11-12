// 清掉 live/38.rqez.cn 里残留的实验备份文件 + 空目录
const { Client } = require('ssh2');
const CMD = `
BK=\$(ls -d /root/shortmax-cleanup-* 2>/dev/null | tail -1)
echo "备份目录: \$BK"
mkdir -p "\$BK/cert-38.rqez.cn-leftover"
mv /etc/letsencrypt/live/38.rqez.cn/* "\$BK/cert-38.rqez.cn-leftover/" 2>/dev/null
rmdir /etc/letsencrypt/live/38.rqez.cn 2>/dev/null && echo "已删除 live/38.rqez.cn"
echo "--- 最终 live ---"
ls /etc/letsencrypt/live/
echo "--- 备份内容 ---"
ls -la "\$BK/"
echo "--- nginx 状态 ---"
systemctl is-active nginx
nginx -t 2>&1 | tail -1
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
