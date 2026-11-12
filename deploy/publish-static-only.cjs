const fs = require('fs')
const { Client } = require('ssh2')

const archive = process.argv[2] || 'shortmax-h5-latest.tar.gz'
const client = new Client()
client.on('ready', () => client.sftp((error, sftp) => {
  if (error) throw error
  const upload = sftp.createWriteStream('/tmp/shortmax-h5-static.tar.gz')
  upload.on('close', () => client.exec(
    "set -e; find /var/www/shortmax -mindepth 1 -maxdepth 1 ! -name uploads ! -name downloads ! -name download.html ! -name download-qr.png ! -name shortmax.webmanifest ! -name app-icon.svg -exec rm -rf {} +; tar -xzf /tmp/shortmax-h5-static.tar.gz -C /var/www/shortmax; nginx -t; systemctl reload nginx; rm -f /tmp/shortmax-h5-static.tar.gz; echo STATIC_PUBLISHED",
    (execError, output) => {
      if (execError) throw execError
      output.pipe(process.stdout)
      output.stderr.pipe(process.stderr)
      output.on('close', () => client.end())
    }
  ))
  fs.createReadStream(archive).pipe(upload)
})).on('error', error => { console.error(error); process.exitCode = 1 }).connect({ host: '206.187.222.44', username: 'root', password: 'Aa6991573', privateKey: fs.existsSync('C:/Users/28708/.ssh/id_rsa') ? fs.readFileSync('C:/Users/28708/.ssh/id_rsa') : undefined, readyTimeout: 60000, keepaliveInterval: 10000 })
