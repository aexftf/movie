// 诊断证书链问题
const { Client } = require('ssh2');
const CMDS = [
  `echo "=== 证书文件 ==="; ls -la /etc/letsencrypt/live/38.rqez.cn/`,
  `echo "=== fullchain.pem 中的证书数量 ==="; grep -c "BEGIN CERTIFICATE" /etc/letsencrypt/live/38.rqez.cn/fullchain.pem`,
  `echo "=== 各证书主题 ==="; openssl crl2pkcs7 -nocrl -certfile /etc/letsencrypt/live/38.rqez.cn/fullchain.pem 2>/dev/null | openssl pkcs7 -print_certs -noout 2>/dev/null | grep "subject="`,
  `echo "=== 系统 CA 存储 ==="; ls -la /etc/ssl/certs/ | head -10; echo "---"; update-ca-certificates --fresh 2>&1 | tail -3`,
  `echo "=== 用系统 CA 验证 ==="; openssl verify -CAfile /etc/ssl/certs/ca-certificates.crt /etc/letsencrypt/live/38.rqez.cn/fullchain.pem 2>&1`,
  `echo "=== certbot 版本 ==="; certbot --version 2>/dev/null`,
  `echo "=== 检查 renewal 配置 ==="; cat /etc/letsencrypt/renewal/38.rqez.cn.conf 2>/dev/null | grep -v "^#" | grep -v "^$"`,
  `echo "=== 手动测试完整链 ==="; openssl s_client -connect 38.rqez.cn:443 -servername 38.rqez.cn -showcerts </dev/null 2>/dev/null | openssl x509 -noout -subject -issuer`,
  `echo "=== 检查 ISRG Root X1 是否在系统信任库 ==="; grep -l "ISRG Root X1" /etc/ssl/certs/*.pem /etc/ssl/certs/*.crt 2>/dev/null | head -5; echo "---"; awk -v cmd='openssl x509 -noout -subject' '/BEGIN/{close(cmd)} {print | cmd}' /etc/ssl/certs/ca-certificates.crt 2>/dev/null | grep -i "ISRG\|Let's Encrypt" | head -10`,
  `echo "=== 获取 Let's Encrypt 完整链并对比 ==="; curl -s https://letsencrypt.org/certs/isrg-root-x1-cross-signed.pem 2>/dev/null | openssl x509 -noout -subject -issuer 2>/dev/null`,
];

(async () => {
  const conn = new Client();
  conn.on('ready', () => {
    let i = 0;
    const next = () => {
      if (i >= CMDS.length) { conn.end(); return; }
      conn.exec(CMDS[i++], (err, stream) => {
        if (err) { console.log('EXEC ERR:', err.message); return next(); }
        let out = '';
        stream.on('data', d => out += d.toString());
        stream.stderr.on('data', d => out += '[err] ' + d.toString());
        stream.on('close', () => { console.log(out.trim()); console.log(''); next(); });
      });
    };
    next();
  });
  conn.on('error', e => { console.error('SSH ERROR:', e.message); process.exit(1); });
  conn.connect({ host: '206.187.222.44', username: 'root', password: 'Aa6991573', readyTimeout: 60000, keepaliveInterval: 10000 });
})();
