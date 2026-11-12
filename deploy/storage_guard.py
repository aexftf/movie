"""Fail closed on storage loss, before any catalog mutation or media write."""
import functools
import json
import os
import stat
import threading
import time
from pathlib import Path

CONFIG = Path('/var/lib/shortmax/storage-config.json')
STATE = Path('/var/lib/shortmax/drama-state.json')
LOCK = threading.RLock()
last_backup = 0

def assert_storage():
    config = json.loads(CONFIG.read_text())
    mount = config['mount']
    device = os.stat('/dev/disk/by-uuid/' + config['uuid'])
    if not stat.S_ISBLK(device.st_mode) or not os.path.ismount(mount):
        raise RuntimeError('视频数据盘未挂载，请等待存储恢复；原剧集记录已保留')
    if os.stat(mount).st_dev != device.st_rdev:
        raise RuntimeError('视频数据盘身份不匹配，已暂停写入')
    fs = os.statvfs(mount)
    if fs.f_flag & os.ST_RDONLY:
        raise RuntimeError('视频数据盘为只读状态，已暂停写入')
    return {'ok': True, 'totalBytes': fs.f_blocks * fs.f_frsize, 'availableBytes': fs.f_bavail * fs.f_frsize}

def backup_catalog():
    global last_backup
    # Validate even when a recent backup exists; an unreadable catalog must
    # never be treated as an empty list and replaced by an old browser cache.
    raw = STATE.read_bytes()
    data = json.loads(raw)
    if not isinstance(data.get('dramas'), list):
        raise ValueError('短剧目录异常，已暂停修改，请恢复目录备份')
    if time.monotonic() - last_backup < 300:
        return
    folder = STATE.parent / 'catalog-backups'
    folder.mkdir(exist_ok=True)
    target = folder / ('catalog-%s-%s.json' % (time.strftime('%Y%m%d-%H%M%S'), time.time_ns()))
    with target.open('xb') as out:
        out.write(raw); out.flush(); os.fsync(out.fileno())
    last_backup = time.monotonic()
    # Keep a bounded set of metadata snapshots; never remove media here.
    for old in sorted(folder.glob('catalog-*.json'))[:-288]:
        old.unlink()

def guard(method):
    @functools.wraps(method)
    def wrapped(handler, *args, **kwargs):
        path = handler.path.split('?', 1)[0]
        media = path in ('/api/drama-state', '/api/drama-delete', '/api/drama-retry', '/api/upload', '/api/storage-health')
        if not media:
            return method(handler, *args, **kwargs)
        try:
            health = assert_storage()
        except Exception:
            handler.send_json(503, {'error': '视频存储未就绪，已暂停上传和目录修改；现有记录不会被清空或自动下架'})
            return
        if path == '/api/storage-health':
            handler.send_json(200, health); return
        if path == '/api/upload':
            return method(handler, *args, **kwargs)
        with LOCK:
            try:
                backup_catalog()
            except Exception:
                handler.send_json(503, {'error': '短剧目录读取或备份失败，已暂停修改'})
                return
            return method(handler, *args, **kwargs)
    return wrapped
