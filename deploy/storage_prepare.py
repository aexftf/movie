"""Grow only the configured existing ext4 data partition, never format a disk."""
import json,os,subprocess,time
from pathlib import Path
from storage_guard import assert_storage

def run(args):
    return subprocess.run(args,text=True,capture_output=True,check=True).stdout.strip()

def main():
    assert_storage()
    config=json.loads(Path('/var/lib/shortmax/storage-config.json').read_text())
    device=os.path.realpath('/dev/disk/by-uuid/'+config['uuid'])
    assert run(['findmnt','-n','-o','FSTYPE','--target',config['mount']])=='ext4'
    parent=run(['lsblk','-ndo','PKNAME',device])
    part=Path('/sys/class/block',os.path.basename(device),'partition').read_text().strip()
    assert parent and part.isdigit() and '/' not in parent
    disk='/dev/'+parent
    dry=subprocess.run(['growpart','-N',disk,part],capture_output=True,text=True)
    if dry.returncode==0:
        folder=Path('/var/lib/shortmax/storage-backups');folder.mkdir(exist_ok=True)
        (folder/('partition-'+str(time.time_ns())+'.sfdisk')).write_text(run(['sfdisk','--dump',disk]))
        print(run(['growpart',disk,part]),flush=True)
    elif 'NOCHANGE' not in dry.stdout+dry.stderr:
        raise RuntimeError(dry.stdout+dry.stderr)
    # Also completes a previous partition-only expansion.
    print(run(['resize2fs',device]),flush=True)
    print(json.dumps(assert_storage()),flush=True)

if __name__=='__main__':main()
