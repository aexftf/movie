const {Client} = require('ssh2');
const c = new Client();
c.on('ready', () => {
  c.exec(`mkdir -p /var/www/shortmax/.well-known/acme-challenge && echo -n 'acme-test-ok-12345' > /var/www/shortmax/.well-known/acme-challenge/testfile && chown -R www-data:www-data /var/www/shortmax/.well-known && chmod -R 755 /var/www/shortmax/.well-known && echo 'FILE_CREATED' && ls -la /var/www/shortmax/.well-known/acme-challenge/ && echo '--- 本地取 ---' && curl -s http://127.0.0.1/.well-known/acme-challenge/testfile`, (e, s) => {
    if (e) { console.error(e); c.end(); return; }
    s.on('data', d => process.stdout.write(d.toString()));
    s.stderr.on('data', d => process.stdout.write('[err] ' + d.toString()));
    s.on('close', () => c.end());
  });
}).on('error', e => { console.error(e.message); process.exit(1); })
  .connect({ host: '38.76.188.30', username: 'root', password: 'Aa6991573', readyTimeout: 20000 });
