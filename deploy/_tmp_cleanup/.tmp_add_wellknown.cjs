const {Client} = require('ssh2');
const c = new Client();
const CONF = '/etc/nginx/sites-enabled/shortmax';
const MARK = '# --- ACME HTTP-01 challenge (Let\'s Encrypt) ---';
const BLOCK = `${MARK}
    location ^~ /.well-known/acme-challenge/ {
        root /var/www/shortmax;
        default_type text/plain;
        try_files $uri =404;
    }
    location ^~ /.well-known/ {
        root /var/www/shortmax;
        try_files $uri =404;
    }
`;

c.on('ready', () => {
  // 1) 备份
  const ts = new Date().toISOString().replace(/[:.]/g, '-');
  c.exec(`cp ${CONF} /root/shortmax-nginx-${ts}.bak && echo "备份: /root/shortmax-nginx-${ts}.bak"`, (e, s) => {
    s.on('data', d => process.stdout.write(d.toString()));
    s.on('close', () => {
      // 2) 检查是否已存在，不存在则在 server_name 行后插入
      c.exec(`grep -q 'acme-challenge' ${CONF} && echo 'ALREADY_EXISTS' || echo 'NEED_INSERT'`, (e2, s2) => {
        let out = '';
        s2.on('data', d => out += d.toString());
        s2.on('close', () => {
          if (out.includes('ALREADY_EXISTS')) { console.log('已存在，跳过插入'); c.end(); return; }
          const b64 = Buffer.from(BLOCK).toString('base64');
          const cmd = `python3 - <<'PYEOF'
import io
conf = "${CONF}"
block = __import__('base64').b64decode("${b64}").decode()
src = io.open(conf, encoding='utf-8').read()
anchor = "server_name _;"
i = src.index(anchor) + len(anchor)
new = src[:i] + "\\n\\n" + block + "\\n" + src[i:]
io.open(conf, 'w', encoding='utf-8').write(new)
print("已插入 .well-known 配置")
PYEOF
echo '--- 插入后前 30 行 ---'
head -30 ${CONF}
echo '--- nginx -t ---'
nginx -t 2>&1`;
          c.exec(cmd, (e3, s3) => {
            if (e3) { console.error('插入失败', e3); c.end(); return; }
            s3.on('data', d => process.stdout.write(d.toString()));
            s3.stderr.on('data', d => process.stdout.write('[err] ' + d.toString()));
            s3.on('close', () => {
              c.exec('systemctl reload nginx && echo RELOADED', (e4, s4) => {
                if (!e4) { s4.on('data', d => process.stdout.write(d.toString())); }
                s4.on('close', () => c.end());
              });
            });
          });
        });
      });
    });
  });
}).on('error', e => { console.error(e.message); process.exit(1); })
  .connect({ host: '38.76.188.30', username: 'root', password: 'Aa6991573', readyTimeout: 20000 });
