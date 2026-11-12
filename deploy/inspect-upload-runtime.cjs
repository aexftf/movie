const { Client } = require('ssh2')
const fs = require('fs')
const c = new Client()
const cmd = "systemctl status shortmax-upload.service --no-pager -l | tail -20; python3 - <<'PY'\nimport os,glob,json\nprint('VIDEO_FILES',len(glob.glob('/var/www/shortmax/uploads/videos/*')))\nprint('IMAGE_FILES',len(glob.glob('/var/www/shortmax/uploads/images/*')))\nfor p in glob.glob('/var/www/shortmax/uploads/videos/*')[-10:]: print(os.path.basename(p),os.path.getsize(p))\nPY"
c.on('ready', () => c.exec(cmd, (e, s) => { if (e) throw e; s.pipe(process.stdout); s.stderr.pipe(process.stderr); s.on('close', () => c.end()) })).on('error', e => { console.error(e); process.exit(1) }).connect({ host: '206.187.222.44', username: 'root', password: '29nJDUAcGSZv', privateKey: fs.readFileSync('C:/Users/28708/.ssh/id_rsa'), readyTimeout: 30000 })
