#!/usr/bin/env python3
"""cpolar 恢复后的一键重建脚本。

做四件事：
  1. 杀掉残留的 cpolar http 隧道进程（保留 daemon）
  2. 重建隧道（默认只建「后端 3180」一条，用于网关回调）
  3. 从 cpolar 检查页解析新公网地址
  4. 把 payment-config.130.live.json 的 publicOrigin 改成新地址

注意：cpolar 免费版**同时起两条隧道会抢同一个子域名**，后起的把先起的顶掉。
所以默认只起后端隧道（纯回调场景够用）。前端页面请单独用
start-frontend-tunnel.sh 起，并接受它可能顶掉后端隧道。

用法：
  python recover-tunnel.py                   # 只建后端隧道（推荐，用于回调）
  python recover-tunnel.py --with-frontend   # 额外起前端隧道（会抢占域名）
  python recover-tunnel.py --backend-port 3180 --frontend-port 5173
"""
import argparse, json, os, re, shutil, socket, ssl, subprocess, sys, time, urllib.request

sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__))
CPOLAR = r'D:/cpolar/cpolar.exe'
TOKEN = 'YTliZjY0MDctMjgyMS00NzA3LThjZjYtMTA5MzNiYmRmMzY3'
CONFIG = os.path.join(HERE, 'payment-config.130.live.json')
PROXY = ('127.0.0.1', 61407)
URL_RE = r'https://[a-z0-9]+(?:\.r\d+)?(?:\.vip)?\.cpolar\.(?:top|cn|io)'


def ok(msg):    print(f'  [OK]   {msg}')
def info(msg):  print(f'  [info] {msg}')
def fail(msg):  print(f'  [FAIL] {msg}'); sys.exit(1)


def kill_tunnel_procs():
    """只结束 `cpolar http <port>` 形式的隧道进程，不动 start-all 的 daemon。"""
    import psutil
    killed = []
    for p in psutil.process_iter(['pid', 'name', 'cmdline']):
        try:
            if (p.info['name'] or '').lower() != 'cpolar.exe':
                continue
            cmd = ' '.join(p.info['cmdline'] or [])
            if ' http ' in cmd and 'start-all' not in cmd:
                p.kill()
                killed.append(p.info['pid'])
        except Exception:
            pass
    return killed


def start_tunnel(port, inspect_port):
    # cpolar 会读取 HTTP_PROXY/HTTPS_PROXY，把自己的出站连接也塞进本地代理，
    # 结果隧道显示 established 但数据通道 StartProxy 注册失败，外部一律 502。
    # 必须剥离全部代理变量，让它直连隧道服务器。
    env = {k: v for k, v in os.environ.items()
           if k.upper() not in ('HTTP_PROXY', 'HTTPS_PROXY', 'ALL_PROXY', 'NO_PROXY',
                                'http_proxy', 'https_proxy', 'all_proxy', 'no_proxy')}
    args = [CPOLAR, 'http', str(port), f'-authtoken={TOKEN}',
            f'-inspect-addr=127.0.0.1:{inspect_port}', '-log=stdout']
    log = os.path.join(HERE, f'cpolar-{port}.log')
    fh = open(log, 'w', encoding='utf-8')
    proc = subprocess.Popen(args, stdout=fh, stderr=subprocess.STDOUT,
                            cwd=os.path.dirname(CPOLAR), env=env,
                            creationflags=getattr(subprocess, 'CREATE_NEW_PROCESS_GROUP', 0))
    return proc, log


def read_public_url(inspect_port, timeout=45):
    """从 cpolar 检查页提取 https 公网地址。"""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            body = urllib.request.urlopen(
                f'http://127.0.0.1:{inspect_port}/', timeout=5).read().decode('utf-8', 'ignore')
            found = re.findall(URL_RE, body)
            if found:
                return sorted(set(found))[0]
        except Exception:
            pass
        time.sleep(2)
    return None


