"""Persistent roles, server-side authorization and independently revocable sessions."""
import functools
import cgi
import hashlib
import hmac
import io
import json
import os
import secrets
import threading
import time
from pathlib import Path
from http.cookies import SimpleCookie

PERMISSIONS = {
    'admin.dashboard': '后台：内容概览', 'admin.content.read': '后台：查看短剧',
    'admin.content.write': '后台：上传、编辑及上下架', 'admin.content.delete': '后台：删除短剧',
    'admin.users.read': '后台：查看用户及收益', 'admin.users.edit': '后台：编辑用户资料',
    'admin.users.status': '后台：启用、禁用用户', 'admin.users.member': '后台：调整会员等级',
    'admin.users.roles': '后台：分配 APP 角色', 'admin.staff': '后台：管理后台账号',
    'admin.roles': '后台：管理角色及权限', 'admin.withdraw.read': '后台：查看提现',
    'admin.withdraw.pay': '后台：确认打款', 'admin.withdraw.debit': '后台：手动扣款',
    'admin.chat.read': '后台：查看客服会话', 'admin.chat.reply': '后台：回复客服会话',
    'admin.chat.delete': '后台：删除客服会话', 'admin.config': '后台：修改客服配置',
    'admin.help': '后台：帮助中心',
    'app.browse': 'APP：浏览及搜索短剧', 'app.watch': 'APP：播放、选集及连播',
    'app.earn': 'APP：观看收益结算', 'app.favorite': 'APP：收藏短剧',
    'app.history': 'APP：观看历史', 'app.like': 'APP：点赞', 'app.comment': 'APP：评论',
    'app.share': 'APP：分享', 'app.member': 'APP：开通会员',
    'app.withdraw': 'APP：申请提现及上传收款码', 'app.wallet': 'APP：查看收益及交易记录',
    'app.invite': 'APP：邀请及查看下级', 'app.chat': 'APP：联系客服',
    'app.notifications': 'APP：消息管理', 'app.settings': 'APP：个人设置',
}
LOCK = threading.RLock()
FILE = Path('/var/lib/shortmax/access-control.json')
LOGIN_FAILURES = {}

class AccessError(Exception):
    def __init__(self, message, status=403): self.status = status; super().__init__(message)

def digest(password, salt):
    return hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 180000).hex()

def credentials(password):
    if not isinstance(password, str) or not 8 <= len(password) <= 128:
        raise AccessError('密码需为 8 至 128 位', 400)
    salt = secrets.token_hex(16)
    return {'salt': salt, 'hash': digest(password, salt)}

def save(data):
    tmp = FILE.with_suffix('.tmp')
    with tmp.open('w', encoding='utf-8') as out:
        os.chmod(tmp, 0o600)
        json.dump(data, out, ensure_ascii=False); out.flush(); os.fsync(out.fileno())
    os.replace(tmp, FILE)

def load():
    # Never reset roles or create a new administrator on malformed/missing data.
    data = json.loads(FILE.read_text(encoding='utf-8'))
    if not all(isinstance(data.get(k), dict) for k in ('roles','staff','sessions','assignments')):
        raise ValueError('Invalid access-control data')
    return data

def initialize(password):
    with LOCK:
        if FILE.exists(): load(); return
        roles = {
            'root': {'id':'root','name':'超级管理员','scope':'admin','enabled':True,'permissions':[p for p in PERMISSIONS if p.startswith('admin.')]},
            'app-default': {'id':'app-default','name':'普通用户（默认）','scope':'app','enabled':True,'permissions':[p for p in PERMISSIONS if p.startswith('app.')]},
        }
        save({'roles':roles,'staff':{'root':{'id':'root','username':'admin','name':'超级管理员','enabled':True,'roleIds':['root'],**credentials(password)}},'sessions':{},'assignments':{},'audit':[]})

def effective(data, role_ids, scope):
    return sorted({p for rid in role_ids for p in data['roles'].get(rid,{}).get('permissions',[]) if data['roles'].get(rid,{}).get('enabled') and p.startswith(scope+'.')})

def app_roles(data, uid): return data['assignments'].get(str(uid), ['app-default'])
def safe_staff(data, staff):
    return {k:staff[k] for k in ('id','username','name','enabled','roleIds')} | {'permissions':effective(data,staff['roleIds'],'admin')}

def staff_session(data, token):
    session=data['sessions'].get(hashlib.sha256(token.encode()).hexdigest(),{})
    staff=data['staff'].get(session.get('id'))
    return staff if staff and staff['enabled'] and session.get('expires',0)>time.time() else None

