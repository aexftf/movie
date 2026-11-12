const fs = require('fs');
const { Client } = require('ssh2');
const c = new Client();
c.on('ready', () => {
  c.sftp((e, sftp) => {
    if (e) { console.error('SFTP 错误:', e.message); process.exit(1); }
    const local = 'public/download-qr.png';
    const remote = '/var/www/shortmax/download-qr.png';
    sftp.fastPut(local, remote, (err) => {
      if (err) { console.error('上传失败:', err.message); process.exit(1); }
      c.exec(`chown www-data:www-data ${remote} && chmod 644 ${remote} && ls -la ${remote} && sha256sum ${remote}`, (e2, st) => {
        if (e2) { console.error(e2.message); process.exit(1); }
        st.pipe(process.stdout); st.stderr.pipe(process.stderr);
        st.on('close', () => c.end());
      });
    });
  });
});
c.on('error', e => { console.error('SSH 错误:', e.message); process.exit(1); });
c.connect({ host: '206.187.222.44', username: 'root', password: 'Aa6991573', readyTimeout: 30000 });
