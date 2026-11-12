const fs = require('fs');
const path = require('path');
const { Client } = require('ssh2');

/**
 * 发布 H5 到 /var/www/shortmax  —— 安全版静态发布脚本
 *
 * 用法：
 *   1) 先构建： node node_modules/@dcloudio/vite-plugin-uni/bin/uni.js build -p h5
 *   2) 再发布： node deploy/publish-static-safe.cjs
 *
 * 为什么不用 publish-h5.cjs：
 *   那个脚本用 `find /var/www/shortmax -mindepth 1 -maxdepth 1 ! -name uploads -exec rm -rf {} +`
 *   → 会连带删掉 downloads/、download.html、图标、shortmax.mobileconfig、.well-known/
 *   （.well-known 被删会导致 Let's Encrypt 续期失败）。**不要再用它。**
 *
 * 本脚本的做法：只精确清理「构建产物目录」assets/ 与 static/，
 * 其余顶层文件/目录一律保留；覆盖 index.html、assets/、static/，
 * 并同步 public/ 下的 shortmax.mobileconfig 与 net-check.html。
 * 发布前会把被覆盖的内容备份到 /root/shortmax-www-<时间戳>/。
 */
const { execFileSync } = require('child_process');
const os = require('os');

const ROOT = 'E:/B/海外短剧app (2)';
const H5_DIR = path.join(ROOT, 'dist/build/h5');
const PUB_DIR = path.join(ROOT, 'public');
const H5_TAR = path.join(ROOT, 'deploy/.tmp-h5-tls.tar.gz');
const PUB_TAR = path.join(ROOT, 'deploy/.tmp-public-tls.tar.gz');

// 发布前自检：构建产物必须存在
if (!fs.existsSync(path.join(H5_DIR, 'index.html'))) {
  console.error(`!! 未找到 ${H5_DIR}/index.html，请先执行构建：`);
  console.error('   node node_modules/@dcloudio/vite-plugin-uni/bin/uni.js build -p h5');
  process.exit(1);
}

console.log('--- 打包构建产物 ---');
// ★ 必须用 Windows 自带的 bsdtar（C:/Windows/System32/tar.exe），不能用 Git Bash 的 GNU tar：
//   GNU tar 会把 "E:\path" 里的盘符当成「远程主机:路径」语法，
//   报 `tar (child): Cannot connect to E: resolve failed`。
//   bsdtar 能正确识别 Windows 绝对路径。
const TAR = 'C:/Windows/System32/tar.exe';
execFileSync(TAR, ['-czf', H5_TAR, '-C', H5_DIR, '.'], { stdio: 'inherit' });
console.log('--- 打包 public 静态文件 ---');
execFileSync(TAR, ['-czf', PUB_TAR, '-C', PUB_DIR, 'shortmax.mobileconfig', 'net-check.html'], { stdio: 'inherit' });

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
  .connect({ host: '206.187.222.44', username: 'root', password: 'Aa6991573', readyTimeout: 60000, keepaliveInterval: 10000 });