def require(data, staff, *perms):
    if not staff: raise AccessError('请重新登录后台',401)
    actual=effective(data,staff['roleIds'],'admin')
    if not all(p in actual for p in perms): raise AccessError('该账号没有此操作权限')

def validate_roles(data, ids, scope):
    if not isinstance(ids,list) or not ids or len(ids)!=len(set(ids)):
        raise AccessError('请选择至少一个角色',400)
    if any(i not in data['roles'] or data['roles'][i]['scope']!=scope for i in ids):
        raise AccessError('角色不存在或适用范围不匹配',400)
    if 'root' in ids: raise AccessError('超级管理员角色不可分配')

def audit(data, actor, action, target):
    data['audit']=(data.get('audit',[])+[{'time':time.strftime('%Y-%m-%d %H:%M:%S'),'actor':actor['id'],'action':action,'target':target}])[-1000:]

def mutate(data, actor, path, body, user_ids):
    if path=='/api/access/roles/save':
        require(data,actor,'admin.roles')
        rid=str(body.get('id') or 'R'+secrets.token_hex(8)); old=data['roles'].get(rid)
        if rid=='root': raise AccessError('超级管理员角色不可修改')
        scope=body.get('scope'); name=str(body.get('name','')).strip(); perms=body.get('permissions')
        if scope not in ('app','admin') or not name or len(name)>40 or not isinstance(perms,list): raise AccessError('角色信息无效',400)
        if old and old['scope']!=scope: raise AccessError('已有角色不能修改适用范围',400)
        if any(p not in PERMISSIONS or not p.startswith(scope+'.') for p in perms): raise AccessError('包含无效权限',400)
        if any(r['name']==name and r['id']!=rid and r['scope']==scope for r in data['roles'].values()): raise AccessError('同范围角色名称重复',409)
        if scope=='admin' and not set(perms)<=set(effective(data,actor['roleIds'],'admin')): raise AccessError('不能授予自己不具备的权限')
        data['roles'][rid]={'id':rid,'name':name,'scope':scope,'permissions':sorted(set(perms)),'enabled':body.get('enabled') is True}
        audit(data,actor,'role.save',rid)
    elif path=='/api/access/roles/delete':
        require(data,actor,'admin.roles'); rid=body.get('id')
        if rid in ('root','app-default'): raise AccessError('系统内置角色不可删除')
        if any(rid in s['roleIds'] for s in data['staff'].values()) or any(rid in ids for ids in data['assignments'].values()): raise AccessError('角色仍有用户使用，请先调整分配',409)
        if rid not in data['roles']: raise AccessError('角色不存在',404)
        del data['roles'][rid]; audit(data,actor,'role.delete',rid)
    elif path=='/api/access/staff/save':
        require(data,actor,'admin.staff'); uid=str(body.get('id') or 'A'+secrets.token_hex(8))
        if uid=='root': raise AccessError('内置超级管理员不可禁用或改派角色')
        if uid==actor['id']: raise AccessError('请由其他管理员调整你的账号')
        roles=body.get('roleIds');validate_roles(data,roles,'admin')
        if not set(effective(data,roles,'admin'))<=set(effective(data,actor['roleIds'],'admin')): raise AccessError('不能分配高于自己的权限')
        old=data['staff'].get(uid,{}); name=str(body.get('name','')).strip(); username=str(body.get('username','')).strip()
        if not name or not username or len(username)>40 or len(name)>40:raise AccessError('账号或姓名无效',400)
        if any(s['username'].casefold()==username.casefold() and s['id']!=uid for s in data['staff'].values()):raise AccessError('账号已存在',409)
        secret=credentials(body['password']) if body.get('password') else {k:old[k] for k in ('salt','hash') if k in old}
        if not secret: raise AccessError('新账号必须设置密码',400)
        data['staff'][uid]={'id':uid,'name':name,'username':username,'enabled':body.get('enabled') is True,'roleIds':roles,**secret}
        data['sessions']={k:v for k,v in data['sessions'].items() if v['id']!=uid}
        audit(data,actor,'staff.save',uid)
    elif path=='/api/access/users/assign':
        require(data,actor,'admin.users.roles'); uid=str(body.get('id'));roles=body.get('roleIds');validate_roles(data,roles,'app')
        if uid not in user_ids:raise AccessError('用户不存在',404)
        data['assignments'][uid]=roles; audit(data,actor,'user.roles',uid)
    else: raise AccessError('接口不存在',404)

