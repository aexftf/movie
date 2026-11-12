const fs=require('fs'),{Client}=require('ssh2');
const source=fs.readFileSync('deploy/publish-payment-guard.cjs','utf8').match(/readFileSync\('([^']+)'/)[1];
const password=fs.readFileSync(source,'utf8').match(/password:\s*'([^']+)'/)[1];
const script=`import json
from pathlib import Path
p=Path('/var/lib/shortmax/payment-config.json')
d=json.loads(p.read_text())
d['secret']='[已配置，展示副本中隐藏]' if d.get('secret') else '[未配置]'
print(json.dumps(d,ensure_ascii=False,indent=2))`;
const quote=s=>"'"+s.replace(/'/g,"'\\''")+"'";
const c=new Client();
c.on('ready',()=>c.exec('python3 -c '+quote(script),(e,s)=>{
 if(e){process.exitCode=1;c.end();return;}
 s.pipe(process.stdout);s.stderr.pipe(process.stderr);s.on('close',code=>{process.exitCode=code;c.end();});
})).on('error',e=>{console.error(e.code||'SSH failed');process.exitCode=1;})
.connect({host:'206.187.222.44',username:'root',password,readyTimeout:30000});
