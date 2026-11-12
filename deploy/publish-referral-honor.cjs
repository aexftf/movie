const fs=require('fs'),{Client}=require('ssh2');
const password=fs.readFileSync('deploy/publish-static-only.cjs','utf8').match(/password:\s*'([^']+)'/)[1];
const c=new Client();
const script=Buffer.from(fs.readFileSync('deploy/patch-referral-honor.py')).toString('base64');
c.on('ready',()=>c.exec(`if pgrep -x ffmpeg >/dev/null; then echo TRANSCODING_ACTIVE; exit 1; fi; echo ${script} | base64 -d | python3 - /var/lib/shortmax/upload-server.py && systemctl restart shortmax-upload && systemctl is-active shortmax-upload`,(e,o)=>{if(e)throw e;o.pipe(process.stdout);o.stderr.pipe(process.stderr);o.on('close',code=>{c.end();process.exitCode=code})})).on('error',e=>{console.error(e.message);process.exitCode=1}).connect({host:'206.187.222.44',username:'root',password,readyTimeout:30000});
