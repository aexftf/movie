const fs = require('fs');
const { Client } = require('ssh2');

const APK_LOCAL = 'E:/B/海外短剧app (2)/android-wrapper/dist-apk/ShortMax-1.0.7-release.apk';
const HTML_LOCAL = 'E:/B/海外短剧app (2)/public/download.html';

const DEPLOY_CMD = `
set -e
SITE=/var/www/shortmax
TS=$(date +%Y%m%d-%H%M%S)

echo "--- 备份 download.html ---"
cp -a "$SITE/download.html" /root/download.html.$TS.bak
echo "备份: /root/download.html.$TS.bak"

echo "--- 放置新版 APK ---"
mv /tmp/ShortMax-1.0.7.apk "$SITE/downloads/ShortMax-v1.0.7.apk"
mv /tmp/download.html.new "$SITE/download.html"
chown www-data:www-data "$SITE/downloads/ShortMax-v1.0.7.apk" "$SITE/download.html"
chmod 644 "$SITE/downloads/ShortMax-v1.0.7.apk" "$SITE/download.html"

echo "--- nginx 校验 ---"
nginx -t && systemctl reload nginx

echo "--- downloads/ 现状 ---"
ls -la "$SITE/downloads/"

echo "--- APK 完整性（服务器侧 sha256）---"
sha256sum "$SITE/downloads/ShortMax-v1.0.7.apk"

echo "--- 下载页版本号 ---"
grep -o 'ShortMax-v1\\.0\\.[0-9]\\.apk' "$SITE/download.html" | head -1
grep -o '版本 1\\.0\\.[0-9]' "$SITE/download.html" | head -1
echo DEPLOYED
`;

const client = new Client();
client.on('ready', () => {
  client.sftp((err, sftp) => {
    if (err) { console.error('SFTP ERR', err); process.exit(1); }
    const jobs = [
      [APK_LOCAL, '/tmp/ShortMax-1.0.7.apk'],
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
  .connect({ host: '38.76.188.30', username: 'root', password: 'Aa6991573', readyTimeout: 60000, keepaliveInterval: 10000 });
