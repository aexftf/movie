const fs=require('fs'),{Client}=require('ssh2');
const password=fs.readFileSync('deploy/publish-static-only.cjs','utf8').match(/password:\s*'([^']+)'/)[1];
const c=new Client();c.on('ready',()=>c.exec('systemctl status shortmax-upload --no-pager -l; journalctl -u shortmax-upload -n 25 --no-pager; curl -i -s http://127.0.0.1:3100/api/access/roles',(e,o)=>{if(e)throw e;o.pipe(process.stdout);o.stderr.pipe(process.stderr);o.on('close',()=>c.end())})).connect({host:'206.187.222.44',username:'root',password,readyTimeout:30000});

