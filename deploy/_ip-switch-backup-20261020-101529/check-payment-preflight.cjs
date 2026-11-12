const fs = require('fs');
for (const name of ['upload-server.py', 'access_control.py', 'storage_guard.py']) {
  let local = fs.readFileSync('deploy/'+name, 'utf8').replace(/\r\n/g, '\n');
  const remote = fs.readFileSync('output/payment-preflight/'+name, 'utf8').replace(/\r\n/g, '\n');
  local = local.replace('from payment_gateway import install as install_payments\ninstall_payments(UploadHandler, globals())\n', '')
    .replace("                        if (verb,path) in (('POST','/api/payments/orders'),('GET','/api/payments/order')):\n                            app_perm='app.member'\n", '');
  if (local !== remote) { console.error(name+': unexpected changes, stop deployment'); process.exitCode=1; }
  else console.log(name+': verified; only planned payment changes');
}
