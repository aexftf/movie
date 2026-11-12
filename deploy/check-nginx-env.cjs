// 检查服务器 nginx 配置与证书环境
const { Client } = require('ssh2');
const CMDS = [
  `echo "=== nginx 主配置 server 块 ==="; grep -nE "server_name|listen|ssl_certificate|root |include " /etc/nginx/sites-enabled/* /etc/nginx/conf.d/*.conf 2>/dev/null | head -60`,
  `echo "=== sites-enabled 文件列表 ==="; ls -la /etc/nginx/sites-enabled/ /etc/nginx/conf.d/ 2>/dev/null`,
  `echo "=== nginx -T 输出 server_name 汇总 ==="; nginx -T 2>/dev/null | grep -nE "server_name|listen " | head -40`,
  `echo "=== 现有证书目录 ==="; ls -la /etc/letsencrypt/live/ 2>/dev/null`,
  `echo "=== certbot 版本与插件 ==="; certbot --version; certbot plugins 2>/dev/null | head -20`,
  `echo "=== webroot 目录 ==="; ls -ld /var/www/shortmax /var/www/shortmax/.well-known 2>/dev/null; ls -la /var/www/shortmax/.well-known/acme-challenge/ 2>/dev/null | head`,
  `echo "=== renewal 配置目录 ==="; ls -la /etc/letsencrypt/renewal/ 2>/dev/null`,
  `echo "=== 现有 renewal hook ==="; ls -la /etc/letsencrypt/renewal-hooks/deploy/ /etc/letsencrypt/renewal-hooks/post/ 2>/dev/null; cat /etc/letsencrypt/renewal-hooks/deploy/*.sh 2>/dev/null`,
  `echo "=== 磁盘空间（证书签发需要） ==="; df -h / /var 2>/dev/null | head -5`,
  `echo "=== nginx 版本 ==="; nginx -v 2>&1`,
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