ADMIN_ROUTES={
    ('GET','/api/users'):'admin.users.read',('GET','/api/admin/withdrawals'):'admin.withdraw.read',
    ('POST','/api/admin/debit'):'admin.withdraw.debit',('POST','/api/admin/withdraw-paid'):'admin.withdraw.pay',
    ('POST','/api/admin/config'):'admin.config',('POST','/api/admin/chat/reply'):'admin.chat.reply',
    # 2026-10-01 客服自动回复：读写配置 + 规则试跑，统一挂 admin.config。
    # ★ 必须登记：未登记的 /api/admin/* 会被下面的兜底 raise AccessError('未授权的后台接口') 拒成 403。
    ('GET','/api/admin/auto-reply'):'admin.config',('POST','/api/admin/auto-reply'):'admin.config',
    ('POST','/api/admin/auto-reply/preview'):'admin.config',
    ('POST','/api/drama-state'):'admin.content.write',('POST','/api/drama-delete'):'admin.content.delete',
    ('POST','/api/drama-retry'):'admin.content.write',
}
APP_ROUTES={('POST','/api/earning'):'app.earn',('POST','/api/member'):'app.member',('POST','/api/withdraw'):'app.withdraw',('GET','/api/withdrawals'):'app.wallet',('GET','/api/referrals'):'app.invite',('GET','/api/chat'):'app.chat',('POST','/api/chat/send'):'app.chat'}

