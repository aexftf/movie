import subprocess
subprocess.run(['python3','-m','py_compile','/var/lib/shortmax/upload-server.py'],check=True)
subprocess.run(['systemctl','restart','shortmax-upload.service'],check=True)
print('STATUS_FIX_ACTIVE')
