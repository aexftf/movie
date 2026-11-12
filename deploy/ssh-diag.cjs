const fs = require('fs');
const { Client } = require('ssh2');
const src = fs.readFileSync('deploy/publish-static-only.cjs', 'utf8');
const password = src.match(/password:\s*'([^']+)'/)[1];
const kp = (src.match(/existsSync\('([^']+)'\)/) || [])[1];
console.log('password length:', password.length);
console.log('keyPath:', kp, 'exists:', kp ? fs.existsSync(kp) : null);

const c = new Client();
c.on('ready', () => { console.log('RESULT: READY (auth OK)'); c.end(); });
c.on('handshake', n => console.log('handshake offered:', n));
c.on('keyboard-interactive', (n, i, l, p, finish) => {
  console.log('keyboard-interactive requested');
  finish([password]);
});
c.on('error', e => console.error('RESULT: ERR', e.level, '|', e.message));
c.connect({ host: '206.187.222.44', username: 'root', password, readyTimeout: 30000, tryKeyboard: true });
