const fs = require('fs')
const {Client} = require('ssh2')
const source = fs.readFileSync('deploy/publish-static-only.cjs', 'utf8')
const password = source.match(/password:\s*'([^']+)'/)[1]
const client = new Client()
client.on('ready', () => client.sftp((err, sftp) => {
  if (err) throw err
  console.log('Connected; uploading bundle')
  sftp.fastPut('deploy/shortmax-payout-admin.tar.gz', '/tmp/shortmax-payout-admin.tar.gz', {concurrency: 1, chunkSize: 8192}, err => {
    if (err) throw err
    client.exec('set -e; tar -tzf /tmp/shortmax-payout-admin.tar.gz >/dev/null; cp /var/www/shortmax/index.html /tmp/shortmax-before-payout-index.html; tar -xzf /tmp/shortmax-payout-admin.tar.gz -C /var/www/shortmax; echo PAYOUT_PUBLISHED', (err, stream) => {
      if (err) throw err
      stream.pipe(process.stdout); stream.stderr.pipe(process.stderr)
      stream.on('close', code => {client.end(); process.exitCode = code})
    })
  })
})).on('error', err => {console.error(err.message); process.exitCode=1}).connect({host:'206.187.222.44',username:'root',password,readyTimeout:60000,keepaliveInterval:20000,keepaliveCountMax:12})
