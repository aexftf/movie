// 2026-09-29: 清理已放弃的旧域名 38.rqez.cn 残留
//   1) 备份 nginx 配置
//   2) 移除 38.rqez.cn 的 443 server 块（DNS 已不指向本机，死配置）
//   3) 备份并移走指向旧域名的旧 APK（v1.0.2/1.0.3/1.0.5/1.0.6/1.0.7）
//   4) 删除 38.rqez.cn 证书（无法续期，避免持续告警）
//   5) reload + 验证
const { Client } = require('ssh2');

const NEW_CONF = `# ============================================================================
#  剧享 ShortMax — nginx 站点配置
#
#  2026-09-29 重构：公共 location 抽到 snippets/shortmax-site.conf。
#
#  2026-09-29 二次清理：域名 38.rqez.cn 已确认放弃 —— 其权威 DNS 被改到
#  43.136.45.225（非本机），域名不在我方控制下，实际已无流量到达本机。
#  故移除其 443 server 块与证书，当前只服务 dx70.axeb.cn。
#
#  自动续期: snap.certbot.renew.timer (certbot webroot 插件)
#  续期钩子: /etc/letsencrypt/renewal-hooks/deploy/reload-nginx.sh
#            -> systemctl reload nginx
# ============================================================================

# ---------------------------------------------------------------------------
#  HTTP (80) — 明文访问 + ACME HTTP-01 验证
#  server_name _ 通配：裸 IP 与域名都能访问
#  （下载页二维码用的是裸 IP http://206.187.222.44/app，必须保留）。
# ---------------------------------------------------------------------------
server {
    include /etc/nginx/snippets/shortmax-payments.conf;
    listen 80 default_server;
    listen [::]:80 default_server;
    server_name _;

    # --- ACME HTTP-01 challenge (Let's Encrypt) ---
    # 必须给精确 location：否则 location / 的
    #   try_files $uri $uri/ /index.html
    # 会把不存在的挑战文件回退到 index.html 返回 200 而非 404，
    # 导致 certbot webroot 校验有歧义。
    location ^~ /.well-known/acme-challenge/ {
        root /var/www/shortmax;
        default_type text/plain;
        try_files $uri =404;
    }
    location ^~ /.well-known/ {
        root /var/www/shortmax;
        try_files $uri =404;
    }

    include /etc/nginx/snippets/shortmax-site.conf;
}

# ---------------------------------------------------------------------------
#  HTTPS (443) — 主域名 dx70.axeb.cn
#    证书: /etc/letsencrypt/live/dx70.axeb.cn/   签发 2026-09-29, 到期 2026-12-28
#    算法: **RSA**（刻意选择）。链为
#          dx70.axeb.cn -> YR1 -> Root YR -> ISRG Root X1
#          ISRG Root X1 自 2016 年起即在各大系统信任库中，老设备
#          （含部分华为鸿蒙）兼容性最好；ECDSA 链以 ISRG Root X2 结尾，
#          部分老设备不信任 X2，会直接握手失败。
#    本块兼作 443 的 default_server（无 SNI 或 SNI 不匹配时落到它）。
# ---------------------------------------------------------------------------
server {
    include /etc/nginx/snippets/shortmax-payments.conf;
    listen 443 ssl http2 default_server;
    listen [::]:443 ssl http2 default_server;
    # 2026-09-29: 备用端口。部分网络对 443 做针对性拦截
    # （表现为 ERR_CONNECTION_RESET/CLOSED 且服务端无任何日志），换端口可绕过。
    listen 8443 ssl http2;
    listen [::]:8443 ssl http2;
    server_name dx70.axeb.cn;

    ssl_certificate         /etc/letsencrypt/live/dx70.axeb.cn/fullchain.pem;
    ssl_certificate_key     /etc/letsencrypt/live/dx70.axeb.cn/privkey.pem;
    ssl_trusted_certificate /etc/letsencrypt/live/dx70.axeb.cn/chain.pem;

    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers ECDHE-ECDSA-AES128-GCM-SHA256:ECDHE-RSA-AES128-GCM-SHA256:ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384:ECDHE-ECDSA-CHACHA20-POLY1305:ECDHE-RSA-CHACHA20-POLY1305;
    ssl_prefer_server_ciphers off;
    ssl_session_cache shared:SSL:10m;
    ssl_session_timeout 1d;
    ssl_session_tickets off;

    include /etc/nginx/snippets/shortmax-site.conf;
}
`;

const TS = new Date().toISOString().replace(/[-:T]/g, '').slice(0, 14);
const BK = `/root/shortmax-cleanup-${TS}`;

