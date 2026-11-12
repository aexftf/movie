const { Client } = require('ssh2');
const c = new Client();
const files = [
  ['public/download-qr-v2.png', '/var/www/shortmax/download-qr-v2.png'],
  ['public/download.html',      '/var/www/shortmax/download.html'],
];
c.on('ready', () => {
  c.sftp((e, sftp) => {
    if (e) { console.error('SFTP:', e.message); process.exit(1); }
    let i = 0;
    const next = () => {
      if (i >= files.length) {
        c.exec(`chown www-data:www-data /var/www/shortmax/download-qr-v2.png /var/www/shortmax/download.html && chmod 644 /var/www/shortmax/download-qr-v2.png /var/www/shortmax/download.html && ls -la /var/www/shortmax/download-qr-v2.png /var/www/shortmax/download.html && sha256sum /var/www/shortmax/download-qr-v2.png`, (e2, st) => {
          if (e2) { console.error(e2.message); process.exit(1); }
          st.pipe(process.stdout); st.stderr.pipe(process.stderr);
          st.on('close', () => c.end());
        });
        return;
      }
      const [loc, rem] = files[i++];
      sftp.fastPut(loc, rem, (err) => {
        if (err) { console.error('上传失败', loc, err.message); process.exit(1); }
        console.log('上传:', loc, '->', rem);
        next();
      });
    };
    next();
  });
});
c.on('error', e => { console.error('SSH:', e.message); process.exit(1); });
c.connect({ host: '206.187.222.44', username: 'root', password: 'Aa6991573', readyTimeout: 30000 });
