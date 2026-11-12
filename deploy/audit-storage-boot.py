import subprocess
for cmd in ['cat /etc/fstab','findmnt -o TARGET,SOURCE,UUID,FSTYPE /data','systemctl cat shortmax-upload.service','systemctl cat nginx.service','lsblk -o NAME,SIZE,UUID,MOUNTPOINTS','journalctl -b -u data.mount --no-pager','df -h /data']:
 print('\nCHECK',cmd,flush=True);print(subprocess.getoutput(cmd),flush=True)
