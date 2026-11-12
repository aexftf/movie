"""Isolated UI preview with the real role API and synthetic accounts only."""
import json,tempfile,threading
from pathlib import Path
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
import access_control as ac
temporary=tempfile.TemporaryDirectory(prefix='shortmax-access-preview-')
ac.FILE=Path(temporary.name)/'access.json';ac.initialize('PreviewOnly123!')
users={'users':[{'id':'U100','username':'preview','nickname':'演示用户','phone':'13800000000','memberLevel':'none','balance':0,'totalEarnings':0,'enabled':True}],'tokens':{'preview-app-token':'U100'}}
ns={'USER_LOCK':threading.RLock(),'load_users':lambda:users,'save_users':lambda d:None,'public_user':lambda u:dict(u),'bearer_token':lambda h:h.headers.get('Authorization','')[7:],'find_authenticated_user':lambda h,d:next((u for u in d['users'] if d['tokens'].get(h.headers.get('Authorization','')[7:])==u['id']),None)}
class Preview(SimpleHTTPRequestHandler):
    def __init__(self,*a,**k):super().__init__(*a,directory=str(Path('dist/build/h5').resolve()),**k)
    def send_json(self,status,data):
        raw=json.dumps(data).encode();self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
    def do_GET(self):
        if self.path=='/api/users':self.send_json(200,{'users':[ns['public_user'](u) for u in users['users']]})
        elif self.path=='/api/drama-state':self.send_json(200,{'dramas':[],'deletedIds':[]})
        elif self.path.startswith('/api/'):self.send_json(200,{})
        else:super().do_GET()
    def do_POST(self):self.send_json(200,{'ok':True})
    do_PATCH=do_POST;do_DELETE=do_POST
ac.install(Preview,ns)
print('PREVIEW_READY http://127.0.0.1:4175',flush=True)
ThreadingHTTPServer(('127.0.0.1',4175),Preview).serve_forever()
