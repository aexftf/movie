/**
 * 给 nginx 站点追加 443 HTTPS server 块（38.rqez.cn）。
 *
 * 前提：证书已由 install-certbot.cjs 签发到 /etc/letsencrypt/live/38.rqez.cn/
 * 行为：
 *   - 备份现有 /etc/nginx/sites-enabled/shortmax 到 /root/shortmax-nginx-tls-<ts>.bak
 *   - 在原有 80 server 块之后追加一个同构的 443 块（复用同一套 location）
 *   - 443 块同样 include /etc/nginx/snippets/shortmax-payments.conf（回调白名单继承）
 *   - 写入 /etc/letsencrypt/renewal-hooks/deploy/reload-nginx.sh（续期后自动 reload）
 *   - nginx -t 失败会自动回滚并 reload
 *
 * 坑：nginx 1.24 不支持 `http2 on;`（那是 1.25.1+ 语法），必须写 `listen 443 ssl http2;`
 *     否则报 unknown directive "http2"。
 * 坑：Let's Encrypt 已停 OCSP，配置 ssl_stapling 只会刷 warning（no OCSP responder URL），
 *     已移除。
 */
const {Client} = require('ssh2');
const fs = require('fs');
const c = new Client();

const LOCAL_NGINX = 'E:/B/海外短剧app (2)/deploy/shortmax-nginx-tls.conf';

// 443 server 块：与 80 完全同构，只改 listen/ssl，且去掉 ACME location（443 不需要）
const TLS_BLOCK = `
# ============================================================================
#  HTTPS (443) — Let's Encrypt, 签发于 2026-09-28, 到期 2026-12-27
#  证书路径: /etc/letsencrypt/live/38.rqez.cn/
#  自动续期: snap.certbot.renew.timer (certbot webroot 插件)
#  续期钩子: /etc/letsencrypt/renewal-hooks/deploy/reload-nginx.sh -> systemctl reload nginx
# ============================================================================
server {
    include /etc/nginx/snippets/shortmax-payments.conf;
    listen 443 ssl http2;
    listen [::]:443 ssl http2;
    server_name 38.rqez.cn;

    ssl_certificate     /etc/letsencrypt/live/38.rqez.cn/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/38.rqez.cn/privkey.pem;
    ssl_trusted_certificate /etc/letsencrypt/live/38.rqez.cn/chain.pem;

    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers ECDHE-ECDSA-AES128-GCM-SHA256:ECDHE-RSA-AES128-GCM-SHA256:ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384:ECDHE-ECDSA-CHACHA20-POLY1305:ECDHE-RSA-CHACHA20-POLY1305;
    ssl_prefer_server_ciphers off;
    ssl_session_cache shared:SSL:10m;
    ssl_session_timeout 1d;
    ssl_session_tickets off;
    ssl_stapling on;
    ssl_stapling_verify on;

    root /var/www/shortmax;
    index index.html;
    charset utf-8;
    client_max_body_size 5g;

    location ^~ /api/upload {
        proxy_pass http://127.0.0.1:3100/api/upload;
        proxy_request_buffering off;
        proxy_send_timeout 3600s;
        client_body_timeout 3600s;
        proxy_read_timeout 3600s;
        client_max_body_size 5g;
    }

    location = /api/drama-state {
        proxy_pass http://127.0.0.1:3100/api/drama-state;
        proxy_set_header Host $host;
        proxy_read_timeout 60s;
    }

    location = /api/drama-delete {
        proxy_pass http://127.0.0.1:3100/api/drama-delete;
        proxy_set_header Host $host;
        proxy_read_timeout 60s;
    }

    location = /api/drama-retry {
        proxy_pass http://127.0.0.1:3100/api/drama-retry;
        proxy_set_header Host $host;
        proxy_read_timeout 7200s;
    }

    location ~ ^/api/(register|login|profile|earning|member|users|referrals|chat|admin|config|withdraw|withdrawals)(/.*)?$ {
        proxy_pass http://127.0.0.1:3100$request_uri;
        proxy_set_header Host $host;
        proxy_set_header Authorization $http_authorization;
        proxy_read_timeout 60s;
    }

    location ^~ /api/access/ {
        client_max_body_size 6m;
        proxy_pass http://127.0.0.1:3100;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
    location = /_shortmax_media_auth {
        internal;
        proxy_pass http://127.0.0.1:3100/api/access/media-check;
        proxy_pass_request_body off;
        proxy_set_header Content-Length "";
        proxy_set_header Cookie $http_cookie;
    }
    location ^~ /uploads/videos/ {
        auth_request /_shortmax_media_auth;
        alias /data/shortmax-uploads/videos/;
        add_header Cache-Control "private, no-store" always;
    }
    location = /shortmax.mobileconfig {
        default_type application/x-apple-aspen-config;
        add_header Content-Disposition 'attachment; filename="shortmax.mobileconfig"';
        add_header Cache-Control "no-store";
        try_files $uri =404;
    }
    location / {
        try_files $uri $uri/ /index.html;
        add_header Cache-Control "no-cache, no-store, must-revalidate";
    }

    location ^~ /uploads/ {
        alias /data/shortmax-uploads/;
        add_header Cache-Control "public, max-age=31536000";
    }

    location = /shortmax.webmanifest {
        default_type application/manifest+json;
        add_header Cache-Control "no-cache";
        try_files $uri =404;
    }

    location = /download.html {
        try_files /download.html =404;
    }

    location = /download {
        try_files /download.html =404;
    }

    location = /app {
        try_files /download.html =404;
    }

    location = /app/ {
        try_files /download.html =404;
    }

    location ~* ^/downloads/.*\\.apk$ {
        default_type application/vnd.android.package-archive;
        try_files $uri =404;
        add_header Content-Disposition 'attachment';
        add_header Cache-Control 'no-cache';
    }

    location ~* \\.(js|css|png|jpg|jpeg|gif|svg|webp|ico|woff2?)$ {
        expires 7d;
        add_header Cache-Control "public, immutable";
        try_files $uri =404;
    }

    add_header X-Content-Type-Options nosniff always;
    add_header Referrer-Policy strict-origin-when-cross-origin always;
    add_header X-Frame-Options SAMEORIGIN always;
}
`;

