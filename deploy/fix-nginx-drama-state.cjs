const fs = require('fs')
const { Client } = require('ssh2')

const script = `#!/bin/sh
set -eu
python3 <<'PY'
path = '/etc/nginx/sites-enabled/shortmax'
text = open(path, encoding='utf-8').read()
marker = '    location / {'
block = '''    location = /api/drama-state {
        proxy_pass http://127.0.0.1:3100/api/drama-state;
        proxy_set_header Host $host;
        proxy_read_timeout 60s;
    }

'''
if 'location = /api/drama-state' not in text:
    text = text.replace(marker, block + marker, 1)
    open(path, 'w', encoding='utf-8').write(text)
PY
nginx -t
systemctl reload nginx
echo ROUTE_UPDATED
`

const client = new Client()
client.on('ready', () => client.sftp((error, sftp) => {
  if (error) throw error
  const stream = sftp.createWriteStream('/tmp/fix-nginx-drama-state.sh', { mode: 0o700 })
  stream.on('close', () => client.exec('sh /tmp/fix-nginx-drama-state.sh; rm -f /tmp/fix-nginx-drama-state.sh', (execError, output) => {
    if (execError) throw execError
    output.pipe(process.stdout)
    output.stderr.pipe(process.stderr)
    output.on('close', () => client.end())
  }))
  stream.end(Buffer.from(script))
})).on('error', error => { console.error(error); process.exitCode = 1 }).connect({ host: '206.187.222.44', username: 'root', password: '29nJDUAcGSZv', readyTimeout: 12000 })
