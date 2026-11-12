const fs=require('fs'),{Client}=require('ssh2');
const password=fs.readFileSync('deploy/publish-static-only.cjs','utf8').match(/password:\s*'([^']+)'/)[1];
const py=`from pathlib import Path
import ast
s=Path('/var/lib/shortmax/upload-server.py').read_text()
assert "if body.get('memberLevel') in ('none', 'experience', 'gold', 'diamond', 'honor'):" in s
t=ast.parse(s)
n=next(n for n in t.body if isinstance(n,ast.Assign) and any(isinstance(x,ast.Name) and x.id=='DAILY_WATCH_CAPS' for x in n.targets))
c=ast.literal_eval(n.value)
assert c['experience']==15 and c['honor']==500
print('SERVER_ACCEPTS_EXPERIENCE_AND_HONOR; CAPS_15_500_OK')
`;
const c=new Client();c.on('ready',()=>c.exec('echo '+Buffer.from(py).toString('base64')+' | base64 -d | python3',(e,o)=>{if(e)throw e;o.pipe(process.stdout);o.stderr.pipe(process.stderr);o.on('close',code=>{c.end();process.exitCode=code})})).on('error',e=>{console.error(e.message);process.exitCode=1}).connect({host:'206.187.222.44',username:'root',password,readyTimeout:30000});
