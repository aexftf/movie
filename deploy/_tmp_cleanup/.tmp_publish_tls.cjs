const fs = require('fs');
const path = require('path');
const { Client } = require('ssh2');

const ROOT = 'E:/B/海外短剧app (2)';
const H5_TAR = path.join(ROOT, 'deploy/.tmp-h5-tls.tar.gz');
const PUB_TAR = path.join(ROOT, 'deploy/.tmp-public-tls.tar.gz');

/**
 * 发布 H5 到 /var/www/shortmax
 * 关键：不用 `find ... ! -name uploads -exec rm -rf`（会误删 downloads/、download.html、
 *       图标、mobileconfig、.well-known）。改为「只精确清理构建产物目录」。
 * 保留（绝不删）：
 *   .well-known/  uploads/  downloads/  download.html  download-qr.png
 *   shortmax.webmanifest  app-icon.svg  app-icon-*.png  shortmax.mobileconfig  net-check.html
 *   （download / app / app/ 是 nginx location 别名，无实体文件，不需保留）
 * 覆盖（来自构建产物）：index.html  assets/  static/
 */
const DEPLOY_CMD = `
set -e
TS=$(date +%Y%m%d-%H%M%S)
SITE=/var/www/shortmax
BAK=/root/shortmax-www-$TS
echo "备份到 $BAK ..."
mkdir -p "$BAK"
# 只备份将被覆盖/清理的内容（assets/static/index.html），保留清单里的不动
cp -a "$SITE/index.html" "$BAK/" 2>/dev/null || true
[ -d "$SITE/assets" ] && cp -a "$SITE/assets" "$BAK/" || true
[ -d "$SITE/static" ] && cp -a "$SITE/static" "$BAK/" || true
echo "备份完成: $(du -sh "$BAK" | cut -f1)"

echo "--- 清理旧构建产物（只删 assets/ 与 static/）---"
rm -rf "$SITE/assets" "$SITE/static"

echo "--- 解包新 H5 ---"
tar -xzf /tmp/shortmax-h5-tls.tar.gz -C "$SITE"

echo "--- 更新 public 静态文件（mobileconfig / net-check）---"
tar -xzf /tmp/shortmax-public-tls.tar.gz -C "$SITE"

echo "--- 修正属主 ---"
chown -R www-data:www-data "$SITE"

echo "--- nginx 校验并重载 ---"
nginx -t
systemctl reload nginx

echo "--- 关键文件在位检查 ---"
for f in index.html download.html download-qr.png shortmax.webmanifest app-icon.svg \\
         app-icon-192.png app-icon-ios.png shortmax.mobileconfig net-check.html; do
  if [ -e "$SITE/$f" ]; then echo "  OK   $f"; else echo "  MISS $f"; fi
done
for d in assets static downloads uploads .well-known; do
  if [ -d "$SITE/$d" ]; then echo "  OK   $d/  ($(find "$SITE/$d" -type f | wc -l) 文件)"; else echo "  MISS $d/"; fi
done
echo "PUBLISHED"
`;

const client = new Client();
client.on('ready', () => {
  client.sftp((err, sftp) => {
    if (err) { console.error('SFTP ERR', err); process.exit(1); }
    const targets = [
      [H5_TAR, '/tmp/shortmax-h5-tls.tar.gz'],
      [PUB_TAR, '/tmp/shortmax-public-tls.tar.gz'],
    ];
    let i = 0;
    const next = () => {
      if (i >= targets.length) return runDeploy();
      const [local, remote] = targets[i++];
      const ws = sftp.createWriteStream(remote);
      ws.on('close', () => { console.log(`上传完成: ${path.basename(local)} → ${remote}`); next(); });
      ws.on('error', e => { console.error('上传失败', e); process.exit(1); });
      fs.createReadStream(local).pipe(ws);
    };
    const runDeploy = () => {
      console.log('--- 执行部署 ---');
      client.exec(DEPLOY_CMD, (e, out) => {
        if (e) { console.error('EXEC ERR', e); process.exit(1); }
        out.on('data', d => process.stdout.write(d.toString()));
        out.stderr.on('data', d => process.stdout.write('[stderr] ' + d.toString()));
        out.on('close', () => { client.end(); });
      });
    };
    next();
  });
}).on('error', e => { console.error('CONNECT ERR', e); process.exit(1); })
  .connect({ host: '38.76.188.30', username: 'root', password: 'Aa6991573', readyTimeout: 60000, keepaliveInterval: 10000 });
