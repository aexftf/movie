from pathlib import Path
import ast,sys,shutil,time
p=Path(sys.argv[1])
s=p.read_text(encoding='utf-8-sig')
marker="                wechat_id = str(body.get('wechatId') or '').strip()"
addition='''                if 'announcements' in body:
                    items = body['announcements']
                    enabled = body.get('announcementsEnabled', True)
                    if not isinstance(items, list) or len(items) > 20 or any(not isinstance(x, str) or len(x) > 200 for x in items) or not isinstance(enabled, bool):
                        self.send_json(400, {'error': '公告最多20条，每条最多200字'}); return
                    config = load_config()
                    config['announcements'] = [x.strip() for x in items if x.strip()]
                    config['announcementsEnabled'] = enabled
                    save_config(config)
                    self.send_json(200, config); return
'''
if "if 'announcements' in body:" not in s:
    assert s.count(marker)==1
    updated=s.replace(marker,addition+marker)
    ast.parse(updated)
    shutil.copy2(p,str(p)+'.before-announcements-'+str(int(time.time())))
    p.write_text(updated,encoding='utf-8')
print('ANNOUNCEMENTS_PATCH_OK')
