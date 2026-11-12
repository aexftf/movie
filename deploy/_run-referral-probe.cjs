// 只读探测运行器：把 _referral-probe.py 传到服务器，以 www-data 身份跑一次，然后删掉。
// 探测脚本只在内存副本上运算，不会修改任何线上数据。
const { Client } = require('ssh2')
const path = require('path')

const LOCAL = path.join(__dirname, '_referral-probe.py')
const REMOTE = '/tmp/shortmax-referral-probe.py'
const CMD = `set -e; chown www-data ${REMOTE}; sudo -u www-data python3 ${REMOTE}; rm -f ${REMOTE}; echo "  PROBE_OK"`

let n = 0
const MAX = 8

function run() {
  n++
  const c = new Client()
  const retry = (m) => {
    try { c.end() } catch {}
    console.error(`  [${n}/${MAX}] ${m}`)
    if (n < MAX) setTimeout(run, 1800)
    else { console.error('SSH 重试耗尽'); process.exitCode = 1 }
  }
  c.on('ready', () => {
    c.sftp((e, sftp) => {
      if (e) return retry(e.message)
      sftp.fastPut(LOCAL, REMOTE, (e2) => {
        if (e2) return retry(e2.message)
        c.exec(CMD, (e3, s) => {
          if (e3) return retry(e3.message)
          s.pipe(process.stdout)
          s.stderr.pipe(process.stderr)
          s.on('close', () => c.end())
        })
      })
    })
  })
  c.on('error', e => retry(e.message))
  c.connect({ host: '206.187.222.44', username: 'root', password: 'Aa6991573',
              readyTimeout: 20000, keepaliveInterval: 10000 })
}

run()