def install(handler_class, ns):
    original_json=handler_class.send_json
    def send_json(handler,status,payload):
        cookie=None
        if status<300 and handler.path in ('/api/access/logout','/api/access/app-logout'):
            key='shortmax_admin' if handler.path=='/api/access/logout' else 'shortmax_app'
            cookie=f'{key}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0'
        if status<300 and handler.path=='/api/profile':
            token=ns['bearer_token'](handler)
            if token:cookie=f'shortmax_app={token}; Path=/; HttpOnly; SameSite=Lax'
        if status<300 and isinstance(payload,dict) and payload.get('token'):
            key='shortmax_admin' if handler.path=='/api/access/login' else 'shortmax_app'
            cookie=f'{key}={payload["token"]}; Path=/; HttpOnly; SameSite=Lax'
            if key=='shortmax_admin':cookie+='; Max-Age=43200'
            if handler.headers.get('X-Forwarded-Proto')=='https':cookie+='; Secure'
        original_header=handler.send_header
        def send_header(key,value):
            original_header(key,value)
            if key=='Content-Length' and cookie:original_header('Set-Cookie',cookie)
        handler.send_header=send_header
        try:return original_json(handler,status,payload)
        finally:handler.send_header=original_header
    handler_class.send_json=send_json
    original_public=ns['public_user']
    def public_user(user):
        result=original_public(user)
        with LOCK:
            data=load(); ids=app_roles(data,user['id'])
            result.update(roleIds=ids,permissions=effective(data,ids,'app'))
        return result
    ns['public_user']=public_user
    def wrap(method):
        @functools.wraps(method)
        def wrapped(handler):
            path=handler.path.split('?',1)[0]; verb=handler.command
            body=None
            def get_body():
                nonlocal body
                if body is None:
                    n=int(handler.headers.get('Content-Length','0'))
                    if not 0<n<=10*1024*1024: raise AccessError('请求大小无效',400)
                    raw=handler.rfile.read(n); body=json.loads(raw); handler.rfile=io.BytesIO(raw)
                    if not isinstance(body,dict):raise AccessError('请求格式无效',400)
                return body
            try:
                # Consistent lock order with original user methods/public_user.
                with ns['USER_LOCK']:
                    users=ns['load_users']()
                    user=ns['find_authenticated_user'](handler,users)
                    with LOCK:
                        data=load(); token=handler.headers.get('X-Admin-Token','');staff=staff_session(data,token)
                        if path=='/api/access/login' and verb=='POST':
                            b=get_body(); account=str(b.get('username','')).casefold();password=str(b.get('password',''))
                            if len(password)>128 or len(account)>40:raise AccessError('账号或密码格式错误',400)
                            failures=[t for t in LOGIN_FAILURES.get(account,[]) if t>time.time()-300]
                            if len(failures)>=10:raise AccessError('尝试过于频繁，请 5 分钟后重试',429)
                            s=next((s for s in data['staff'].values() if s['username'].casefold()==account),None)
                            if not s or not s['enabled'] or not hmac.compare_digest(digest(password,s['salt']),s['hash']):
                                LOGIN_FAILURES[account]=failures+[time.time()];raise AccessError('账号、密码错误或账号已停用',401)
                            LOGIN_FAILURES.pop(account,None)
                            token=secrets.token_urlsafe(40)
                            data['sessions']={k:v for k,v in data['sessions'].items() if v['expires']>time.time()}
                            data['sessions'][hashlib.sha256(token.encode()).hexdigest()]={'id':s['id'],'expires':time.time()+12*3600};save(data)
                            handler.send_json(200,{'token':token,'staff':safe_staff(data,s)});return
                        if path=='/api/access/media-check' and verb=='GET':
                            cookies=SimpleCookie();cookies.load(handler.headers.get('Cookie',''))
                            admin_cookie=cookies.get('shortmax_admin');app_cookie=cookies.get('shortmax_app')
                            admin=staff_session(data,admin_cookie.value) if admin_cookie else None
                            app_id=users.get('tokens',{}).get(app_cookie.value) if app_cookie else None
                            app_user=next((u for u in users.get('users',[]) if u['id']==app_id and u.get('enabled',True)),None)
                            allowed=admin and 'admin.content.read' in effective(data,admin['roleIds'],'admin')
                            allowed=allowed or (app_user and 'app.watch' in effective(data,app_roles(data,app_user['id']),'app'))
                            if not allowed:raise AccessError('没有视频播放权限',403)
                            handler.send_json(200,{'ok':True});return
                        if path=='/api/access/app-logout' and verb=='POST':
                            users.get('tokens',{}).pop(ns['bearer_token'](handler),None);ns['save_users'](users)
                            handler.send_json(200,{'ok':True});return
                        if path in ('/api/access/app','/api/access/action'):
                            if not user or not user.get('enabled',True):raise AccessError('请登录账号',401)
                            ids=app_roles(data,user['id']);perms=effective(data,ids,'app')
                            if path.endswith('/action'):
                                if verb!='POST':raise AccessError('方法不允许',405)
                                if get_body().get('permission') not in perms:raise AccessError('该账号没有此 APP 操作权限')
                            handler.send_json(200,{'roleIds':ids,'permissions':perms});return
                        if path in ('/api/access/receipt','/api/access/chat-image','/api/access/admin-chat-image') and verb=='POST':
                            # 2026-10-01：新增后台客服回复图片 /api/access/admin-chat-image。
                            # 管理员走 X-Admin-Token，不是 APP 用户（user 为 None），
                            # 所以不能复用下面 app.chat 那条链路，单独按 admin.chat.reply 鉴权。
                            # ★ 不能用 path.endswith('/chat-image')：'/api/access/admin-chat-image'
                            #   的 'chat-image' 前面是 '-' 不是 '/'，endswith 会返回 False
                            #   → 文件名会变成 receipt- 前缀，前端 chatImage() 正则匹配不上，
                            #   图片会显示成一串纯文本。（这是端到端测试抓出来的）
                            is_chat = path in ('/api/access/chat-image', '/api/access/admin-chat-image')
                            if path == '/api/access/admin-chat-image':
                                require(data,staff,'admin.chat.reply')
                            else:
                                if not user or not user.get('enabled',True):raise AccessError('请登录账号',401)
                                if ('app.chat' if is_chat else 'app.withdraw') not in effective(data,app_roles(data,user['id']),'app'):raise AccessError('无图片上传权限')
                            # Only small images are accepted; never route APP requests to the video uploader.
                            length=int(handler.headers.get('Content-Length','0'))
                            if not 0<length<=6*1024*1024:raise AccessError('图片不能超过 5MB',413)
                            form=cgi.FieldStorage(fp=handler.rfile,headers=handler.headers,environ={'REQUEST_METHOD':'POST','CONTENT_TYPE':handler.headers.get('Content-Type',''),'CONTENT_LENGTH':str(length)})
                            field=form['file'] if 'file' in form else None
                            if field is None or not getattr(field,'file',None):raise AccessError('请选择图片',400)
                            image=field.file.read(5*1024*1024+1)
                            suffix='png' if image.startswith(b'\x89PNG\r\n\x1a\n') else 'jpg' if image.startswith(b'\xff\xd8\xff') else ''
                            if not suffix or len(image)>5*1024*1024:raise AccessError('仅支持 5MB 以内 PNG、JPEG 图片',400)
                            if 'assert_storage' in ns:ns['assert_storage']()
                            elif not os.path.ismount('/data'):raise AccessError('视频存储未挂载，请稍后重试',503)
                            name=('chat-' if is_chat else 'receipt-')+secrets.token_hex(16)+'.'+suffix
                            with (Path(ns['ROOT'])/'images'/name).open('xb') as out:out.write(image)
                            handler.send_json(201,{'url':'/uploads/images/'+name});return
                        if path.startswith('/api/access/'):
                            require(data,staff)
                            if path=='/api/access/me' and verb=='GET':handler.send_json(200,{'staff':safe_staff(data,staff)});return
                            if path=='/api/access/logout' and verb=='POST':
                                data['sessions'].pop(hashlib.sha256(token.encode()).hexdigest(),None);save(data);handler.send_json(200,{'ok':True});return
                            if path=='/api/access/roles' and verb=='GET':
                                if not set(effective(data,staff['roleIds'],'admin')) & {'admin.roles','admin.staff','admin.users.roles'}:raise AccessError('无角色查看权限')
                                roles=[]
                                for r in data['roles'].values():
                                    count=sum(r['id'] in s['roleIds'] for s in data['staff'].values()) if r['scope']=='admin' else sum(r['id'] in app_roles(data,u['id']) for u in users.get('users',[]))
                                    roles.append(r|{'count':count})
                                handler.send_json(200,{'roles':roles,'catalog':PERMISSIONS});return
                            if path=='/api/access/staff' and verb=='GET':
                                require(data,staff,'admin.staff');handler.send_json(200,{'staff':[safe_staff(data,s) for s in data['staff'].values()]});return
                            if verb=='POST':
                                mutate(data,staff,path,get_body(),{str(u['id']) for u in users.get('users',[])})
                                save(data);handler.send_json(200,{'ok':True});return
                            raise AccessError('接口不存在',404)
                        perm=ADMIN_ROUTES.get((verb,path))
                        if path.startswith('/api/admin/chats'):perm='admin.chat.delete' if verb=='DELETE' else 'admin.chat.read'
                        if path.startswith('/api/users/') and verb=='PATCH':
                            b=get_body(); require(data,staff)
                            fields={'nickname':'admin.users.edit','phone':'admin.users.edit','enabled':'admin.users.status','memberLevel':'admin.users.member'}
                            if not b or set(b)-fields.keys():raise AccessError('包含不允许修改的字段',400)
                            require(data,staff,*[fields[k] for k in b])
                        elif path=='/api/upload' and verb=='POST':
                            if handler.headers.get('X-Upload-Purpose')=='receipt':
                                if not user or not user.get('enabled',True):raise AccessError('请登录账号',401)
                                if ('app.chat' if path.endswith('/chat-image') else 'app.withdraw') not in effective(data,app_roles(data,user['id']),'app'):raise AccessError('无图片上传权限')
                                raise AccessError('请使用收款二维码上传接口',400)
                            require(data,staff,'admin.content.write')
                        elif perm:
                            require(data,staff,perm)
                            if path=='/api/drama-state' and verb=='POST':
                                previous=json.loads(Path(ns['STATE_FILE']).read_text())
                                if set(get_body().get('deletedIds',[]))-set(previous.get('deletedIds',[])):require(data,staff,'admin.content.delete')
                        elif path.startswith('/api/admin/') or path.startswith('/api/users'):
                            raise AccessError('未授权的后台接口')
                        app_perm=APP_ROUTES.get((verb,path))
                        if (verb,path) in (('POST','/api/payments/orders'),('GET','/api/payments/order')):
                            app_perm='app.member'
                        if app_perm:
                            if not user or not user.get('enabled',True):raise AccessError('请登录账号',401)
                            if app_perm not in effective(data,app_roles(data,user['id']),'app'):raise AccessError('该账号没有此 APP 操作权限')
                        if path=='/api/drama-state' and verb=='GET' and token:
                            require(data,staff,'admin.content.read')
                        elif path=='/api/drama-state' and verb=='GET' and user:
                            if not user.get('enabled',True) or 'app.browse' not in effective(data,app_roles(data,user['id']),'app'):raise AccessError('无浏览短剧权限')
                        handler.access_actor=staff['username'] if staff else ''
                return method(handler)
            except AccessError as exc:handler.send_json(exc.status,{'error':str(exc)})
            except (ValueError,TypeError,KeyError):handler.send_json(400,{'error':'权限请求数据无效'})
            except OSError:handler.send_json(503,{'error':'权限配置暂不可用，请稍后重试'})
        return wrapped
    for name in ('do_GET','do_POST','do_PATCH','do_DELETE'):
        setattr(handler_class,name,wrap(getattr(handler_class,name)))
