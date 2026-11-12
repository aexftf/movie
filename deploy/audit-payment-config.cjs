const fs=require('fs'),{Client}=require('ssh2');
const source=fs.readFileSync('deploy/publish-payment-guard.cjs','utf8').match(/readFileSync\('([^']+)'/)[1];
const password=fs.readFileSync(source,'utf8').match(/password:\s*'([^']+)'/)[1];
const code=fs.readFileSync('deploy/audit-payment-config.py','utf8');
const quote=s=>"'"+s.replace(/'/g,"'\\''")+"'";
const secretHash=process.env.PAYMENT_AUDIT_HASH;
if(!/^[a-f0-9]{64}$/.test(secretHash||''))throw Error('Expected secret digest required');
const c=new Client();
c.on('ready',()=>c.exec('python3 -c '+quote(code),(e,s)=>{
 if(e){console.error('Audit failed');process.exitCode=1;c.end();return;}
 s.pipe(process.stdout);s.stderr.pipe(process.stderr);s.end(JSON.stringify({secretHash}));
 s.on('close',code=>{process.exitCode=code;c.end();});
})).on('error',e=>{console.error(e.code||'SSH failed');process.exitCode=1;})
.connect({host:'206.187.222.44',username:'root',password,readyTimeout:30000});
