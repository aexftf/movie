const fs = require('fs')
const { Client } = require('ssh2')
const client = new Client()
const files = [
  ['public/download.html', '/var/www/shortmax/download.html'],
  ['public/download-qr.png', '/var/www/shortmax/download-qr.png'],
  ['public/shortmax.webmanifest', '/var/www/shortmax/shortmax.webmanifest'],
  ['public/app-icon.svg', '/var/www/shortmax/app-icon.svg'],
  ['android-wrapper/app/build/outputs/apk/debug/app-debug.apk', '/var/www/shortmax/downloads/ShortMax-v1.0.2.apk']
]
client.on('ready', () => client.exec('mkdir -p /var/www/shortmax/downloads', error => {
  if (error) throw error
  client.sftp((sftpError, sftp) => {
    if (sftpError) throw sftpError
    let index = 0
    const next = () => {
      if (index === files.length) { console.log('DOWNLOAD_FILES_PUBLISHED'); client.end(); return }
      const [source, destination] = files[index++]
      sftp.fastPut(source, destination, {}, putError => { if (putError) throw putError; next() })
    }
    next()
  })
})).on('error', error => { console.error(error); process.exit(1) }).connect({
  host:'206.187.222.44', username:'root', password:'29nJDUAcGSZv',
  privateKey:fs.readFileSync('C:/Users/28708/.ssh/id_rsa'), readyTimeout:30000
})
