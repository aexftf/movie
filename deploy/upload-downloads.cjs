const fs = require('fs')
const path = require('path')
const { Client } = require('ssh2')

const LOCAL_APK = 'E:/B/海外短剧app (2)/android-wrapper/dist-apk/ShortMax-1.0.5-release.apk'
const LOCAL_HTML = 'E:/B/海外短剧app (2)/public/download.html'
const LOCAL_MC = 'E:/B/海外短剧app (2)/public/shortmax.mobileconfig'

const client = new Client()

function exec(cmd) {
  return new Promise((resolve, reject) => {
    client.exec(cmd, (err, stream) => {
      if (err) return reject(err)
      let out = '', errOut = ''
      stream.on('data', d => out += d)
      stream.stderr.on('data', d => errOut += d)
      stream.on('close', code => resolve({ code, out, errOut }))
    })
  })
}

function put(local, remote, mode) {
  return new Promise((resolve, reject) => {
    client.sftp((err, sftp) => {
      if (err) return reject(err)
      const ws = sftp.createWriteStream(remote, { mode })
      ws.on('close', resolve)
      ws.on('error', reject)
      fs.createReadStream(local).pipe(ws)
    })
  })
}

client.on('ready', async () => {
  try {
    const stamp = new Date().toISOString().replace(/[-:T.]/g, '').slice(0, 14)

    console.log('═══ 1. 服务器现状（改前） ═══')
    let r = await exec('ls -la /var/www/shortmax/ | head -40; echo "~~~ downloads ~~~"; ls -la /var/www/shortmax/downloads/')
    console.log(r.out)

    console.log('═══ 2. 备份被覆盖的文件 ═══')
    r = await exec(`set -e
cd /var/www/shortmax
mkdir -p /root/shortmax-downloads-backup.${stamp}
cp -a download.html /root/shortmax-downloads-backup.${stamp}/ 2>/dev/null || echo "download.html 不存在，跳过"
cp -a shortmax.mobileconfig /root/shortmax-downloads-backup.${stamp}/ 2>/dev/null || echo "shortmax.mobileconfig 不存在，跳过"
cp -a downloads /root/shortmax-downloads-backup.${stamp}/ 2>/dev/null || echo "downloads/ 不存在，跳过"
echo "备份到 /root/shortmax-downloads-backup.${stamp}"
ls -la /root/shortmax-downloads-backup.${stamp}/`)
    console.log(r.out, r.errOut)

    console.log('═══ 3. 上传新 APK + 页面 ═══')
    await put(LOCAL_APK, '/var/www/shortmax/downloads/ShortMax-v1.0.5.apk', 0o644)
    console.log('  uploaded ShortMax-v1.0.5.apk')
    await put(LOCAL_HTML, '/var/www/shortmax/download.html', 0o644)
    console.log('  uploaded download.html')
    await put(LOCAL_MC, '/var/www/shortmax/shortmax.mobileconfig', 0o644)
    console.log('  uploaded shortmax.mobileconfig')

    console.log('═══ 4. 权限与属主 ═══')
    r = await exec('set -e; chown www-data:www-data /var/www/shortmax/download.html /var/www/shortmax/shortmax.mobileconfig /var/www/shortmax/downloads/ShortMax-v1.0.5.apk; chmod 644 /var/www/shortmax/download.html /var/www/shortmax/shortmax.mobileconfig /var/www/shortmax/downloads/ShortMax-v1.0.5.apk; echo OK; ls -la /var/www/shortmax/downloads/; ls -la /var/www/shortmax/download.html /var/www/shortmax/shortmax.mobileconfig')
    console.log(r.out, r.errOut)

    console.log('═══ 5. 校验一致性（sha256） ═══')
    r = await exec('sha256sum /var/www/shortmax/downloads/ShortMax-v1.0.5.apk')
    console.log('远程:', r.out.trim())

    console.log('═══ 6. nginx 语法 ═══')
    r = await exec('nginx -t 2>&1')
    console.log(r.out, r.errOut)

    console.log('═══ 7. 本机侧（服务器自身 loopback）验证 ═══')
    r = await exec(`for p in /download.html /downloads/ShortMax-v1.0.5.apk /shortmax.mobileconfig; do
  printf "%-42s " "$p"
  curl -s -o /dev/null -w "HTTP %{http_code}  %{size_download} bytes\\n" -H "Host: 38.rqez.cn" "http://127.0.0.1$p"
done
echo "--- 页面内的 APK 链接 ---"
grep -o 'downloads/[^"]*' /var/www/shortmax/download.html | head
echo "--- mobileconfig 里的 URL ---"
grep -o 'http://[^<]*pages/index/index' /var/www/shortmax/shortmax.mobileconfig`)
    console.log(r.out, r.errOut)

    console.log('DONE')
  } catch (e) {
    console.error('FAILED:', e.message)
    process.exitCode = 1
  } finally {
    client.end()
  }
}).on('error', e => { console.error('SSH error:', e.message); process.exitCode = 1 })
  .connect({
    host: '206.187.222.44',
    username: 'root',
    password: 'Aa6991573',
    readyTimeout: 60000,
    keepaliveInterval: 10000,
  })
