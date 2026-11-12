import json,os,subprocess
from pathlib import Path

lost=Path('/data/lost+found')
entries=list(lost.iterdir()) if lost.exists() else []
print('LOST_FOUND_ENTRIES',len(entries),flush=True)
handles=[]
for process in Path('/proc').iterdir():
    if not process.name.isdigit():continue
    try:
        for fd in (process/'fd').iterdir():
            try:
                target=os.readlink(fd)
                if target.endswith(' (deleted)') and '/uploads/videos/' in target:
                    handles.append({'pid':process.name,'fd':fd.name,'path':target,'bytes':fd.stat().st_size})
            except (FileNotFoundError,PermissionError):pass
    except (FileNotFoundError,PermissionError):pass
print('DELETED_VIDEO_OPEN_HANDLES',json.dumps(handles),flush=True)
print('BLOCK_DEVICES',subprocess.check_output(['lsblk','-J','-o','NAME,TYPE,FSTYPE,SIZE,MOUNTPOINTS'],text=True),flush=True)
