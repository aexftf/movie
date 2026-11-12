const fs=require('fs'),{Client}=require('ssh2');
const source=fs.readFileSync('deploy/publish-payment-guard.cjs','utf8').match(/readFileSync\('([^']+)'/)[1];
const password=fs.readFileSync(source,'utf8').match(/password:\s*'([^']+)'/)[1];
const code=fs.readFileSync('deploy/configure-payment-endpoints.py','utf8');
const quote=s=>"'"+s.replace(/'/g,"'\\''")+"'";
const c=new Client();
c.on('ready',()=>c.exec('python3 -c '+quote(code),(e,s)=>{
 if(e){console.error('Endpoint configuration failed');process.exitCode=1;c.end();return;}
 s.pipe(process.stdout);s.stderr.pipe(process.stderr);s.on('close',code=>{process.exitCode=code;c.end();});
})).on('error',e=>{console.error(e.code||'SSH failed');process.exitCode=1;})
.connect({host:'206.187.222.44',username:'root',password,readyTimeout:30000});
