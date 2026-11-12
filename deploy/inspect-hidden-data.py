"""Inspect directories hidden by /data in a private, read-only mount view."""
import subprocess

script=r'''
import os,subprocess,tempfile,json
from pathlib import Path
with tempfile.TemporaryDirectory(prefix='shortmax-root-view-') as temporary:
    subprocess.run(['mount','--bind','/',temporary],check=True)
    try:
        subprocess.run(['mount','-o','remount,bind,ro',temporary],check=True)
        count=0;total=0;samples=[]
        for folder in ['data','var/www','mnt','media']:
            start=Path(temporary)/folder
            for root,dirs,names in os.walk(start):
                for name in names:
                    if name.lower().endswith(('.mp4','.mkv','.mov','.zip','.tar','.tar.gz','.7z','.rar')):
                        p=Path(root)/name;count+=1;total+=p.stat().st_size
                        if len(samples)<30:samples.append(str(p.relative_to(temporary)))
        print(json.dumps({'underlyingRootMediaCount':count,'bytes':total,'samples':samples}),flush=True)
    finally:
        subprocess.run(['umount',temporary],check=True)
'''
result=subprocess.run(['unshare','--mount','--propagation','private','python3','-c',script],capture_output=True,text=True)
print(result.stdout,flush=True);print(result.stderr,flush=True)
raise SystemExit(result.returncode)
