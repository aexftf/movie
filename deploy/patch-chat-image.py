from pathlib import Path
import sys,ast,shutil,time
p=Path(sys.argv[1]);s=p.read_text(encoding='utf-8');n=s
n=n.replace("if path=='/api/access/receipt' and verb=='POST':", "if path in ('/api/access/receipt','/api/access/chat-image') and verb=='POST':")
n=n.replace("if 'app.withdraw' not in effective(data,app_roles(data,user['id']),'app'):raise AccessError('无收款码上传权限')", "if ('app.chat' if path.endswith('/chat-image') else 'app.withdraw') not in effective(data,app_roles(data,user['id']),'app'):raise AccessError('无图片上传权限')")
n=n.replace("name='receipt-'+secrets.token_hex(16)+'.'+suffix", "name=('chat-' if path.endswith('/chat-image') else 'receipt-')+secrets.token_hex(16)+'.'+suffix")
n=n.replace('收款码图片不能超过 5MB','图片不能超过 5MB')
assert "'/api/access/chat-image'" in n
ast.parse(n)
if n!=s:
    shutil.copy2(p,str(p)+'.before-chat-image-'+str(int(time.time())))
    p.write_text(n,encoding='utf-8')
print('CHAT_IMAGE_PATCH_OK')