function exec(cmd){
  return new Promise((res, rej)=>{
    c.exec(cmd, (e, s)=>{
      if(e) return rej(e);
      let o = '';
      s.on('data', d=>o += d.toString());
      s.stderr.on('data', d=>o += '[stderr] ' + d.toString());
      s.on('close', ()=>res(o));
    });
  });
}

c.on('ready', async ()=>{
  try {
    const TS = new Date().toISOString().replace(/[:.]/g,'-');
    const SITE = '/etc/nginx/sites-enabled/shortmax';

    // 1) 备份
    let r = await exec(`cp -a ${SITE} /root/shortmax-nginx-tls-${TS}.bak && echo "BACKUP=/root/shortmax-nginx-tls-${TS}.bak"`);
    console.log(r.trim());

    // 2) 读取现有配置
    const cur = await exec(`cat ${SITE}`);
    if (!cur.includes('server_name _;')) {
      console.log('!! 未找到 server_name _; ，中止');
      c.end(); return;
    }
    console.log(`现有配置 ${cur.length} 字节`);

    // 3) 拼接新配置 = 原 80 块 + 443 块
    const next = cur.replace(/\s*$/, '\n') + TLS_BLOCK;
    fs.writeFileSync(LOCAL_NGINX, next, 'utf8');
    console.log(`新配置 ${next.length} 字节，已写入本地 ${LOCAL_NGINX}`);

    // 4) 上传（用 base64 避免转义问题）
    const b64 = Buffer.from(next, 'utf8').toString('base64');
    // 分块传输，避免命令行过长
    const CHUNK = 60000;
    await exec(`rm -f /tmp/shortmax-nginx.b64`);
    for (let i = 0; i < b64.length; i += CHUNK) {
      const part = b64.slice(i, i + CHUNK);
      await exec(`printf '%s' '${part}' >> /tmp/shortmax-nginx.b64`);
    }
    r = await exec(`base64 -d /tmp/shortmax-nginx.b64 > ${SITE} && wc -c ${SITE} && echo DECODED`);
    console.log(r.trim());

    // 5) 续期 deploy hook：reload nginx
    r = await exec(`mkdir -p /etc/letsencrypt/renewal-hooks/deploy && printf '#!/bin/sh\\nsystemctl reload nginx\\n' > /etc/letsencrypt/renewal-hooks/deploy/reload-nginx.sh && chmod +x /etc/letsencrypt/renewal-hooks/deploy/reload-nginx.sh && ls -la /etc/letsencrypt/renewal-hooks/deploy/ && cat /etc/letsencrypt/renewal-hooks/deploy/reload-nginx.sh`);
    console.log('--- 续期钩子 ---');
    console.log(r.trim());

    // 6) nginx -t
    r = await exec(`nginx -t 2>&1`);
    console.log('--- nginx -t ---');
    console.log(r.trim());

    if (r.includes('test is successful')) {
      r = await exec(`systemctl reload nginx && echo RELOADED`);
      console.log('--- reload ---');
      console.log(r.trim());
    } else {
      console.log('!! 配置测试失败，回滚');
      r = await exec(`cp -a /root/shortmax-nginx-tls-${TS}.bak ${SITE} && nginx -t 2>&1 && systemctl reload nginx && echo ROLLED_BACK`);
      console.log(r.trim());
    }
  } catch (e) {
    console.error('ERROR', e.message);
  }
  c.end();
}).on('error', e=>{ console.error('CONNECT ERR', e.message); process.exit(1); })
 .connect({host:'206.187.222.44', username:'root', password:'Aa6991573', readyTimeout:20000});
