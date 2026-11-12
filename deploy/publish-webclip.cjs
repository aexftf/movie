const fs=require('fs'),{Client}=require('ssh2');
const password=fs.readFileSync('deploy/publish-static-only.cjs','utf8').match(/password:\s*'([^']+)'/)[1];
const c=new Client();
const py=`from pathlib import Path
import shutil,time,subprocess,plistlib
profile=plistlib.loads(Path('/tmp/shortmax.mobileconfig').read_bytes())
assert profile['PayloadContent'][0]['PayloadType']=='com.apple.webClip.managed'
p=Path('/etc/nginx/sites-enabled/shortmax').resolve()
bad=Path('/etc/nginx/sites-enabled/shortmax.before-webclip-1790059098')
if bad.exists():shutil.move(str(bad),'/tmp/shortmax.before-webclip-1790059098')
s=p.read_text()
block='''    location = /shortmax.mobileconfig {
        default_type application/x-apple-aspen-config;
        add_header Content-Disposition 'attachment; filename="shortmax.mobileconfig"';
        add_header Cache-Control "no-store";
        try_files $uri =404;
    }
'''
if 'location = /shortmax.mobileconfig' not in s:
    assert '    location / {' in s
    shutil.copy2(p,'/tmp/nginx-before-webclip-'+str(int(time.time())))
    p.write_text(s.replace('    location / {',block+'    location / {',1))
    if subprocess.run(['nginx','-t']).returncode:
        p.write_text(s)
        raise RuntimeError('nginx check failed; restored')
root=Path('/var/www/shortmax')
shutil.copy2(root/'download.html',Path('/tmp')/('download-before-webclip-'+str(int(time.time()))+'.html'))
for name in ['shortmax.mobileconfig','download.html','app-icon-ios.png']:shutil.copy2(Path('/tmp')/name,root/name)
subprocess.run(['systemctl','reload','nginx'],check=True)
print('WEBCLIP_PUBLISHED')
`;
c.on('ready',()=>c.sftp(async(e,f)=>{if(e)throw e;try{for(const name of ['shortmax.mobileconfig','download.html','app-icon-ios.png'])await new Promise((resolve,reject)=>f.fastPut('public/'+name,'/tmp/'+name,e=>e?reject(e):resolve()));c.exec('echo '+Buffer.from(py).toString('base64')+' | base64 -d | python3',(e,o)=>{if(e)throw e;o.pipe(process.stdout);o.stderr.pipe(process.stderr);o.on('close',code=>{c.end();process.exitCode=code})})}catch(e){console.error(e.message);c.end();process.exitCode=1}})).on('error',e=>{console.error(e.message);process.exitCode=1}).connect({host:'206.187.222.44',username:'root',password,readyTimeout:30000});
