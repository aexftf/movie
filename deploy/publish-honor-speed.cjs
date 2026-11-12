const fs=require('fs'),{Client}=require('ssh2');
const password=fs.readFileSync('deploy/publish-static-only.cjs','utf8').match(/password:\s*'([^']+)'/)[1];
const py=`from pathlib import Path
import ast,shutil,time,subprocess
p=Path('/var/lib/shortmax/upload-server.py')
s=p.read_text()
old='requested = min(max(0, float(requested)), WATCH_REWARD_PER_SETTLEMENT)'
new="requested = min(max(0, float(requested)), 5 if user.get('memberLevel') == 'honor' else WATCH_REWARD_PER_SETTLEMENT)"
assert old in s or new in s
s=s.replace(old,new)
t=ast.parse(s)
nodes=[n for n in t.body if (isinstance(n,ast.FunctionDef) and n.name=='calculate_watch_earning') or (isinstance(n,ast.Assign) and any(isinstance(x,ast.Name) and x.id in ('WATCH_REWARD_PER_SETTLEMENT','DAILY_WATCH_CAPS') for x in n.targets))]
ns={}
exec(compile(ast.Module(body=nodes,type_ignores=[]),'test','exec'),ns)
f=ns['calculate_watch_earning']
u={'memberLevel':'honor','todayEarnings':0,'watchEarnings':0}
for i in range(100):
    a,_=f(u,5);assert a==5;u['todayEarnings']+=a;u['watchEarnings']+=a
assert u['todayEarnings']==500 and f(u,5)[0]==0
assert f({'memberLevel':'honor','todayEarnings':498},5)[0]==2
for level in ('gold','diamond','experience'):
    assert f({'memberLevel':level},5)[0]==1
assert f({'memberLevel':'none'},5)[0]==0.5
print('SETTLEMENT_TESTS_OK_100_TICKS_500_OTHER_LEVELS_UNCHANGED')
if s!=p.read_text():
    # Do not interrupt ongoing uploads or transcoding.
    if subprocess.run(['pgrep','-x','ffmpeg'],capture_output=True).returncode==0:raise RuntimeError('Transcoding active; retry in idle window')
    shutil.copy2(p,str(p)+'.before-honor-speed-'+str(int(time.time())))
    p.write_text(s)
    subprocess.run(['systemctl','restart','shortmax-upload'],check=True)
subprocess.run(['systemctl','is-active','shortmax-upload'],check=True)
`;
const c=new Client();c.on('ready',()=>c.exec('echo '+Buffer.from(py).toString('base64')+' | base64 -d | python3',(e,o)=>{if(e)throw e;o.pipe(process.stdout);o.stderr.pipe(process.stderr);o.on('close',code=>{c.end();process.exitCode=code})})).on('error',e=>{console.error(e.message);process.exitCode=1}).connect({host:'206.187.222.44',username:'root',password,readyTimeout:30000});
