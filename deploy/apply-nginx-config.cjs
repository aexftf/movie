// 上传并应用重构后的 nginx 配置（snippet + 主配置）
const { Client } = require('ssh2');
const fs = require('fs');
const path = require('path');

const LOCAL_SNIP = 'E:/B/海外短剧app (2)/deploy/nginx-shortmax-site.conf';
const LOCAL_MAIN = 'E:/B/海外短剧app (2)/deploy/nginx-shortmax-main.conf';
const REMOTE_SNIP = '/etc/nginx/snippets/shortmax-site.conf';
const REMOTE_MAIN = '/etc/nginx/sites-enabled/shortmax';

const conn = new Client();
conn.on('ready', () => {
  conn.sftp((err, sftp) => {
    if (err) { console.error('SFTP ERR:', err.message); conn.end(); return; }

    const stamp = Math.floor(Date.now() / 1000);

    // 1) 备份现有主配置
    conn.exec(`cp ${REMOTE_MAIN} /root/shortmax-nginx-${stamp}.bak && echo "备份: /root/shortmax-nginx-${stamp}.bak"`,
      (e, s) => {
        if (e) { console.error(e.message); conn.end(); return; }
        let o = ''; s.on('data', d => o += d);
        s.on('close', () => {
          process.stdout.write(o);

          // 2) 上传 snippet
          sftp.fastPut(LOCAL_SNIP, REMOTE_SNIP, (e1) => {
            if (e1) { console.error('上传 snippet 失败:', e1.message); conn.end(); return; }
            console.log('snippet 已上传');

            // 3) 上传主配置
            sftp.fastPut(LOCAL_MAIN, REMOTE_MAIN, (e2) => {
              if (e2) { console.error('上传主配置失败:', e2.message); conn.end(); return; }
              console.log('主配置已上传');

              // 4) 语法检查 + reload
              const cmd = [
                'chmod 644 ' + REMOTE_SNIP + ' ' + REMOTE_MAIN,
                'echo "--- nginx -t ---"',
                'nginx -t 2>&1',
                'echo "--- restart ---"',
                'systemctl restart nginx && echo "restart OK"',
                'sleep 2',
                'systemctl is-active nginx',
                'echo "--- SNI 证书选择测试 ---"',
                'for sni in dx70.axeb.cn 38.rqez.cn other.example.com; do',
                '  printf "SNI=%-26s -> " "$sni"',
                '  echo | openssl s_client -connect 127.0.0.1:443 -servername "$sni" 2>/dev/null | openssl x509 -noout -subject 2>/dev/null | sed "s/subject=//"',
                'done',
              ].join('\n');

              conn.exec(cmd, (e3, s3) => {
                if (e3) { console.error(e3.message); conn.end(); return; }
                let o3 = '';
                s3.on('data', d => o3 += d);
                s3.stderr.on('data', d => o3 += '[err] ' + d);
                s3.on('close', () => { process.stdout.write(o3); conn.end(); });
              });
            });
          });
        });
      });
  });
});
conn.on('error', e => { console.error('SSH ERROR:', e.message); process.exit(1); });
conn.connect({ host: '206.187.222.44', username: 'root', password: 'Aa6991573', readyTimeout: 60000, keepaliveInterval: 10000 });
