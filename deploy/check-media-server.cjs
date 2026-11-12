const { Client } = require('ssh2')
const c = new Client()
c.on('ready',()=>c.exec("hostname; which ffmpeg || true; df -h /var/lib/shortmax 2>/dev/null || true",(e,s)=>{if(e)throw e;s.pipe(process.stdout);s.stderr.pipe(process.stderr);s.on('close',()=>c.end())})).on('error',e=>{console.error(e.message);process.exit(1)})
c.connect({host:'192.144.188.53',port:22,username:'root',password:'29nJDUAcGSZv',readyTimeout:10000})
