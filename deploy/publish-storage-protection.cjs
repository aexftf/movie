const fs=require('fs'),{Client}=require('ssh2');
const password=fs.readFileSync('deploy/publish-static-only.cjs','utf8').match(/password:\s*'([^']+)'/)[1];
const c=new Client();
const files=['storage_guard.py','storage_prepare.py','storage_patch.py','install-storage-protection.py','shortmax-storage-prepare.service','shortmax-storage-dependency.conf'];
c.on('ready',()=>c.exec('mkdir -p /tmp/shortmax-storage-protection',(e,s)=>{if(e)throw e;s.resume();s.stderr.pipe(process.stderr);s.on('close',()=>c.sftp(async(e,f)=>{if(e)throw e;try{
 for(const name of files){await new Promise((res,rej)=>f.fastPut('deploy/'+name,'/tmp/shortmax-storage-protection/'+name,{concurrency:1,chunkSize:8192},e=>e?rej(e):res()));console.log('Uploaded',name);}
 c.exec('python3 /tmp/shortmax-storage-protection/install-storage-protection.py',(e,o)=>{if(e)throw e;o.pipe(process.stdout);o.stderr.pipe(process.stderr);o.on('close',code=>{c.end();process.exitCode=code})});
}catch(e){console.error(e.message);c.end();process.exitCode=1}}))})).on('error',e=>{console.error(e.message);process.exitCode=1}).connect({host:'206.187.222.44',username:'root',password,readyTimeout:30000});
