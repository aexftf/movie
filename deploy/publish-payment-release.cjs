const fs = require('fs');
const crypto = require('crypto');
const {Client} = require('ssh2');
const source = fs.readFileSync('deploy/publish-payment-guard.cjs','utf8').match(/readFileSync\('([^']+)'/);
const password = source && fs.readFileSync(source[1],'utf8').match(/password:\s*'([^']+)'/)?.[1];
if (!password) throw new Error('SSH credential unavailable');
const client = new Client();
function exec(command) {
  return new Promise((resolve,reject)=>client.exec(command,(e,stream)=>{
    if(e)return reject(e);
    let output='';stream.on('data',b=>{output+=b});stream.stderr.on('data',b=>process.stderr.write(b));
    stream.on('close',code=>code?reject(new Error('Remote command failed: '+code)):resolve(output.trim()));
  }));
}
client.on('ready',async()=>{
  try {
    const stage=await exec('mktemp -d /var/lib/shortmax/payment-release.XXXXXX');
    if(!/^\/var\/lib\/shortmax\/payment-release\.[A-Za-z0-9]+$/.test(stage))throw new Error('Invalid release path');
    const sftp=await new Promise((resolve,reject)=>client.sftp((e,s)=>e?reject(e):resolve(s)));
    const names=['upload-server.py','access_control.py','storage_guard.py','payment_gateway.py','deploy-payment-release.py','shortmax-payments.nginx.conf'];
    for(const name of names)await new Promise((resolve,reject)=>sftp.fastPut('deploy/'+name,stage+'/'+name,e=>e?reject(e):resolve()));
    for(const [local,remote] of [['deploy/payment-config.130.pending.json','payment-config.json'],['output/payment-preflight/h5.tar.gz','h5.tar.gz']])
      await new Promise((resolve,reject)=>sftp.fastPut(local,stage+'/'+remote,e=>e?reject(e):resolve()));
    const baseline={};
    for(const name of ['upload-server.py','access_control.py','storage_guard.py'])baseline[name]=crypto.createHash('sha256').update(fs.readFileSync('output/payment-preflight/'+name)).digest('hex');
    await new Promise((resolve,reject)=>{const stream=sftp.createWriteStream(stage+'/baseline.json',{mode:0o600});stream.on('error',reject);stream.on('close',resolve);stream.end(JSON.stringify(baseline));});
    console.log(await exec('python3 '+stage+'/deploy-payment-release.py '+stage));
  } catch(e) {console.error(e.message);process.exitCode=1;} finally {client.end();}
}).on('error',e=>{console.error(e.code||'SSH failed');process.exitCode=1;})
.connect({host:'206.187.222.44',username:'root',password,readyTimeout:30000});
