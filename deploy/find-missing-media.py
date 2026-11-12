import os,subprocess,json
print(subprocess.getoutput('df -h; ls -ld /var/www/shortmax/uploads /data/shortmax-uploads; ls /var/lib/shortmax'))
targets={'1788875080477-_01.mp4','1788870710699-_01.mp4'}
for base in ['/data','/var/www','/var/lib/shortmax','/root','/tmp','/mnt','/opt']:
    for root,dirs,files in os.walk(base):
        dirs[:]=[d for d in dirs if d not in ['node_modules','.cache','.npm']]
        for f in files:
            if f in targets or ('backup' in f.lower() and f.endswith(('.gz','.json','.zip'))) : print('FOUND',os.path.join(root,f))
