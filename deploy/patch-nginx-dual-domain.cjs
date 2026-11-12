// 步骤4：配置 nginx 支持 dx70.axeb.cn（双域名共用 443 块）
const { Client } = require('ssh2');

const PY = String.raw`
import re, shutil, time, sys

CFG = '/etc/nginx/sites-enabled/shortmax'
BAK = '/root/shortmax-nginx-%d.bak' % int(time.time())
shutil.copy2(CFG, BAK)
print('备份到:', BAK)

src = open(CFG, encoding='utf-8').read()

OLD = """    server_name 38.rqez.cn;

    ssl_certificate     /etc/letsencrypt/live/38.rqez.cn/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/38.rqez.cn/privkey.pem;
    ssl_trusted_certificate /etc/letsencrypt/live/38.rqez.cn/chain.pem;"""

NEW = """    # 两个域名共用此 443 块。nginx 按 SNI 自动选择匹配的证书；
    # 第一个 ssl_certificate 同时充当默认证书（无 SNI 或 SNI 不匹配时使用）。
    server_name dx70.axeb.cn 38.rqez.cn;

    # --- 主域名 dx70.axeb.cn（2026-09-29 签发，到期 2026-12-28）---
    # 刻意用 RSA 而非 ECDSA：RSA 链为
    #   dx70.axeb.cn -> YR1 -> Root YR -> ISRG Root X1
    # ISRG Root X1 自 2016 年起即在各大系统信任库中；
    # 而 ECDSA 链以 ISRG Root X2 结尾，部分老设备（含部分华为鸿蒙）不信任 X2。
    ssl_certificate     /etc/letsencrypt/live/dx70.axeb.cn/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/dx70.axeb.cn/privkey.pem;

    # --- 备用域名 38.rqez.cn（2026-09-28 签发，到期 2026-12-27）---
    ssl_certificate     /etc/letsencrypt/live/38.rqez.cn/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/38.rqez.cn/privkey.pem;

    ssl_trusted_certificate /etc/letsencrypt/live/dx70.axeb.cn/chain.pem;"""

if OLD not in src:
    print('!! 未找到待替换片段，中止')
    sys.exit(1)

src = src.replace(OLD, NEW, 1)

# 更新注释头（443 块上方的说明）
src = src.replace(
    "#  HTTPS (443) — Let's Encrypt, 签发于 2026-09-28, 到期 2026-12-27\n"
    "#  证书路径: /etc/letsencrypt/live/38.rqez.cn/",
    "#  HTTPS (443) — Let's Encrypt 双域名\n"
    "#    dx70.axeb.cn  签发 2026-09-29, 到期 2026-12-28  (RSA, 主用)\n"
    "#    38.rqez.cn    签发 2026-09-28, 到期 2026-12-27  (ECDSA, 备用)",
    1)

open(CFG, 'w', encoding='utf-8').write(src)
print('配置已写入')
`;

(async () => {
  const conn = new Client();
  conn.on('ready', () => {
    // 先把 python 脚本写到服务器
    const b64 = Buffer.from(PY, 'utf8').toString('base64');
    conn.exec(`echo '${b64}' | base64 -d > /root/patch-nginx.py && echo "脚本已写入"`, (err, stream) => {
      if (err) { console.error(err.message); conn.end(); return; }
      let o = '';
      stream.on('data', d => o += d);
      stream.on('close', () => {
        process.stdout.write(o);
        // 执行
        conn.exec(`cd /root && python3 patch-nginx.py && echo "--- nginx -t ---" && nginx -t 2>&1 && echo "--- reload ---" && systemctl reload nginx && echo "reload OK"`, (e2, s2) => {
          if (e2) { console.error(e2.message); conn.end(); return; }
          let o2 = '';
          s2.on('data', d => o2 += d);
          s2.stderr.on('data', d => o2 += '[err] ' + d);
          s2.on('close', () => { process.stdout.write(o2); conn.end(); });
        });
      });
    });
  });
  conn.on('error', e => { console.error('SSH ERROR:', e.message); process.exit(1); });
  conn.connect({ host: '206.187.222.44', username: 'root', password: 'Aa6991573', readyTimeout: 60000, keepaliveInterval: 10000 });
})();
