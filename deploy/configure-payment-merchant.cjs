const fs = require('fs');
const {Client} = require('ssh2');
const credentialSource = fs.readFileSync('deploy/publish-payment-guard.cjs','utf8').match(/readFileSync\('([^']+)'/);
const password = credentialSource && fs.readFileSync(credentialSource[1],'utf8').match(/password:\s*'([^']+)'/)?.[1];
const secret = process.env.SHORTMAX_PAYMENT_SECRET;
if (!password || !secret || secret.includes('*')) throw new Error('Credentials unavailable');
delete process.env.SHORTMAX_PAYMENT_SECRET;
const code = fs.readFileSync('deploy/configure-payment-merchant.py','utf8');
const shellQuote = value => "'" + value.replace(/'/g, "'\\''") + "'";
const c = new Client();
c.on('ready',()=>c.exec('python3 -c '+shellQuote(code),(err,stream)=>{
  if(err){console.error('Remote configuration failed');process.exitCode=1;c.end();return;}
  stream.on('data',chunk=>process.stdout.write(chunk.toString().split(secret).join('[redacted]')));
  stream.stderr.on('data',()=>console.error('Remote script error (details hidden to protect credentials)'));
  stream.end(JSON.stringify({secret}));
  stream.on('close',status=>{process.exitCode=status;c.end();});
})).on('error',e=>{console.error(e.code||'SSH failed');process.exitCode=1;})
.connect({host:'206.187.222.44',username:'root',password,readyTimeout:30000});
