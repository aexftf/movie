import subprocess
print(subprocess.getoutput('df -h /data; ps -eo pid,pcpu,etime,comm --sort=-pcpu | head -8'))
print(subprocess.getoutput("journalctl -u shortmax-upload.service -n 150 --no-pager | grep -E 'POST /api/upload|transcode|Error' | tail -12"))
