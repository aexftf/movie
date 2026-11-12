const fs=require('fs'),{Client}=require('ssh2');
const password=fs.readFileSync('deploy/publish-static-only.cjs','utf8').match(/password:\s*'([^']+)'/)[1];
const c=new Client();
const script=Buffer.from(fs.readFileSync('deploy/verify-access-live.py')).toString('base64');
const command=`ls -l /data/shortmax-uploads/videos/1789397036369-_01.mp4 /data/shortmax-uploads/videos/1789704900059-_01.mp4; echo ${script} | base64 -d | python3`;
c.on('ready',()=>c.exec(command,(e,o)=>{if(e)throw e;o.pipe(process.stdout);o.stderr.pipe(process.stderr);o.on('close',code=>{c.end();process.exitCode=code})})).on('error',e=>{console.error(e.message);process.exitCode=1}).connect({host:'206.187.222.44',username:'root',password,readyTimeout:30000});
