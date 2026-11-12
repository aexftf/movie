const fs = require('fs');
const { Client } = require('ssh2');

/**
 * 发布 APK 到服务器并更新下载页。
 *
 * 用法：
 *   node deploy/deploy-apk.cjs 1.0.7
 *
 * 做的事：
 *   1) 上传 android-wrapper/dist-apk/ShortMax-<VER>-release.apk
 *   2) 上传 public/download.html（版本号引用需已改成同一版本）
 *   3) 备份旧 download.html 到 /root/download.html.<ts>.bak
 *   4) 放到 /var/www/shortmax/downloads/ShortMax-v<VER>.apk，属主 www-data，644
 *   5) nginx -t + reload
 *   6) 打印服务器侧 sha256（应与本地一致）
 *
 * 注意：**不删除任何旧版本 APK**。老用户/老链接仍可下载，
 *       删旧版本请单独确认后手工处理。
 */
const VER = process.argv[2];
if (!VER || !/^\d+\.\d+\.\d+$/.test(VER)) {
  console.error('用法: node deploy/deploy-apk.cjs <版本号，如 1.0.7>');
  process.exit(1);
}

const ROOT = 'E:/B/海外短剧app (2)';
const APK_LOCAL = `${ROOT}/android-wrapper/dist-apk/ShortMax-${VER}-release.apk`;
const HTML_LOCAL = `${ROOT}/public/download.html`;

for (const f of [APK_LOCAL, HTML_LOCAL]) {
  if (!fs.existsSync(f)) {
    console.error(`!! 文件不存在: ${f}`);
    if (f === APK_LOCAL) console.error('   请先构建：cmd //c D:\\android-build-tools\\build-apk.bat');
    process.exit(1);
  }
}

// 自检：download.html 里的版本号必须与要发布的版本一致
const html = fs.readFileSync(HTML_LOCAL, 'utf8');
if (!html.includes(`ShortMax-v${VER}.apk`)) {
  console.error(`!! public/download.html 里找不到 "ShortMax-v${VER}.apk"，版本号未同步，先改下载页`);
  process.exit(1);
}

const DEPLOY_CMD = `
set -e
SITE=/var/www/shortmax
TS=$(date +%Y%m%d-%H%M%S)

echo "--- 备份 download.html ---"
cp -a "$SITE/download.html" /root/download.html.$TS.bak
echo "备份: /root/download.html.$TS.bak"

echo "--- 放置新版 APK ---"
mv /tmp/ShortMax-${VER}.apk "$SITE/downloads/ShortMax-v${VER}.apk"
mv /tmp/download.html.new "$SITE/download.html"
chown www-data:www-data "$SITE/downloads/ShortMax-v${VER}.apk" "$SITE/download.html"
chmod 644 "$SITE/downloads/ShortMax-v${VER}.apk" "$SITE/download.html"

echo "--- nginx 校验 ---"
nginx -t && systemctl reload nginx

echo "--- downloads/ 现状 ---"
ls -la "$SITE/downloads/"

echo "--- APK 完整性（服务器侧 sha256）---"
sha256sum "$SITE/downloads/ShortMax-v${VER}.apk"
echo DEPLOYED
`;

const client = new Client();
client.on('ready', () => {
  client.sftp((err, sftp) => {
    if (err) { console.error('SFTP ERR', err); process.exit(1); }
    const jobs = [
      [APK_LOCAL, `/tmp/ShortMax-${VER}.apk`],
      [HTML_LOCAL, '/tmp/download.html.new'],
    ];
    let i = 0;
    const next = () => {
      if (i >= jobs.length) return run();
      const [local, remote] = jobs[i++];
      const ws = sftp.createWriteStream(remote);
      ws.on('close', () => { console.log(`上传: ${local.split('/').pop()} → ${remote}`); next(); });
      ws.on('error', e => { console.error('上传失败', e); process.exit(1); });
      fs.createReadStream(local).pipe(ws);
    };
    const run = () => {
      client.exec(DEPLOY_CMD, (e, out) => {
        if (e) { console.error('EXEC ERR', e); process.exit(1); }
        out.on('data', d => process.stdout.write(d.toString()));
        out.stderr.on('data', d => process.stdout.write('[stderr] ' + d.toString()));
        out.on('close', () => client.end());
      });
    };
    next();
  });
}).on('error', e => { console.error('CONNECT ERR', e); process.exit(1); })
  .connect({ host: '206.187.222.44', username: 'root', password: 'Aa6991573', readyTimeout: 60000, keepaliveInterval: 10000 });
