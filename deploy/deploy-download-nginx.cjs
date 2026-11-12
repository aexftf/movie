const { Client } = require('ssh2')
const fs = require('fs')
const c = new Client()
c.on('ready', () => c.sftp((error, sftp) => { if (error) throw error; const stream=sftp.createWriteStream('/tmp/nginx-shortmax.conf'); stream.on('close',()=>c.exec("set -e; cp /tmp/nginx-shortmax.conf /etc/nginx/sites-enabled/shortmax; nginx -t; systemctl reload nginx; rm -f /tmp/nginx-shortmax.conf; echo NGINX_UPDATED",(e,o)=>{if(e)throw e;o.pipe(process.stdout);o.stderr.pipe(process.stderr);o.on('close',()=>c.end())})); fs.createReadStream('deploy/nginx-shortmax.conf').pipe(stream) })).on('error',e=>{console.error(e);process.exit(1)}).connect({host:'206.187.222.44',username:'root',password:'29nJDUAcGSZv',privateKey:fs.readFileSync('C:/Users/28708/.ssh/id_rsa'),readyTimeout:30000})