def reachable(url, timeout=25):
    """从公网侧验证隧道真的能打通（走代理，避开回环问题）。"""
    host = url.split('//', 1)[1].split('/', 1)[0]
    try:
        s = socket.create_connection(PROXY, timeout=10)
        s.sendall(f'CONNECT {host}:443 HTTP/1.1\r\nHost: {host}:443\r\n\r\n'.encode())
        if b'200' not in s.recv(4096).splitlines()[0]:
            return False, 'CONNECT 被拒'
        ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
        ss = ctx.wrap_socket(s, server_hostname=host)
        req = f'GET /api/payments/config HTTP/1.1\r\nHost: {host}\r\nUser-Agent: Mozilla/5.0\r\nConnection: close\r\n\r\n'
        ss.sendall(req.encode())
        buf = b''
        ss.settimeout(timeout)
        while len(buf) < 65536:
            chunk = ss.recv(8192)
            if not chunk:
                break
            buf += chunk
        ss.close()
        head = buf.split(b'\r\n', 1)[0].decode(errors='replace')
        return ('200' in head), head
    except Exception as e:
        return False, f'{type(e).__name__}: {str(e)[:70]}'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--backend-port', type=int, default=3180)
    ap.add_argument('--frontend-port', type=int, default=5173)
    ap.add_argument('--with-frontend', action='store_true',
                    help='额外起前端隧道（免费版会与后端抢同一子域名，谨慎使用）')
    a = ap.parse_args()

    print('=== 1/4 清理旧隧道进程 ===')
    killed = kill_tunnel_procs()
    ok(f'结束 {len(killed)} 个隧道进程 {killed}' if killed else '无残留隧道进程')
    time.sleep(2)

    print('\n=== 2/4 重建隧道 ===')
    b_proc, b_log = start_tunnel(a.backend_port, 4060)
    info(f'后端隧道 PID={b_proc.pid}  {a.backend_port} -> 日志 {b_log}')
    time.sleep(10)   # 等隧道真正 established，再解析地址
    frontend_url = None
    if a.with_frontend:
        f_proc, f_log = start_tunnel(a.frontend_port, 4061)
        info(f'前端隧道 PID={f_proc.pid}  {a.frontend_port} -> 日志 {f_log}')
        time.sleep(10)

    print('\n=== 3/4 解析公网地址 ===')
    backend_url = read_public_url(4060)
    if not backend_url:
        fail('拿不到后端隧道地址；看 cpolar-3180.log')
    ok(f'后端 {backend_url}')
    if a.with_frontend:
        frontend_url = read_public_url(4061)
        ok(f'前端 {frontend_url or "(未取到)"}')
        if frontend_url == backend_url:
            info('⚠️ 两条隧道拿到同一域名（免费版抢占）——回调请以实际指向 3180 的那条为准')

    print('\n=== 4/4 公网可达性 + 写回配置 ===')
    # cpolar 免费版数据通道有波动，重试数次再下结论
    r_ok, r_detail = False, ''
    for attempt in range(5):
        r_ok, r_detail = reachable(backend_url)
        if r_ok:
            break
        time.sleep(2)
    if r_ok:
        ok(f'后端隧道公网可达: {r_detail}（第 {attempt+1} 次尝试）')
    else:
        info(f'后端隧道暂不可达: {r_detail}（已重试 5 次；检查 cpolar-3180.log 有无 StartProxy timeout）')

    cfg = json.load(open(CONFIG, encoding='utf-8'))
    old = cfg.get('publicOrigin')
    if old != backend_url:
        shutil.copy2(CONFIG, CONFIG + '.bak')
        cfg['publicOrigin'] = backend_url
        json.dump(cfg, open(CONFIG, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
        ok(f'publicOrigin: {old} -> {backend_url}（备份 {os.path.basename(CONFIG)}.bak）')
    else:
        ok(f'publicOrigin 无需变更: {backend_url}')

    print('\n回调地址: ' + backend_url + '/api/payments/notify')
    if frontend_url:
        print('前端页面: ' + frontend_url + '/#/pages/recharge/recharge')
    print('\n注意：隧道进程在后台持续运行，不要关闭本终端外的进程。')


if __name__ == '__main__':
    main()
