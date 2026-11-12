const fs = require('fs')
const { Client } = require('ssh2')

const client = new Client()
const uploads = [
  ['deploy/upload-server.py', '/tmp/shortmax-upload-server.py'],
  ['deploy/nginx-shortmax.conf', '/tmp/shortmax-nginx.conf']
]

client.on('ready', () => client.sftp((error, sftp) => {
  if (error) throw error
  let index = 0
  const next = () => {
    if (index < uploads.length) {
      const [source, target] = uploads[index++]
      sftp.fastPut(source, target, {}, putError => {
        if (putError) throw putError
        next()
      })
      return
    }
    const command = "set -e; python3 -m py_compile /tmp/shortmax-upload-server.py; install -o root -g root -m 644 /tmp/shortmax-upload-server.py /var/lib/shortmax/upload-server.py; install -o root -g root -m 644 /tmp/shortmax-nginx.conf /etc/nginx/sites-enabled/shortmax; nginx -t; systemctl reload nginx; systemctl restart shortmax-upload.service; sleep 2; test \"$(systemctl is-active shortmax-upload.service)\" = active; curl -fsS http://127.0.0.1:3100/api/users >/dev/null; rm -f /tmp/shortmax-upload-server.py /tmp/shortmax-nginx.conf; echo ACCOUNT_SYSTEM_PUBLISHED"
    client.exec(command, (execError, stream) => {
      if (execError) throw execError
      stream.pipe(process.stdout)
      stream.stderr.pipe(process.stderr)
      stream.on('close', code => { client.end(); if (code) process.exitCode = code })
    })
  }
  next()
})).on('error', error => { console.error(error); process.exit(1) }).connect({
  host: '206.187.222.44', username: 'root', password: '29nJDUAcGSZv',
  privateKey: fs.existsSync('C:/Users/28708/.ssh/id_rsa') ? fs.readFileSync('C:/Users/28708/.ssh/id_rsa') : undefined,
  readyTimeout: 60000, keepaliveInterval: 10000
})