function run(conn, cmd) {
  return new Promise((resolve, reject) => {
    conn.exec(cmd, (err, stream) => {
      if (err) return reject(err);
      let out = '';
      stream.on('data', d => { out += d.toString(); });
      stream.stderr.on('data', d => { out += d.toString(); });
      stream.on('close', code => resolve({ code, out }));
    });
  });
}

(async () => {
  const conn = new Client();
  conn.on('ready', async () => {
    try {
      // ---- 1. 备份 ----
      console.log('=== [1] 备份 ===');
      let r = await run(conn, `mkdir -p ${BK}/old-apks && cp -a /etc/nginx/sites-enabled/shortmax ${BK}/shortmax.nginx.bak && cp -a /etc/nginx/snippets/shortmax-site.conf ${BK}/ && echo BACKUP_OK && ls -la ${BK}/`);
      console.log(r.out);

      // ---- 2. 上传新配置并原地覆盖 ----
      console.log('=== [2] 更新 nginx 配置 ===');
      await new Promise((resolve, reject) => {
        conn.sftp((err, sftp) => {
          if (err) return reject(err);
          sftp.writeFile('/tmp/shortmax-new.conf', NEW_CONF, 'utf8', e => {
            if (e) return reject(e);
            sftp.end();
            resolve();
          });
        });
      });
      r = await run(conn, `cat /tmp/shortmax-new.conf > /etc/nginx/sites-enabled/shortmax && rm -f /tmp/shortmax-new.conf && echo CONF_WRITTEN && echo -n "剩余 server_name 38.rqez.cn 的行数: " && (grep -c "server_name 38.rqez.cn" /etc/nginx/sites-enabled/shortmax || echo 0)`);
      console.log(r.out);

      // ---- 3. 语法检查 + reload ----
      console.log('=== [3] nginx -t + reload ===');
      r = await run(conn, `nginx -t 2>&1 && systemctl reload nginx && echo RELOAD_OK`);
      console.log(r.out);
      if (!r.out.includes('RELOAD_OK')) {
        console.log('!!! reload 未成功，回滚配置 !!!');
        const rb = await run(conn, `cp -a ${BK}/shortmax.nginx.bak /etc/nginx/sites-enabled/shortmax && nginx -t && systemctl reload nginx && echo ROLLED_BACK`);
        console.log(rb.out);
        conn.end();
        return;
      }

      // ---- 4. 备份并移走旧 APK ----
      console.log('=== [4] 移走指向旧域名的旧 APK ===');
      r = await run(conn, `cd /var/www/shortmax/downloads && for v in 1.0.2 1.0.3 1.0.5 1.0.6 1.0.7; do f="ShortMax-v$v.apk"; [ -f "$f" ] && mv "$f" ${BK}/old-apks/ && echo "moved $f"; done; echo "--- 剩余 ---"; ls -la /var/www/shortmax/downloads/`);
      console.log(r.out);

      // ---- 5. 删除 38.rqez.cn 证书 ----
      console.log('=== [5] 删除 38.rqez.cn 证书 ===');
      r = await run(conn, `certbot delete --cert-name 38.rqez.cn --non-interactive 2>&1 || { echo "(certbot delete 失败，改手动移走)"; mv /etc/letsencrypt/live/38.rqez.cn ${BK}/cert-38.rqez.cn 2>/dev/null; mv /etc/letsencrypt/archive/38.rqez.cn ${BK}/archive-38.rqez.cn 2>/dev/null; rm -f /etc/letsencrypt/renewal/38.rqez.cn.conf; echo MOVED_MANUALLY; }`);
      console.log(r.out);

      // ---- 6. 验证 ----
      console.log('=== [6] 验证 ===');
      r = await run(conn, `echo "--- 剩余证书 ---"; ls /etc/letsencrypt/live/; echo "--- 剩余 renewal ---"; ls /etc/letsencrypt/renewal/ 2>/dev/null; echo "--- nginx 里的 server_name ---"; nginx -T 2>/dev/null | grep -E "server_name|listen " | sort -u; echo "--- 端口 ---"; ss -lntp | grep -E ':80 |:443 |:8443 ' | awk '{print $4}'`);
      console.log(r.out);

      conn.end();
    } catch (e) {
      console.error('ERROR:', e.message);
      conn.end();
      process.exit(1);
    }
  });
  conn.on('error', e => { console.error('SSH ERROR:', e.message); process.exit(1); });
  conn.connect({ host: '206.187.222.44', username: 'root', password: 'Aa6991573', readyTimeout: 60000, keepaliveInterval: 10000 });
})();
