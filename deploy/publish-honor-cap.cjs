const fs=require('fs'),{Client}=require('ssh2');
const password=fs.readFileSync('deploy/publish-static-only.cjs','utf8').match(/password:\s*'([^']+)'/)[1];
const py=`from pathlib import Path
import ast,shutil,time
p=Path('/var/lib/shortmax/upload-server.py')
s=p.read_text()
tree=ast.parse(s)
node=next(n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='DAILY_WATCH_CAPS' for t in n.targets))
caps=ast.literal_eval(node.value)
assert caps['gold']==100 and caps['diamond']==150
caps['honor']=500
lines=s.splitlines(True)
lines[node.lineno-1:node.end_lineno]=['DAILY_WATCH_CAPS = '+repr(caps)+'\\n']
new=''.join(lines)
compile(new,str(p),'exec')
shutil.copy2(p,str(p)+'.before-honor-'+str(int(time.time())))
p.write_text(new)
print('HONOR_CAP',caps['honor'])
`;
const c=new Client();c.on('ready',()=>c.exec('echo '+Buffer.from(py).toString('base64')+' | base64 -d | python3 && systemctl restart shortmax-upload && systemctl is-active shortmax-upload',(e,o)=>{if(e)throw e;o.pipe(process.stdout);o.stderr.pipe(process.stderr);o.on('close',code=>{c.end();process.exitCode=code})})).on('error',e=>{console.error(e.message);process.exitCode=1}).connect({host:'206.187.222.44',username:'root',password,readyTimeout:30000});
