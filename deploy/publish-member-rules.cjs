const {Client}=require('ssh2')
const c=new Client()
const py=`from pathlib import Path
targets=list(Path('/var/lib/shortmax').rglob('upload-server.py'))+list(Path('/var/www').rglob('upload-server.py'))
p=targets[0]
s=p.read_text()
s=s.replace("DAILY_WATCH_CAPS = {'none': 0.5, 'silver': 100, 'gold': 100, 'diamond': 150}", "DAILY_WATCH_CAPS = {'none': 0.5, 'silver': 100, 'gold': 100, 'diamond': 150, 'experience': 15, 'honor': 150}")
s=s.replace("if level not in ('gold', 'diamond'):", "if level not in ('experience', 'gold', 'diamond', 'honor'):")
s=s.replace("if body.get('memberLevel') in ('none', 'gold', 'diamond'):", "if body.get('memberLevel') in ('none', 'experience', 'gold', 'diamond', 'honor'):")
p.write_text(s)
`
const encoded=Buffer.from(py).toString('base64')
c.on('ready',()=>c.exec(`echo ${encoded} | base64 -d > /tmp/member-rules.py && python3 /tmp/member-rules.py && systemctl restart shortmax-upload.service && echo MEMBER_RULES_PUBLISHED`,(e,o)=>{if(e)throw e;o.pipe(process.stdout);o.stderr.pipe(process.stderr);o.on('close',()=>c.end())})).on('error',e=>{console.error(e);process.exitCode=1}).connect({host:'206.187.222.44',username:'root',password:'29nJDUAcGSZv',readyTimeout:60000,keepaliveInterval:10000})
