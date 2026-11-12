// 确认新域名 dx70.axeb.cn 的配置与证书完好无损
const { Client } = require('ssh2');
const CMD = `
echo "########## [1] nginx 配置：dx70 的 443 块 ##########"
sed -n '/主域名 dx70.axeb.cn/,$p' /etc/nginx/sites-enabled/shortmax

echo ""
echo "########## [2] dx70 证书文件是否齐全 ##########"
ls -la /etc/letsencrypt/live/dx70.axeb.cn/
echo "--- 证书主体 / 签发者 / 有效期 ---"
openssl x509 -in /etc/letsencrypt/live/dx70.axeb.cn/fullchain.pem -noout -subject -issuer -dates

echo ""
echo "########## [3] 证书链（应锚定 ISRG Root X1）##########"
openssl crl2pkcs7 -nocrl -certfile /etc/letsencrypt/live/dx70.axeb.cn/chain.pem 2>/dev/null \\
  | openssl pkcs7 -print_certs -noout | grep -E "subject=|issuer="

echo ""
echo "########## [4] renewal 续期配置 ##########"
ls -la /etc/letsencrypt/renewal/
echo "--- dx70 的 renewal 内容 ---"
cat /etc/letsencrypt/renewal/dx70.axeb.cn.conf

echo ""
echo "########## [5] certbot 证书清单 ##########"
certbot certificates 2>/dev/null

echo ""
echo "########## [6] 续期钩子（reload nginx）##########"
ls -la /etc/letsencrypt/renewal-hooks/deploy/ 2>/dev/null
cat /etc/letsencrypt/renewal-hooks/deploy/*.sh 2>/dev/null

echo ""
echo "########## [7] 自动续期定时器 ##########"
systemctl list-timers 2>/dev/null | grep -i certbot || echo "(未找到 certbot timer)"

echo ""
echo "########## [8] 443 实际返回的证书（SNI=dx70）##########"
echo | openssl s_client -connect 127.0.0.1:443 -servername dx70.axeb.cn 2>/dev/null | openssl x509 -noout -subject -issuer -dates

echo ""
echo "########## [9] 无 SNI 时（default_server）##########"
echo | openssl s_client -connect 127.0.0.1:443 2>/dev/null | openssl x509 -noout -subject

echo ""
echo "########## [10] nginx 语法与服务状态 ##########"
nginx -t 2>&1 | tail -2
systemctl is-active nginx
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
