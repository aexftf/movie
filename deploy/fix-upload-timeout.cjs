const fs=require('fs'),{Client}=require('ssh2')
const password=fs.readFileSync('deploy/publish-static-only.cjs','utf8').match(/password:\s*'([^']+)'/)[1]
const c=new Client()
c.on('ready',()=>c.sftp((e,s)=>{
 if(e)throw e
 s.fastPut('deploy/nginx-shortmax.conf','/tmp/shortmax-upload-timeout.conf',e=>{
  if(e)throw e
  c.exec('set -e; cp /etc/nginx/sites-enabled/shortmax /tmp/shortmax-before-upload-timeout.conf; cp /tmp/shortmax-upload-timeout.conf /etc/nginx/sites-enabled/shortmax; if nginx -t; then nginx -s reload; else cp /tmp/shortmax-before-upload-timeout.conf /etc/nginx/sites-enabled/shortmax; exit 1; fi; date -u; systemctl is-active shortmax-upload.service', (e,o)=>{if(e)throw e;o.pipe(process.stdout);o.stderr.pipe(process.stderr);o.on('close',code=>{c.end();process.exitCode=code})})
 })
})).on('error',e=>{console.error(e.message);process.exitCode=1}).connect({host:'206.187.222.44',username:'root',password,readyTimeout:30000})
