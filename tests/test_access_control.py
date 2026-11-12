import copy,io,json,sys,tempfile,threading,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'deploy'))
import access_control as ac
import access_patch

class Handler:
    def __init__(self,path,method='GET',body=None,token='',app=''):
        self.path=path;self.command=method;raw=json.dumps(body or {}).encode();self.rfile=io.BytesIO(raw)
        self.headers={'Content-Length':str(len(raw)),'X-Admin-Token':token,'Authorization':'Bearer '+app};self.forwarded=False;self.cookie=None
    def send_header(self,key,value):
        if key=='Set-Cookie':self.cookie=value
    def send_json(self,code,data):self.code=code;self.data=data;self.send_header('Content-Length','0')
    def original(self):self.forwarded=True;self.send_json(200,{'ok':True})
    do_GET=original;do_POST=original;do_PATCH=original;do_DELETE=original

class AccessTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        p=patch.object(ac,'FILE',Path(self.tmp.name)/'access.json');p.start();self.addCleanup(p.stop)
        ac.initialize('TestPassword123!');self.users={'users':[{'id':'U1','enabled':True}],'tokens':{'user-token':'U1'}}
        self.H=type('TestHandler',(Handler,),{})
        ns={'USER_LOCK':threading.RLock(),'load_users':lambda:self.users,'save_users':lambda d:None,'bearer_token':lambda h:h.headers.get('Authorization','')[7:],'find_authenticated_user':lambda h,d:next((u for u in d['users'] if d['tokens'].get(h.headers.get('Authorization','')[7:])==u['id']),None),'public_user':lambda u:dict(u)}
        ac.install(self.H,ns);self.ns=ns
        h=self.call('/api/access/login','POST',{'username':'admin','password':'TestPassword123!'})
        self.assertEqual(h.code,200);self.root=h.data['token']
    def call(self,path,method='GET',body=None,token='',app=''):
        h=self.H(path,method,body,token,app);getattr(h,'do_'+method)();return h
    def mutation(self,path,body):return self.call('/api/access/'+path,'POST',body,self.root)
    def test_anonymous_and_app_cannot_access_admin(self):
        for app in ('','user-token'):
            for method,path in [('GET','/api/users'),('GET','/api/admin/chats'),('POST','/api/admin/debit'),('POST','/api/drama-state'),('POST','/api/upload'),('DELETE','/api/admin/chats/U1'),('PATCH','/api/users/U1')]:
                h=self.call(path,method,{'nickname':'changed'},app=app);self.assertFalse(h.forwarded,(method,path));self.assertEqual(h.code,401)
    def test_staff_persistence_and_field_permissions(self):
        self.assertEqual(self.mutation('roles/save',{'id':'reader','name':'用户查看','scope':'admin','enabled':True,'permissions':['admin.users.read']}).code,200)
        self.assertEqual(self.mutation('staff/save',{'id':'staff1','username':'reader','name':'查看人员','password':'TestPassword123!','roleIds':['reader'],'enabled':True}).code,200)
        token=self.call('/api/access/login','POST',{'username':'reader','password':'TestPassword123!'}).data['token']
        self.assertTrue(self.call('/api/users',token=token).forwarded)
        for path,body in [('/api/admin/debit',{'amount':1}),('/api/access/roles/save',{}),('/api/access/users/assign',{'id':'U1','roleIds':['app-default']})]:
            h=self.call(path,'POST',body,token);self.assertEqual(h.code,403);self.assertFalse(h.forwarded)
        self.assertEqual(self.call('/api/users/U1','PATCH',{'memberLevel':'diamond'},token).code,403)
        self.assertEqual(ac.load()['staff']['staff1']['roleIds'],['reader'])
        self.mutation('roles/save',{'id':'reader','name':'用户查看','scope':'admin','enabled':False,'permissions':['admin.users.read']})
        self.assertEqual(self.call('/api/users',token=token).code,403)
    def test_app_assignment_revokes_existing_token(self):
        self.assertTrue(self.call('/api/withdraw','POST',{},app='user-token').forwarded)
        self.mutation('roles/save',{'id':'watcher','name':'只观看','scope':'app','enabled':True,'permissions':['app.watch']})
        self.assertEqual(self.mutation('users/assign',{'id':'U1','roleIds':['watcher']}).code,200)
        for path in ['/api/withdraw','/api/member','/api/earning','/api/chat/send']:
            h=self.call(path,'POST',{},app='user-token');self.assertEqual(h.code,403);self.assertFalse(h.forwarded)
        self.assertEqual(self.call('/api/access/action','POST',{'permission':'app.watch'},app='user-token').code,200)
        self.assertEqual(self.call('/api/access/action','POST',{'permission':'app.favorite'},app='user-token').code,403)
        self.assertEqual(self.ns['public_user'](self.users['users'][0])['permissions'],['app.watch'])
    def test_root_protected_and_role_deletion_in_use(self):
        self.assertEqual(self.mutation('roles/delete',{'id':'root'}).code,403)
        self.assertEqual(self.mutation('staff/save',{'id':'root'}).code,403)
        self.assertEqual(self.mutation('roles/save',{'id':'root'}).code,403)
        self.assertEqual(self.mutation('users/assign',{'id':'U1','roleIds':['root']}).code,400)
        self.mutation('roles/save',{'id':'app1','name':'受限','scope':'app','enabled':True,'permissions':[]})
        self.mutation('users/assign',{'id':'U1','roleIds':['app1']})
        self.assertEqual(self.mutation('roles/delete',{'id':'app1'}).code,409)
    def test_unknown_permissions_scope_and_user_rejected(self):
        for scope,permissions in [('app',['admin.roles']),('admin',['app.watch']),('app',['app.unknown'])]:
            self.assertEqual(self.mutation('roles/save',{'name':'invalid','scope':scope,'enabled':True,'permissions':permissions}).code,400)
        self.assertEqual(self.mutation('users/assign',{'id':'U999','roleIds':['app-default']}).code,404)
    def test_logout_and_disabled_users(self):
        self.call('/api/access/logout','POST',{},self.root)
        self.assertEqual(self.call('/api/users',token=self.root).code,401)
        self.users['users'][0]['enabled']=False
        self.assertEqual(self.call('/api/earning','POST',{},app='user-token').code,401)
    def test_media_gate_and_cookie(self):
        h=self.H('/api/access/media-check');h.do_GET();self.assertEqual(h.code,403)
        h=self.H('/api/access/media-check');h.headers['Cookie']='shortmax_app=user-token';h.do_GET();self.assertEqual(h.code,200)
        self.mutation('roles/save',{'id':'restricted','name':'无播放','scope':'app','enabled':True,'permissions':[]})
        self.mutation('users/assign',{'id':'U1','roleIds':['restricted']})
        h=self.H('/api/access/media-check');h.headers['Cookie']='shortmax_app=user-token';h.do_GET();self.assertEqual(h.code,403)
        self.assertNotIn('hash',self.call('/api/access/me',token=self.root).data['staff'])
    def test_corrupt_configuration_is_not_replaced(self):
        ac.FILE.write_text('{bad')
        with self.assertRaises(ValueError):ac.initialize('TestPassword123!')
        self.assertEqual(ac.FILE.read_text(),'{bad')
    def test_patcher_idempotent(self):
        source=(Path(__file__).resolve().parents[1]/'deploy/upload-server.py').read_text(encoding='utf-8')
        result=access_patch.patch(source)
        self.assertEqual(result,access_patch.patch(result))
        self.assertIn('install_access(UploadHandler, globals())',result)
        self.assertNotIn("body.get('adminPassword'",result)
    def test_staff_cannot_grant_privileges_it_does_not_have(self):
        data=ac.load();root=data['staff']['root']
        ac.mutate(data,root,'/api/access/roles/save',{'id':'limited','name':'角色编辑员','scope':'admin','enabled':True,'permissions':['admin.roles','admin.staff']},set())
        actor={'id':'limited-person','roleIds':['limited']}
        with self.assertRaises(ac.AccessError):
            ac.mutate(data,actor,'/api/access/roles/save',{'name':'越权','scope':'admin','enabled':True,'permissions':['admin.withdraw.debit']},set())
        with self.assertRaises(ac.AccessError):
            ac.mutate(data,actor,'/api/access/staff/save',{'name':'越权','username':'new','roleIds':['root'],'password':'TestPassword123!','enabled':True},set())

if __name__=='__main__':unittest.main()
