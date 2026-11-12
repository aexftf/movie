const fs = require('fs');
const { Client } = require('ssh2');
// Credentials live in publish-static-only.cjs (password + optional private key).
const src = fs.readFileSync('deploy/publish-static-only.cjs', 'utf8');
const password = src.match(/password:\s*'([^']+)'/)[1];
const keyPath = (src.match(/existsSync\('([^']+)'\)/) || [])[1];
const privateKey = keyPath && fs.existsSync(keyPath) ? fs.readFileSync(keyPath) : undefined;
const cmd = process.argv[2];
if (!cmd) { console.error('usage: node remote-exec.cjs "<command>"'); process.exit(2); }
const c = new Client();
c.on('ready', () => c.exec(cmd, (e, s) => {
  if (e) { console.error('exec err', e.message); process.exitCode = 1; c.end(); return; }
  s.pipe(process.stdout); s.stderr.pipe(process.stderr);
  s.on('close', x => { c.end(); process.exitCode = x; });
})).on('error', e => { console.error('SSH FAILED:', e.code || e.message); process.exitCode = 1; })
  .connect({
    host: '206.187.222.44', username: 'root', password, privateKey,
    readyTimeout: 60000, keepaliveInterval: 10000,
  });
