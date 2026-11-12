const fs=require('fs'),{Client}=require('ssh2');
const password=fs.readFileSync('deploy/publish-static-only.cjs','utf8').match(/password:\s*'([^']+)'/)[1];
const c=new Client();c.on('ready',()=>c.exec('python3 -',(e,s)=>{if(e)throw e;s.pipe(process.stdout);s.stderr.pipe(process.stderr);s.end(fs.readFileSync('deploy/audit-video-space.py'));s.on('close',code=>{c.end();process.exitCode=code})})).on('error',e=>{console.error(e.message);process.exitCode=1}).connect({host:'206.187.222.44',username:'root',password,readyTimeout:30000});
