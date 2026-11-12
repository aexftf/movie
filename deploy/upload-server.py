#!/usr/bin/env python3
import cgi
import glob
import hashlib
import hmac
import json
import math
import os
import re
import secrets
import shutil
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# Store large media on the mounted data disk; the web app keeps the same
# /uploads/... URLs through the Nginx alias.
ROOT = '/data/shortmax-uploads'
STATE_FILE = '/var/lib/shortmax/drama-state.json'
SESSION_DIR = '/var/lib/shortmax/upload-sessions'
USER_FILE = '/var/lib/shortmax/users.json'
CHAT_FILE = '/var/lib/shortmax/chats.json'
WITHDRAWAL_FILE = '/var/lib/shortmax/withdrawals.json'
CONFIG_FILE = '/var/lib/shortmax/app-config.json'
# 2026-10-01：客服自动回复配置。单独一个文件，绝不并入 CONFIG_FILE ——
# 因为 GET /api/config 是完全公开无鉴权的，规则与话术不能被公开。
AUTO_REPLY_FILE = '/var/lib/shortmax/auto-reply.json'
from storage_guard import assert_storage, guard
assert_storage()  # Must precede directory creation.

MAX_FILE = 5 * 1024 * 1024 * 1024
os.makedirs(os.path.join(ROOT, 'images'), exist_ok=True)
os.makedirs(os.path.join(ROOT, 'videos'), exist_ok=True)
os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
os.makedirs(SESSION_DIR, exist_ok=True)
# A 4GB VM cannot safely transcode several long HEVC files at once. Queue
# conversions so concurrent browser uploads do not exhaust memory and return
# intermittent 500 responses.
TRANSCODE_LOCK = threading.BoundedSemaphore(1)
# Allow a few uploads to use the available network bandwidth concurrently.
# CPU-heavy codec conversion remains serialized by TRANSCODE_LOCK.
UPLOAD_LOCK = threading.BoundedSemaphore(3)
USER_LOCK = threading.RLock()
CHAT_LOCK = threading.RLock()
AUTO_REPLY_LOCK = threading.RLock()
WITHDRAWAL_LOCK = threading.RLock()
# 2026-10-09 邀请机制改版：取消「一次性返现」（原 ¥200 / 荣耀 ¥500），
# 改为按下级「当前」档位给邀请人「每日补贴」。历史已发的一次性奖励不追回。
# 这些等级的会员作为「邀请人」时不享受任何邀请收益（含每日补贴）。
# 只影响邀请人自身等级，与下级开通什么档位无关。
REFERRAL_EXCLUDED_INVITER_LEVELS = ('experience',)
# 每日补贴标准：按下级当前档位逐日累加给邀请人，**可叠加**。
# 体验版（experience）与普通（none）刻意不在表内 —— 不产生补贴。
# ★ 2026-10-15 新增至尊档：上一级每拉到一个「至尊会员」下级，每天多得 ¥300（可叠加）。
# ★ 2026-10-16 新增「无双会员」¥90000：按下级档位与充值价 1/150 的既有比例，每天多得 ¥600（可叠加）。
DAILY_REFERRAL_REWARDS = {'gold': 20, 'diamond': 40, 'honor': 100, 'supreme': 300, 'wushuang': 600}
# 每日结算时刻（服务器本地时间 = 北京时间）。
REFERRAL_SETTLE_HOUR, REFERRAL_SETTLE_MINUTE = 0, 30
# 后台把用户设为付费会员时自动写入的到期天数，也是每日补贴的停发依据。
REFERRAL_MEMBER_DAYS = 365
# 每个账号最多能拥有的「直属下级」数量。
# ★ 2026-10-10 由 10 上调为 100（用户要求）。这个数字同时决定：
#   ① 注册时邀请人已满则拒绝（409）② /api/referrals 的 remaining ③ 前端 x / N 的展示。
#   ★ 改这一个常量即可，前端从接口读 maxDirect，不再写死。
MAX_DIRECT_REFERRALS = 100
WATCH_REWARD_PER_SETTLEMENT = 1
# 单次结算（每 10 秒）允许发放的上限，按档位。荣耀 5 元、至尊 15 元、无双 30 元；其余档位走默认值。
# ★ 原来这里写的是 `5 if level == 'honor' else 1`，新增至尊档时必须一并改，
#   否则客户端请求 15 会被服务端砍回 1，至尊会员的「每 10 秒 15 元」永远发不出来。
WATCH_REWARD_MAX_PER_SETTLEMENT = {'honor': 5, 'supreme': 15, 'wushuang': 30}
DAILY_WATCH_CAPS = {'none': 0.5, 'silver': 100, 'gold': 100, 'diamond': 200, 'experience': 15, 'honor': 500, 'supreme': 1500, 'wushuang': 3000}

# ★ 提现「收款信息」自 2026-10-15 起有两种形态，二者取一：
#   ① 已上传的收款二维码图片路径（微信 / 支付宝 / U 二维码）；② USDT（TRC20）地址文本。
#   银行卡已下线，不再作为提现方式。
#   行内 payoutType 记录是哪一种（'image' / 'usdt'），后台据此决定渲染 <image> 还是文本。
WITHDRAW_IMAGE_RE = re.compile(r'^/uploads/images/[A-Za-z0-9._/-]+$')
WITHDRAW_TRC20_RE = re.compile(r'^T[1-9A-HJ-NP-Za-km-z]{33}$')

def calculate_watch_earning(user, requested):
    """Apply viewing caps without counting referral rewards as viewing income."""
    requested = min(max(0, float(requested)), WATCH_REWARD_MAX_PER_SETTLEMENT.get(user.get('memberLevel'), WATCH_REWARD_PER_SETTLEMENT))
    level = user.get('memberLevel', 'none')
    daily_remaining = max(0, DAILY_WATCH_CAPS.get(level, 0.5) - float(user.get('todayEarnings', 0)))
    watch_earnings = max(0, float(user.get('watchEarnings', float(user.get('totalEarnings', 0)) - float(user.get('referralEarnings', 0)))))
    if level == 'none':
        return round(min(requested, daily_remaining, max(0, 0.5 - watch_earnings)), 2), watch_earnings
    return round(min(requested, daily_remaining), 2), watch_earnings

def load_users():
    try:
        with open(USER_FILE, 'r', encoding='utf-8') as source:
            data = json.load(source)
            return data if isinstance(data, dict) else {'users': [], 'tokens': {}}
    except (FileNotFoundError, json.JSONDecodeError):
        return {'users': [], 'tokens': {}}

def save_users(data):
    temp = USER_FILE + '.tmp'
    with open(temp, 'w', encoding='utf-8') as target:
        json.dump(data, target, ensure_ascii=False)
    os.replace(temp, USER_FILE)

def ensure_invite_codes(data):
    users = data.setdefault('users', [])
    used = {str(item.get('inviteCode') or '').upper() for item in users if item.get('inviteCode')}
    changed = False
    alphabet = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
    for user in users:
        if user.get('inviteCode'):
            continue
        while True:
            code = 'SM' + ''.join(secrets.choice(alphabet) for _ in range(6))
            if code not in used:
                break
        user['inviteCode'] = code
        used.add(code)
        changed = True
    return changed

def settle_daily_referral_rewards(data, today=None):
    """按下级「当前」会员档位，给邀请人发放当日补贴。

    幂等：同一天只结算一次（靠 data['referralSettleDay'] 标记），
    所以服务重启、多线程/多请求并发触发都不会重复发钱。
    降级 / 到期 / 退款 → 次日起自然停发；**已发的绝不追回**。
    返回 True 表示「本次执行了结算，调用方需要保存数据」。
    """
    today = today or time.strftime('%Y-%m-%d')
    if str(data.get('referralSettleDay') or '') == today:
        return False
    users = data.get('users', [])
    index = {str(item.get('id')): item for item in users}
    for member in users:
        amount = DAILY_REFERRAL_REWARDS.get(member.get('memberLevel', 'none'))
        if not amount:
            continue
        # 到期日当天仍算会员（用 < 而非 <=），次日起停发。
        expire = str(member.get('memberExpire') or '')
        if expire and expire < today:
            continue
        inviter = index.get(str(member.get('inviterId') or ''))
        if inviter is None or inviter is member:
            continue
        if inviter.get('memberLevel', 'none') in REFERRAL_EXCLUDED_INVITER_LEVELS:
            continue
        if not inviter.get('enabled', True):
            continue
        inviter['balance'] = round(float(inviter.get('balance', 0)) + amount, 2)
        inviter['totalEarnings'] = round(float(inviter.get('totalEarnings', 0)) + amount, 2)
        inviter['referralEarnings'] = round(float(inviter.get('referralEarnings', 0)) + amount, 2)
    data['referralSettleDay'] = today
    return True

def _referral_settle_worker():
    """后台线程：每天 00:30 之后结算一次当日邀请补贴。

    结算本身幂等，所以这里每 10 分钟探一次即可；
    服务重启、多线程并发都不会重复发钱。
    """
    while True:
        try:
            now = time.localtime()
            if (now.tm_hour, now.tm_min) >= (REFERRAL_SETTLE_HOUR, REFERRAL_SETTLE_MINUTE):
                with USER_LOCK:
                    data = load_users()
                    if settle_daily_referral_rewards(data):
                        save_users(data)
        except Exception:
            pass   # 结算异常绝不能拖垮主服务
        time.sleep(600)

def password_hash(password, salt):
    return hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt.encode('ascii'), 180000).hex()

def public_user(user):
    hidden = {'passwordHash', 'passwordSalt'}
    return {key: value for key, value in user.items() if key not in hidden}

def bearer_token(handler):
    value = handler.headers.get('Authorization', '')
    return value[7:].strip() if value.startswith('Bearer ') else ''

def find_authenticated_user(handler, data):
    user_id = data.get('tokens', {}).get(bearer_token(handler))
    return next((item for item in data.get('users', []) if item.get('id') == user_id), None)

def read_json_body(handler, limit=1024 * 1024):
    length = int(handler.headers.get('content-length', '0'))
    if length <= 0 or length > limit:
        raise ValueError('invalid request size')
    return json.loads(handler.rfile.read(length).decode('utf-8'))

def load_chats():
    try:
        with open(CHAT_FILE, 'r', encoding='utf-8') as source:
            data = json.load(source)
            return data if isinstance(data, dict) else {'conversations': {}}
    except (FileNotFoundError, json.JSONDecodeError):
        return {'conversations': {}}

def save_chats(data):
    temp = CHAT_FILE + '.tmp'
    with open(temp, 'w', encoding='utf-8') as target:
        json.dump(data, target, ensure_ascii=False)
    os.replace(temp, CHAT_FILE)

def load_withdrawals():
    try:
        with open(WITHDRAWAL_FILE, 'r', encoding='utf-8') as source:
            data = json.load(source)
            return data if isinstance(data, list) else []
    except (FileNotFoundError, json.JSONDecodeError):
        return []

def save_withdrawals(data):
    temp = WITHDRAWAL_FILE + '.tmp'
    with open(temp, 'w', encoding='utf-8') as target:
        json.dump(data, target, ensure_ascii=False)
    os.replace(temp, WITHDRAWAL_FILE)

def load_config():
    try:
        with open(CONFIG_FILE, 'r', encoding='utf-8') as source:
            data = json.load(source)
            return data if isinstance(data, dict) else {'wechatId': 'shortmax_service'}
    except (FileNotFoundError, json.JSONDecodeError):
        return {'wechatId': 'shortmax_service'}

def save_config(data):
    temp = CONFIG_FILE + '.tmp'
    with open(temp, 'w', encoding='utf-8') as target:
        json.dump(data, target, ensure_ascii=False)
    os.replace(temp, CONFIG_FILE)

def chat_message(role, text, auto=False):
    now = time.time()
    message = {'id': 'M{}{}'.format(int(now * 1000), secrets.randbelow(1000)), 'role': role,
               'text': text, 'createdAt': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(now))}
    if auto:
        # ★ 刻意不新增 role='bot'：两端模板都用 :class="message.role" 驱动 CSS，
        #   新增角色会让气泡失去样式。用 agent + auto 标记，向后完全兼容。
        message['auto'] = True
    return message


# ---------------------------------------------------------------------------
# 客服自动回复（2026-10-01）
# 设计要点：全部在服务端判定，不依赖后台页面是否打开；每条用户消息最多回一条。
# ---------------------------------------------------------------------------
AUTO_REPLY_LIMITS = {'rules': 50, 'keywords_per_rule': 20, 'keyword_len': 30,
                     'reply_len': 1000, 'text_len': 500, 'cooldown': 1440}

def default_auto_reply():
    return {
        'enabled': False,
        'welcome': {'enabled': True,
                    'text': '您好，欢迎联系剧享客服！客服时间：每天 12:00–24:00（北京时间）。请留言描述您的问题，客服会在工作时间内尽快回复您。'},
        'offHours': {'enabled': False, 'start': '12:00', 'end': '24:00',
                     'text': '客服当前不在线（工作时间 12:00–24:00），您的留言我们上线后会尽快处理。'},
        'rules': [],
        'fallback': {'enabled': False, 'cooldownMinutes': 30,
                     'text': '您好，已收到您的消息，客服会在工作时间内尽快回复您。'},
        'humanTakeoverMinutes': 10,
    }

def load_auto_reply():
    """读不到/损坏一律降级为「不回复」，绝不影响正常收发。"""
    try:
        with open(AUTO_REPLY_FILE, 'r', encoding='utf-8') as source:
            data = json.load(source)
            return data if isinstance(data, dict) else default_auto_reply()
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return default_auto_reply()

def save_auto_reply(data):
    temp = AUTO_REPLY_FILE + '.tmp'
    with open(temp, 'w', encoding='utf-8') as target:
        json.dump(data, target, ensure_ascii=False, indent=2)
    os.replace(temp, AUTO_REPLY_FILE)

def _auto_reply_ts(value):
    try:
        return time.mktime(time.strptime(str(value), '%Y-%m-%d %H:%M:%S'))
    except (ValueError, TypeError):
        return None

def _auto_reply_clock(value):
    """把 'HH:MM' 解析成当天分钟数（0~1440）。'24:00' 视为当天结束。

    非法输入返回 None。★ 必须单独支持 24:00 —— 默认工作时间就是 12:00–24:00，
    早期写成 0<=hh<24 会导致默认配置存不进去，且 24:00 被当成「永远在工作时间」。
    """
    try:
        hh, mm = [int(x) for x in str(value).strip().split(':')]
    except (ValueError, TypeError, AttributeError):
        return None
    if not (0 <= mm < 60):
        return None
    if hh == 24 and mm == 0:
        return 1440
    if not (0 <= hh < 24):
        return None
    return hh * 60 + mm

def _auto_reply_is_off_hours(off_hours, now):
    """True 表示「当前不在工作时间」。跨天区间（如 22:00–08:00）也支持。"""
    try:
        start = _auto_reply_clock(off_hours.get('start'))
        end = _auto_reply_clock(off_hours.get('end'))
    except AttributeError:
        return False
    if start is None or end is None or start == end:
        return False
    local = time.localtime(now)
    current = local.tm_hour * 60 + local.tm_min
    if start < end:
        return not (start <= current < end)
    return not (current >= start or current < end)

def _auto_reply_cooldown(config, reason):
    if reason == 'fallback':
        try:
            return max(0.0, float((config.get('fallback') or {}).get('cooldownMinutes') or 0))
        except (TypeError, ValueError):
            return 0.0
    for rule in config.get('rules') or []:
        if isinstance(rule, dict) and str(rule.get('id') or '') == reason:
            try:
                return max(0.0, float(rule.get('cooldownMinutes') or 0))
            except (TypeError, ValueError):
                return 0.0
    return 0.0

def _auto_reply_pick(config, messages, now):
    """按优先级挑出候选回复，返回 (文案, 原因)。"""
    off_hours = config.get('offHours') or {}
    if off_hours.get('enabled') and _auto_reply_is_off_hours(off_hours, now):
        text = str(off_hours.get('text') or '').strip()
        if text:
            return text, 'offHours'

    latest_user = ''
    for item in reversed(messages):
        if item.get('role') == 'user':
            latest_user = str(item.get('text') or '')
            break
    needle = latest_user.strip().lower()
    # 图片消息（[图片]<url>）不参与关键词匹配，直接走兜底
    if needle and not needle.startswith('[图片]'):
        for rule in config.get('rules') or []:
            if not isinstance(rule, dict) or not rule.get('enabled'):
                continue
            keywords = [str(k).strip().lower() for k in (rule.get('keywords') or []) if str(k).strip()]
            if not keywords:
                continue
            hit = all(k in needle for k in keywords) if rule.get('match') == 'all' \
                else any(k in needle for k in keywords)
            if hit:
                text = str(rule.get('reply') or '').strip()
                if text:
                    return text, str(rule.get('id') or '')

    fallback = config.get('fallback') or {}
    if fallback.get('enabled'):
        text = str(fallback.get('text') or '').strip()
        if text:
            return text, 'fallback'
    return None, None

def decide_auto_reply(config, messages, now=None):
    """纯函数：决定是否自动回复。返回 (文案, 原因) 或 (None, None)。

    reasons: 'offHours' / '<rule id>' / 'fallback'
    不读写任何文件，便于单测。
    """
    if not isinstance(config, dict) or not config.get('enabled'):
        return None, None
    if now is None:
        now = time.time()
    messages = messages or []

    # ① 人工接管：最近一条「人工」回复还在窗口内 -> 机器闭嘴
    try:
        takeover = max(0.0, float(config.get('humanTakeoverMinutes') or 0)) * 60
    except (TypeError, ValueError):
        takeover = 0.0
    if takeover > 0:
        for item in reversed(messages):
            if item.get('role') != 'agent':
                continue
            if item.get('auto'):
                continue          # 自动回复不算人工，继续往前找
            stamp = _auto_reply_ts(item.get('createdAt'))
            if stamp is not None and now - stamp < takeover:
                return None, None
            break

    text, reason = _auto_reply_pick(config, messages, now)
    if text is None:
        return None, None

    # ② 冷却：同类回复（同规则/兜底）在窗口内不重复
    cooldown = _auto_reply_cooldown(config, reason)
    if cooldown > 0:
        for item in reversed(messages):
            if not item.get('auto'):
                continue
            if str(item.get('autoRule') or '') != reason:
                continue
            stamp = _auto_reply_ts(item.get('createdAt'))
            if stamp is not None and now - stamp < cooldown * 60:
                return None, None
            break
    return text, reason

def validate_auto_reply(payload):
    """保存前校验并归一化，返回干净的配置。不合规直接抛 ValueError。"""
    if not isinstance(payload, dict):
        raise ValueError('配置格式错误')
    clean = default_auto_reply()
    clean['enabled'] = payload.get('enabled') is True

    welcome = payload.get('welcome') or {}
    if not isinstance(welcome, dict):
        raise ValueError('欢迎语格式错误')
    welcome_text = str(welcome.get('text') or '').strip()
    if len(welcome_text) > AUTO_REPLY_LIMITS['text_len']:
        raise ValueError('欢迎语不能超过 %d 字' % AUTO_REPLY_LIMITS['text_len'])
    clean['welcome'] = {'enabled': welcome.get('enabled') is not False, 'text': welcome_text}

    off = payload.get('offHours') or {}
    if not isinstance(off, dict):
        raise ValueError('工作时间格式错误')
    off_text = str(off.get('text') or '').strip()
    if len(off_text) > AUTO_REPLY_LIMITS['text_len']:
        raise ValueError('非工作时间文案不能超过 %d 字' % AUTO_REPLY_LIMITS['text_len'])
    start, end = str(off.get('start') or '12:00').strip(), str(off.get('end') or '24:00').strip()
    start_min, end_min = _auto_reply_clock(start), _auto_reply_clock(end)
    if start_min is None:
        raise ValueError('工作时间开始时间格式应为 HH:MM（00:00~23:59）')
    if end_min is None:
        raise ValueError('工作时间结束时间格式应为 HH:MM（00:00~24:00）')
    if start_min == 1440:
        raise ValueError('工作时间开始时间不能是 24:00')
    if start_min == end_min:
        raise ValueError('工作时间的开始与结束不能相同')
    clean['offHours'] = {'enabled': off.get('enabled') is True, 'start': start, 'end': end, 'text': off_text}

    rules = payload.get('rules') or []
    if not isinstance(rules, list):
        raise ValueError('规则列表格式错误')
    if len(rules) > AUTO_REPLY_LIMITS['rules']:
        raise ValueError('规则最多 %d 条' % AUTO_REPLY_LIMITS['rules'])
    seen_ids, clean_rules = set(), []
    for index, rule in enumerate(rules):
        if not isinstance(rule, dict):
            raise ValueError('第 %d 条规则格式错误' % (index + 1))
        keywords = []
        for keyword in rule.get('keywords') or []:
            keyword = str(keyword).strip()
            if not keyword:
                continue
            if len(keyword) > AUTO_REPLY_LIMITS['keyword_len']:
                raise ValueError('第 %d 条规则的关键词「%s」超过 %d 字'
                                 % (index + 1, keyword[:10], AUTO_REPLY_LIMITS['keyword_len']))
            if keyword.lower() not in [k.lower() for k in keywords]:
                keywords.append(keyword)
        if len(keywords) > AUTO_REPLY_LIMITS['keywords_per_rule']:
            raise ValueError('第 %d 条规则的关键词最多 %d 个'
                             % (index + 1, AUTO_REPLY_LIMITS['keywords_per_rule']))
        reply = str(rule.get('reply') or '').strip()
        if len(reply) > AUTO_REPLY_LIMITS['reply_len']:
            raise ValueError('第 %d 条规则的回复不能超过 %d 字'
                             % (index + 1, AUTO_REPLY_LIMITS['reply_len']))
        rule_id = str(rule.get('id') or '').strip() or 'R%d' % (index + 1)
        if rule_id in seen_ids:
            rule_id = '%s-%d' % (rule_id, index + 1)
        seen_ids.add(rule_id)
        try:
            cooldown = max(0.0, min(float(rule.get('cooldownMinutes') or 0), AUTO_REPLY_LIMITS['cooldown']))
        except (TypeError, ValueError):
            cooldown = 0.0
        clean_rules.append({'id': rule_id, 'enabled': rule.get('enabled') is not False,
                            'name': str(rule.get('name') or '').strip()[:40],
                            'match': 'all' if rule.get('match') == 'all' else 'any',
                            'keywords': keywords, 'reply': reply, 'cooldownMinutes': cooldown})
    clean['rules'] = clean_rules

    fallback = payload.get('fallback') or {}
    if not isinstance(fallback, dict):
        raise ValueError('兜底回复格式错误')
    fallback_text = str(fallback.get('text') or '').strip()
    if len(fallback_text) > AUTO_REPLY_LIMITS['text_len']:
        raise ValueError('兜底文案不能超过 %d 字' % AUTO_REPLY_LIMITS['text_len'])
    try:
        fallback_cd = max(0.0, min(float(fallback.get('cooldownMinutes') or 0), AUTO_REPLY_LIMITS['cooldown']))
    except (TypeError, ValueError):
        fallback_cd = 0.0
    clean['fallback'] = {'enabled': fallback.get('enabled') is True,
                         'text': fallback_text, 'cooldownMinutes': fallback_cd}

    try:
        takeover = max(0.0, min(float(payload.get('humanTakeoverMinutes') or 0), AUTO_REPLY_LIMITS['cooldown']))
    except (TypeError, ValueError):
        takeover = 0.0
    clean['humanTakeoverMinutes'] = takeover
    return clean


def session_path(drama_id):
    safe_id = re.sub(r'[^a-zA-Z0-9_-]', '', str(drama_id or ''))
    return os.path.join(SESSION_DIR, safe_id + '.json') if safe_id else ''

def load_session(drama_id):
    try:
        with open(session_path(drama_id), 'r', encoding='utf-8') as source:
            return json.load(source)
    except (FileNotFoundError, json.JSONDecodeError):
        return {'episodes': []}

def save_session(drama_id, manifest):
    path = session_path(drama_id)
    if not path: return
    temp = path + '.tmp'
    with open(temp, 'w', encoding='utf-8') as target:
        json.dump(manifest, target, ensure_ascii=False)
    os.replace(temp, path)

def cleanup_orphaned_videos(max_age=24 * 3600):
    return 0  # Media deletion requires an explicit operator action.

def normalize_video(path):
    """Convert codecs unsupported by mobile WebViews to H.264/AAC MP4."""
    try:
        probe = subprocess.run(
            ['ffprobe', '-v', 'error', '-select_streams', 'v:0',
             '-show_entries', 'stream=codec_name', '-of', 'csv=p=0', path],
            capture_output=True, text=True, timeout=30, check=False
        )
        codec = probe.stdout.strip().splitlines()[0] if probe.stdout.strip() else ''
    except (FileNotFoundError, subprocess.SubprocessError):
        codec = ''
    if codec == 'h264' and path.lower().endswith('.mp4'):
        return path
    converted = path + '.h264.mp4'
    with TRANSCODE_LOCK:
        print('transcode start {}'.format(os.path.basename(path)), flush=True)
        result = subprocess.run(
            ['ffmpeg', '-y', '-i', path, '-map', '0:v:0', '-map', '0:a?',
             '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '25', '-threads', '0',
             '-c:a', 'aac', '-movflags', '+faststart', converted],
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=7200, check=False
        )
    if result.returncode != 0 or not os.path.isfile(converted) or os.path.getsize(converted) == 0:
        try: os.remove(converted)
        except FileNotFoundError: pass
        detail = result.stderr.decode('utf-8', 'replace')[-500:] if isinstance(result.stderr, bytes) else str(result.stderr)[-500:]
        print('transcode failed {}: {}'.format(os.path.basename(path), detail), flush=True)
        raise RuntimeError('video conversion failed: {}'.format(detail))
    os.replace(converted, path)
    print('transcode done {}'.format(os.path.basename(path)), flush=True)
    return path

class UploadHandler(BaseHTTPRequestHandler):
    @guard
    def do_GET(self):
        if self.path == '/api/config':
            # 只额外暴露欢迎语文案（每个用户都会看到，公开无妨）。
            # 规则、关键词、话术一律不在这里返回。
            payload = load_config()
            with AUTO_REPLY_LOCK:
                auto = load_auto_reply()
            welcome = auto.get('welcome') or {}
            payload['welcomeText'] = str(welcome.get('text') or '').strip() \
                if welcome.get('enabled') is not False else ''
            self.send_json(200, payload); return
        if self.path == '/api/admin/auto-reply':
            with AUTO_REPLY_LOCK:
                self.send_json(200, {'config': load_auto_reply()}); return
        if self.path == '/api/withdrawals':
            with USER_LOCK:
                user = find_authenticated_user(self, load_users())
            if user is None or not user.get('enabled', True): self.send_json(401, {'error': '登录已失效'}); return
            with WITHDRAWAL_LOCK:
                rows = [item for item in load_withdrawals() if str(item.get('userId')) == str(user.get('id'))]
            self.send_json(200, {'withdrawals': rows}); return
        if self.path == '/api/admin/withdrawals':
            with WITHDRAWAL_LOCK: rows = load_withdrawals()
            with USER_LOCK: payouts = load_users().get('manualPayouts', [])
            self.send_json(200, {'withdrawals': rows, 'payouts': payouts}); return
        if self.path == '/api/chat':
            with USER_LOCK:
                user_data = load_users()
                user = find_authenticated_user(self, user_data)
            if user is None or not user.get('enabled', True):
                self.send_json(401, {'error': '登录已失效，请重新登录'}); return
            with CHAT_LOCK:
                chats = load_chats()
                conversation = chats.get('conversations', {}).get(str(user.get('id')), {})
            self.send_json(200, {'messages': conversation.get('messages', [])})
            return
        if self.path == '/api/admin/chats':
            with USER_LOCK:
                users = {str(item.get('id')): item for item in load_users().get('users', [])}
            with CHAT_LOCK:
                conversations = load_chats().get('conversations', {})
            result = []
            for user_id, conversation in conversations.items():
                messages = conversation.get('messages', [])
                if not messages: continue
                user = users.get(str(user_id), {})
                # 列表预览与「新消息弹窗」用的是 lastMessage。
                # 若末条是自动回复，会把机器人的话当成用户发来的内容，很误导 ——
                # 所以末条是 auto 时回退取上一条非自动消息。
                preview = messages[-1]
                if preview.get('auto'):
                    previous = next((m for m in reversed(messages) if not m.get('auto')), None)
                    if previous is not None:
                        preview = previous
                result.append({'userId': user_id, 'nickname': user.get('nickname') or user.get('username') or '未知用户',
                               'username': user.get('username', ''), 'phone': user.get('phone', ''),
                               'lastMessage': preview.get('text', ''), 'updatedAt': conversation.get('updatedAt', ''),
                               'unread': int(conversation.get('unread', 0))})
            result.sort(key=lambda item: item.get('updatedAt', ''), reverse=True)
            self.send_json(200, {'conversations': result})
            return
        if self.path.startswith('/api/admin/chats/'):
            user_id = self.path.rsplit('/', 1)[-1]
            with CHAT_LOCK:
                chats = load_chats()
                conversation = chats.setdefault('conversations', {}).setdefault(user_id, {'messages': [], 'unread': 0, 'updatedAt': ''})
                conversation['unread'] = 0
                save_chats(chats)
                messages = conversation.get('messages', [])
            self.send_json(200, {'messages': messages})
            return
        if self.path == '/api/users':
            with USER_LOCK:
                data = load_users()
                users = data.get('users', [])
                changed = ensure_invite_codes(data)
                if settle_daily_referral_rewards(data):
                    changed = True
                if changed:
                    save_users(data)
                counts = {str(item.get('id')): 0 for item in users}
                names = {str(item.get('id')): item.get('nickname') or item.get('username') for item in users}
                for item in users:
                    inviter = str(item.get('inviterId') or '')
                    if inviter in counts: counts[inviter] += 1
                result = []
                for item in users:
                    row = public_user(item)
                    row['inviterName'] = names.get(str(item.get('inviterId') or ''), '')
                    row['directCount'] = counts.get(str(item.get('id')), 0)
                    row['maxDirect'] = MAX_DIRECT_REFERRALS
                    result.append(row)
            self.send_json(200, {'users': result})
            return
        if self.path == '/api/referrals':
            with USER_LOCK:
                data = load_users()
                changed = ensure_invite_codes(data)
                if settle_daily_referral_rewards(data):
                    changed = True
                if changed:
                    save_users(data)
                users = data.get('users', [])
                user = find_authenticated_user(self, data)
                if user is None or not user.get('enabled', True):
                    self.send_json(401, {'error': '登录已失效，请重新登录'}); return
                direct = []
                for item in users:
                    if str(item.get('inviterId') or '') != str(user.get('id')):
                        continue
                    direct.append({'id': item.get('id'), 'nickname': item.get('nickname') or item.get('username'),
                                   'phone': item.get('phone', ''), 'memberLevel': item.get('memberLevel', 'none'),
                                   'createdAt': item.get('createdAt', ''),
                                   'memberExpire': item.get('memberExpire', ''),
                                   'dailyReward': DAILY_REFERRAL_REWARDS.get(item.get('memberLevel', 'none'), 0)})
            # 2026-10-09：一次性返现已取消，改为「每日补贴」。
            # dailyIncome = 当前名下每天能拿到的总额（供前端直接展示）。
            today = time.strftime('%Y-%m-%d')
            eligible = user.get('memberLevel', 'none') not in REFERRAL_EXCLUDED_INVITER_LEVELS
            daily_income = sum(item['dailyReward'] for item in direct
                               if not (item['memberExpire'] and item['memberExpire'] < today)) if eligible else 0
            self.send_json(200, {'inviteCode': user.get('inviteCode', ''), 'directCount': len(direct),
                                 'memberCount': len([item for item in direct if item.get('memberLevel') != 'none']),
                                 'referralEarnings': float(user.get('referralEarnings', 0)),
                                 'referralEligible': eligible,
                                 'dailyRewards': DAILY_REFERRAL_REWARDS,
                                 'dailyIncome': daily_income,
                                 'maxDirect': MAX_DIRECT_REFERRALS,
                                 'remaining': max(0, MAX_DIRECT_REFERRALS - len(direct)), 'users': direct})
            return
        if self.path == '/api/profile':
            with USER_LOCK:
                data = load_users()
                changed = ensure_invite_codes(data)
                if settle_daily_referral_rewards(data):
                    changed = True
                if changed:
                    save_users(data)
                user = find_authenticated_user(self, data)
            if user is None:
                self.send_json(401, {'error': '登录已失效，请重新登录'})
            elif not user.get('enabled', True):
                self.send_json(403, {'error': '该账号已被禁用'})
            else:
                self.send_json(200, {'user': public_user(user)})
            return
        if self.path != '/api/drama-state':
            self.send_error(404)
            return
        try:
            with open(STATE_FILE, 'r', encoding='utf-8') as source:
                state = json.load(source)
            changed = False
            for drama in state.get('dramas', []):
                if drama.get('serverRecovered'):
                    actual = [e for e in drama.get('episodes', []) if os.path.isfile(os.path.join(ROOT, 'videos', os.path.basename(e.get('url', ''))))]
                    if len(actual) != len(drama.get('episodes', [])):
                        drama['episodes'] = actual
                        drama['playableEpisodeCount'] = len(actual)
                        if not actual:
                            drama['isPublished'] = False
                            drama['uploadStatus'] = 'failed'
                        changed = True
                    continue
                urls = [drama.get('cover')] + [episode.get('url') for episode in drama.get('episodes', [])]
                missing = False
                for url in urls:
                    match = re.match(r'^/uploads/(videos|images)/([^/]+)$', str(url or ''))
                    if match and not os.path.isfile(os.path.join(ROOT, match.group(1), match.group(2))):
                        missing = True
                        break
                episodes = drama.get('episodes') or []
                expected = int(drama.get('episodeCount') or 0)
                # Reconcile an interrupted upload with its durable session.
                # The browser can disappear before it posts the final state;
                # in that case the session is still authoritative for which
                # episodes actually finished transcoding.  Never leave a
                # drama looking like it is uploading when a particular
                # episode has already failed.
                drama_id = str(drama.get('id') or '')
                if drama_id and expected > 0 and (drama.get('uploadStatus') in ('updating', 'uploading', 'failed') or (drama.get('uploadStatus') == 'ready' and len(episodes) < expected)):
                    manifest = load_session(drama_id)
                    ready = [item for item in manifest.get('episodes', []) if item.get('status') == 'ready']
                    failed = [item for item in manifest.get('episodes', []) if item.get('status') in ('failed', 'missing')]
                    if failed and len(ready) < expected:
                        ready.sort(key=lambda item: int(item.get('id', 0)))
                        attempted = [int(item.get('id', 0)) for item in manifest.get('episodes', [])]
                        # If the final expected file has already been tried,
                        # the queue reached the end. Publish the playable
                        # majority and skip only the explicitly bad files.
                        if ready and max(attempted, default=0) >= expected:
                            drama['episodes'] = ready
                            drama['sourceEpisodeCount'] = expected
                            drama['episodeCount'] = expected
                            drama['playableEpisodeCount'] = len(ready)
                            drama['skippedEpisodeIds'] = sorted([int(item.get('id', 0)) for item in failed])
                            drama['uploadCurrent'] = expected
                            drama['uploadProgress'] = 100
                            drama['uploadStatus'] = 'ready'
                            drama['isPublished'] = True
                            drama['description'] = '已跳过{}个问题文件，其余剧集可正常播放。'.format(len(failed))
                        else:
                            drama['episodes'] = ready
                            drama['uploadCurrent'] = min(expected, (max([int(item.get('id', 0)) for item in ready], default=0) + 1))
                            drama['uploadProgress'] = round(len(ready) / expected * 100, 1)
                            drama['uploadStatus'] = 'failed'
                            drama['isPublished'] = False
                            drama['description'] = '第{}集上传失败，点击继续上传即可重试。'.format(min([int(item.get('id', 0)) for item in failed]))
                        changed = True
                # A completed upload may have been marked failed by an older
                # server while the media directory was being migrated. Repair
                # that stale status as soon as all referenced files exist.
                if not missing and expected > 0 and len(episodes) >= expected and drama.get('uploadStatus') != 'ready':
                    drama['uploadStatus'] = 'ready'
                    drama['uploadProgress'] = 100
                    drama['uploadCurrent'] = expected
                    drama['isPublished'] = True
                    drama['description'] = '精彩短剧内容，敬请观看。'
                    changed = True
                elif drama.get('uploadStatus') == 'ready' and missing:
                    drama['isPublished'] = False
                    drama['uploadStatus'] = 'failed'
                    drama['description'] = '视频文件缺失，请删除后重新上传。'
                    changed = True
                if missing:
                    available = [ep for ep in drama.get('episodes', []) if not str(ep.get('url', '')).startswith('/uploads/') or os.path.isfile(os.path.join(ROOT, str(ep['url']).split('/uploads/', 1)[1]))]
                    drama['playableEpisodeCount'] = len(available)
                    drama['uploadProgress'] = round(len(available) / expected * 100, 1) if expected else 0
                    drama['description'] = '视频文件缺失：现有{}集，共{}集。请恢复原视频文件。'.format(len(available), expected)
                    changed = True
            if changed:
                temp = STATE_FILE + '.tmp'
                with open(temp, 'w', encoding='utf-8') as target: json.dump(state, target, ensure_ascii=False)
                os.replace(temp, STATE_FILE)
            self.send_json(200, state)
        except FileNotFoundError:
            self.send_json(200, {})
        except Exception as exc:
            print('upload error: {}'.format(exc), flush=True)
            self.send_json(500, {'error': str(exc)})

    @guard
    def do_POST(self):
        if self.path in ('/api/admin/debit', '/api/admin/withdraw-paid'):
            try:
                body = read_json_body(self)
                # Authorization is enforced by access_control before this method.
                if self.path == '/api/admin/withdraw-paid':
                    with WITHDRAWAL_LOCK:
                        rows = load_withdrawals()
                        row = next((r for r in rows if r.get('id') == body.get('id')), None)
                        if row is None: self.send_json(404, {'error': '申请不存在'}); return
                        if row.get('status') == 'processing':
                            row['status'] = 'success'
                            row['paidAt'] = time.strftime('%Y-%m-%d %H:%M:%S')
                            row['operator'] = self.access_actor
                            save_withdrawals(rows)
                    self.send_json(200, {'ok': True}); return
                amount = float(body.get('amount', 0))
                key = str(body.get('requestId', ''))
                note = str(body.get('note', '')).strip()[:200]
                if not math.isfinite(amount) or amount <= 0 or round(amount, 2) != amount or not key or not note:
                    self.send_json(400, {'error': '请输入有效金额和打款备注'}); return
                with USER_LOCK, WITHDRAWAL_LOCK:
                    data = load_users()
                    ledger = data.setdefault('manualPayouts', [])
                    if any(r.get('id') == key for r in ledger): self.send_json(200, {'ok': True}); return
                    user = next((u for u in data['users'] if u.get('id') == body.get('userId')), None)
                    if user is None: self.send_json(404, {'error': '用户不存在'}); return
                    if any(r.get('userId') == user['id'] and r.get('status') == 'processing' for r in load_withdrawals()):
                        self.send_json(409, {'error': '该用户有已扣款的提现申请，请在申请列表确认已打款，勿重复扣款'}); return
                    before = round(float(user.get('balance', 0)), 2)
                    if amount > before: self.send_json(400, {'error': '扣减金额不能超过余额'}); return
                    user['balance'] = round(before - amount, 2)
                    ledger.insert(0, {'id': key, 'userId': user['id'], 'nickname': user.get('nickname'), 'amount': amount, 'before': before, 'after': user['balance'], 'note': note, 'operator': self.access_actor, 'createdAt': time.strftime('%Y-%m-%d %H:%M:%S')})
                    save_users(data)
                self.send_json(200, {'ok': True})
            except Exception as exc: self.send_json(400, {'error': str(exc)})
            return
        if self.path == '/api/admin/auto-reply':
            # 自动回复配置保存。需 admin.config 权限（access_control.ADMIN_ROUTES 已登记）。
            # 走 validate_auto_reply 全量归一化：不合规直接 400 并返回中文原因。
            try:
                body = read_json_body(self, 64 * 1024)
                with AUTO_REPLY_LOCK:
                    config = validate_auto_reply(body)
                    save_auto_reply(config)
                self.send_json(200, {'ok': True, 'config': config})
            except ValueError as exc:
                self.send_json(400, {'error': str(exc)})
            except Exception as exc:
                self.send_json(400, {'error': '保存失败：{}'.format(exc)})
            return
        if self.path == '/api/admin/auto-reply/preview':
            # 规则试跑：传一段模拟用户消息，返回引擎会挑中的文案与命中原因。
            # 只读，不落盘、不产生真实会话 —— 让后台改规则前能先验一遍。
            try:
                body = read_json_body(self, 16 * 1024)
                sample = str(body.get('text') or '').strip()[:AUTO_REPLY_LIMITS['text_len']]
                with AUTO_REPLY_LOCK:
                    config = load_auto_reply()
                if isinstance(body.get('config'), dict):
                    # 允许带未保存的草稿来试跑，方便边改边看。
                    try:
                        config = validate_auto_reply(body['config'])
                    except ValueError:
                        pass
                now = time.time()
                messages = [{'role': 'user', 'text': sample,
                             'createdAt': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(now))}] if sample else []
                text, reason = decide_auto_reply(config, messages, now=now)
                label = {'offHours': '非工作时间', 'fallback': '兜底回复'}.get(reason, reason or '')
                if reason and reason not in ('offHours', 'fallback'):
                    hit = next((r for r in config.get('rules', []) if r.get('id') == reason), None)
                    label = '命中规则：{}'.format((hit or {}).get('name') or reason)
                self.send_json(200, {'reply': text, 'reason': reason, 'label': label,
                                     'matched': bool(text)})
            except Exception as exc:
                self.send_json(400, {'error': str(exc)})
            return
        if self.path == '/api/admin/config':
            try:
                body = read_json_body(self, 16 * 1024)
                if 'announcements' in body:
                    items = body['announcements']
                    enabled = body.get('announcementsEnabled', True)
                    if not isinstance(items, list) or len(items) > 20 or any(not isinstance(x, str) or len(x) > 200 for x in items) or not isinstance(enabled, bool):
                        self.send_json(400, {'error': '公告最多20条，每条最多200字'}); return
                    config = load_config()
                    config['announcements'] = [x.strip() for x in items if x.strip()]
                    config['announcementsEnabled'] = enabled
                    save_config(config)
                    self.send_json(200, config); return
                wechat_id = str(body.get('wechatId') or '').strip()
                if not wechat_id or len(wechat_id) > 40:
                    self.send_json(400, {'error': '客服微信号不能为空且不能超过40个字符'}); return
                config = load_config(); config['wechatId'] = wechat_id; save_config(config)
                self.send_json(200, config)
            except Exception as exc: self.send_json(400, {'error': str(exc)})
            return
        if self.path == '/api/withdraw':
            try:
                body = read_json_body(self, 64 * 1024)
                amount = round(float(body.get('amount') or 0), 2)
                method = str(body.get('method') or '').strip()[:30]
                qr = str(body.get('qrCodeUrl') or '').strip()[:500]
                # 收款信息：二维码图片路径 或 USDT(TRC20) 地址，二者取一。
                is_image = bool(WITHDRAW_IMAGE_RE.match(qr))
                is_usdt = bool(WITHDRAW_TRC20_RE.match(qr))
                if amount < 10 or not method or not (is_image or is_usdt):
                    self.send_json(400, {'error': '请填写金额、收款方式，并上传收款二维码或填写 USDT（TRC20）地址'}); return
                with USER_LOCK:
                    data = load_users(); user = find_authenticated_user(self, data)
                    if user is None or not user.get('enabled', True): self.send_json(401, {'error': '登录已失效'}); return
                    if amount > float(user.get('balance', 0)): self.send_json(400, {'error': '余额不足'}); return
                    user['balance'] = round(float(user.get('balance', 0)) - amount, 2); save_users(data)
                    row = {'id': 'W{}'.format(int(time.time()*1000)), 'userId': user.get('id'), 'username': user.get('username'), 'nickname': user.get('nickname'), 'phone': user.get('phone'), 'amount': amount, 'method': method, 'qrCodeUrl': qr, 'payoutType': 'image' if is_image else 'usdt', 'status': 'processing', 'createdAt': time.strftime('%Y-%m-%d %H:%M:%S')}
                with WITHDRAWAL_LOCK:
                    rows = load_withdrawals(); rows.insert(0, row); save_withdrawals(rows)
                self.send_json(201, {'withdrawal': row, 'user': public_user(user)})
            except Exception as exc: self.send_json(400, {'error': str(exc)})
            return
        if self.path == '/api/chat/send':
            try:
                body = read_json_body(self)
                text = str(body.get('text') or '').strip()
                if not text or len(text) > 1000:
                    self.send_json(400, {'error': '消息内容不能为空且不能超过1000字'}); return
                with USER_LOCK:
                    user = find_authenticated_user(self, load_users())
                if user is None or not user.get('enabled', True):
                    self.send_json(401, {'error': '登录已失效，请重新登录'}); return
                message = chat_message('user', text)
                with CHAT_LOCK:
                    chats = load_chats()
                    conversation = chats.setdefault('conversations', {}).setdefault(str(user.get('id')), {'messages': [], 'unread': 0, 'updatedAt': ''})
                    conversation['messages'].append(message)
                    conversation['messages'] = conversation['messages'][-500:]
                    conversation['unread'] = int(conversation.get('unread', 0)) + 1
                    conversation['updatedAt'] = message['createdAt']
                    # ★ 自动回复：与用户消息同一次写盘，避免两次磁盘 IO。
                    #   注意 unread 保持递增 —— 机器回了也要提醒人工来看。
                    try:
                        with AUTO_REPLY_LOCK:
                            auto_config = load_auto_reply()
                        auto_text, auto_reason = decide_auto_reply(auto_config, conversation['messages'])
                        if auto_text:
                            auto_message = chat_message('agent', auto_text, auto=True)
                            auto_message['autoRule'] = auto_reason
                            conversation['messages'].append(auto_message)
                            conversation['messages'] = conversation['messages'][-500:]
                    except Exception:
                        pass   # 自动回复绝不能影响正常发消息
                    save_chats(chats)
                self.send_json(201, {'message': message})
            except Exception as exc:
                self.send_json(400, {'error': str(exc)})
            return
        if self.path == '/api/admin/chat/reply':
            try:
                body = read_json_body(self)
                user_id = str(body.get('userId') or '')
                text = str(body.get('text') or '').strip()
                if not user_id or not text or len(text) > 1000:
                    self.send_json(400, {'error': '用户或回复内容无效'}); return
                with USER_LOCK:
                    exists = any(str(item.get('id')) == user_id for item in load_users().get('users', []))
                if not exists:
                    self.send_json(404, {'error': '用户不存在'}); return
                message = chat_message('agent', text)
                with CHAT_LOCK:
                    chats = load_chats()
                    conversation = chats.setdefault('conversations', {}).setdefault(user_id, {'messages': [], 'unread': 0, 'updatedAt': ''})
                    conversation['messages'].append(message)
                    conversation['messages'] = conversation['messages'][-500:]
                    conversation['unread'] = 0
                    conversation['updatedAt'] = message['createdAt']
                    save_chats(chats)
                self.send_json(201, {'message': message})
            except Exception as exc:
                self.send_json(400, {'error': str(exc)})
            return
        if self.path == '/api/register':
            try:
                body = read_json_body(self)
                username = str(body.get('username') or '').strip()
                phone = str(body.get('phone') or '').strip()
                password = str(body.get('password') or '')
                invite_code = str(body.get('inviteCode') or '').strip().upper()
                if len(username) < 2 or len(username) > 30:
                    self.send_json(400, {'error': '账号需要2至30个字符'}); return
                if not re.fullmatch(r'1\d{10}', phone):
                    self.send_json(400, {'error': '请输入正确的11位手机号'}); return
                if len(password) < 6:
                    self.send_json(400, {'error': '密码至少需要6位'}); return
                with USER_LOCK:
                    data = load_users()
                    users = data.setdefault('users', [])
                    ensure_invite_codes(data)
                    if any(item.get('username') == username or item.get('phone') == phone for item in users):
                        self.send_json(409, {'error': '账号或手机号已注册'}); return
                    inviter = next((item for item in users if str(item.get('inviteCode') or '').upper() == invite_code), None) if invite_code else None
                    if invite_code and inviter is None:
                        self.send_json(400, {'error': '邀请码不存在，请检查后重试'}); return
                    inviter_id = inviter.get('id', '') if inviter else ''
                    if inviter_id and len([item for item in users if str(item.get('inviterId') or '') == str(inviter_id)]) >= MAX_DIRECT_REFERRALS:
                        self.send_json(409, {'error': '该邀请人的直属下级已达到%d人上限' % MAX_DIRECT_REFERRALS}); return
                    salt = secrets.token_hex(16)
                    now = int(time.time() * 1000)
                    used_codes = {str(item.get('inviteCode') or '').upper() for item in users}
                    alphabet = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
                    while True:
                        own_invite_code = 'SM' + ''.join(secrets.choice(alphabet) for _ in range(6))
                        if own_invite_code not in used_codes:
                            break
                    user = {'id': 'U{}'.format(now), 'username': username, 'phone': phone, 'nickname': username,
                            'passwordSalt': salt, 'passwordHash': password_hash(password, salt), 'createdAt': time.strftime('%Y-%m-%d %H:%M:%S'),
                            'enabled': True, 'memberLevel': 'none', 'memberExpire': '', 'balance': 0, 'totalEarnings': 0,
                            'todayEarnings': 0, 'earningsDay': time.strftime('%Y-%m-%d'), 'inviterId': inviter_id,
                            'inviteCode': own_invite_code}
                    users.append(user)
                    token = secrets.token_urlsafe(32)
                    data.setdefault('tokens', {})[token] = user['id']
                    save_users(data)
                self.send_json(201, {'token': token, 'user': public_user(user)})
            except Exception as exc:
                self.send_json(400, {'error': str(exc)})
            return
        if self.path == '/api/login':
            try:
                body = read_json_body(self)
                account = str(body.get('account') or '').strip()
                password = str(body.get('password') or '')
                with USER_LOCK:
                    data = load_users()
                    user = next((item for item in data.get('users', []) if item.get('username') == account or item.get('phone') == account), None)
                    valid = user and hmac.compare_digest(str(user.get('passwordHash', '')), password_hash(password, str(user.get('passwordSalt', ''))))
                    if not valid:
                        self.send_json(401, {'error': '账号或密码错误'}); return
                    if not user.get('enabled', True):
                        self.send_json(403, {'error': '该账号已被后台禁用'}); return
                    token = secrets.token_urlsafe(32)
                    data.setdefault('tokens', {})[token] = user['id']
                    save_users(data)
                self.send_json(200, {'token': token, 'user': public_user(user)})
            except Exception as exc:
                self.send_json(400, {'error': str(exc)})
            return
        if self.path == '/api/earning':
            try:
                body = read_json_body(self)
                requested = max(0, float(body.get('amount') or 0))
                with USER_LOCK:
                    data = load_users()
                    user = find_authenticated_user(self, data)
                    if user is None or not user.get('enabled', True):
                        self.send_json(401, {'error': '登录已失效'}); return
                    today = time.strftime('%Y-%m-%d')
                    if user.get('earningsDay') != today:
                        user['earningsDay'] = today; user['todayEarnings'] = 0
                    level = user.get('memberLevel', 'none')
                    actual, watch_earnings = calculate_watch_earning(user, requested)
                    if actual > 0:
                        user['todayEarnings'] = round(float(user.get('todayEarnings', 0)) + actual, 2)
                        user['watchEarnings'] = round(watch_earnings + actual, 2)
                        user['totalEarnings'] = round(float(user.get('totalEarnings', 0)) + actual, 2)
                        user['balance'] = round(float(user.get('balance', 0)) + actual, 2)
                        save_users(data)
                self.send_json(200, {'actual': actual, 'user': public_user(user)})
            except Exception as exc:
                self.send_json(400, {'error': str(exc)})
            return
        if self.path == '/api/member':
            self.send_json(503, {'error': '支付通道尚未配置，请联系客服完成充值后由管理员开通'}); return
            try:
                body = read_json_body(self)
                level = body.get('level')
                if level not in ('experience', 'gold', 'diamond', 'honor', 'supreme', 'wushuang'):
                    self.send_json(400, {'error': '会员等级无效'}); return
                with USER_LOCK:
                    data = load_users()
                    user = find_authenticated_user(self, data)
                    if user is None or not user.get('enabled', True):
                        self.send_json(401, {'error': '登录已失效'}); return
                    user['memberLevel'] = level
                    user['memberExpire'] = time.strftime(
                        '%Y-%m-%d', time.localtime(time.time() + REFERRAL_MEMBER_DAYS * 86400))
                    save_users(data)
                self.send_json(200, {'user': public_user(user)})
            except Exception as exc:
                self.send_json(400, {'error': str(exc)})
            return
        if self.path == '/api/drama-retry':
            try:
                length = int(self.headers.get('content-length', '0'))
                data = json.loads(self.rfile.read(length).decode('utf-8')) if length else {}
                drama_id = str(data.get('id', ''))
                if not drama_id:
                    self.send_json(400, {'error': 'invalid drama id'})
                    return
                try:
                    with open(STATE_FILE, 'r', encoding='utf-8') as source: state = json.load(source)
                except FileNotFoundError:
                    state = {'dramas': [], 'deletedIds': []}
                drama = next((item for item in state.get('dramas', []) if str(item.get('id')) == drama_id), None)
                if drama is None:
                    self.send_json(404, {'error': 'drama not found'})
                    return
                manifest = load_session(drama_id)
                for item in manifest.get('episodes', []):
                    url = str(item.get('url', ''))
                    path = os.path.join(ROOT, 'videos', os.path.basename(url))
                    if not re.match(r'^/uploads/videos/[^/]+$', url) or not os.path.isfile(path):
                        item['status'] = 'missing'
                        continue
                    try:
                        normalize_video(path)
                        item['status'] = 'ready'
                    except Exception:
                        item['status'] = 'failed'
                        pass  # Preserve source media for diagnosis and retry.
                save_session(drama_id, manifest)
                episodes = [item for item in manifest.get('episodes', []) if item.get('status') == 'ready']
                cover = manifest.get('cover') or drama.get('cover')
                if cover and re.match(r'^/uploads/images/[^/]+$', str(cover)) and not os.path.isfile(os.path.join(ROOT, 'images', os.path.basename(cover))): cover = drama.get('cover')
                episodes.sort(key=lambda item: int(item.get('id', 0)))
                drama['episodes'] = episodes
                original_count = int(drama.get('sourceEpisodeCount') or drama.get('episodeCount') or 0)
                # Retry is also a reconciliation action. If at least one
                # episode is valid and the remaining manifest entries are
                # permanently failed/missing, publish the playable majority
                # and treat those entries as skipped instead of trapping the
                # whole series in a failed state.
                skipped = len([item for item in manifest.get('episodes', []) if item.get('status') in ('failed', 'missing')])
                attempted_ids = [int(item.get('id', 0)) for item in manifest.get('episodes', [])]
                tolerant_complete = bool(episodes) and skipped > 0 and len(episodes) < original_count and max(attempted_ids, default=0) >= original_count
                if tolerant_complete:
                    drama['sourceEpisodeCount'] = original_count
                    drama['episodeCount'] = original_count
                    drama['playableEpisodeCount'] = len(episodes)
                    drama['skippedEpisodeIds'] = sorted([int(item.get('id', 0)) for item in manifest.get('episodes', []) if item.get('status') in ('failed', 'missing')])
                    drama['uploadCurrent'] = original_count
                    drama['uploadProgress'] = 100
                else:
                    drama['episodeCount'] = max(original_count, len(episodes))
                    drama['uploadCurrent'] = len(episodes) + 1
                    drama['uploadProgress'] = round(len(episodes) / drama['episodeCount'] * 100, 1) if drama['episodeCount'] else 0
                drama['cover'] = cover or drama.get('cover')
                complete = bool(episodes) and (tolerant_complete or len(episodes) >= int(drama.get('episodeCount') or 0))
                drama['uploadStatus'] = 'ready' if complete else 'failed'
                drama['isPublished'] = complete
                drama['description'] = ('已跳过{}个问题文件，其余剧集可正常播放。'.format(skipped) if tolerant_complete else ('精彩短剧内容，敬请观看。' if complete else ('服务器已保留可重试文件，点击继续上传即可恢复。' if episodes else '服务器没有收到完整分集文件，请重新上传。')))
                temp = STATE_FILE + '.tmp'
                with open(temp, 'w', encoding='utf-8') as target: json.dump(state, target, ensure_ascii=False)
                os.replace(temp, STATE_FILE)
                self.send_json(200, {'ok': True, 'retryable': bool(episodes), 'complete': complete, 'episodes': len(episodes)})
            except Exception as exc:
                self.send_json(500, {'error': str(exc)})
            return

        if self.path == '/api/drama-state':
            try:
                length = int(self.headers.get('content-length', '0'))
                if length <= 0 or length > 10 * 1024 * 1024:
                    self.send_error(413, 'invalid state size')
                    return
                data = json.loads(self.rfile.read(length).decode('utf-8'))
                if not isinstance(data.get('dramas'), list):
                    self.send_json(400, {'error': 'invalid state'})
                    return
                # Preserve deletion tombstones so an older open admin page
                # cannot write a deleted drama back into shared state.
                try:
                    with open(STATE_FILE, 'r', encoding='utf-8') as source:
                        previous = json.load(source)
                except Exception:
                    previous = {}
                deleted = list(dict.fromkeys((previous.get('deletedIds') or []) + (data.get('deletedIds') or [])))
                data['deletedIds'] = deleted
                incoming = {str(item.get('id')): item for item in data['dramas'] if item.get('id') not in deleted}
                existing = {str(item.get('id')): item for item in previous.get('dramas', []) if item.get('id') not in deleted}
                merged = {}
                for drama_id in set(existing) | set(incoming):
                    old = existing.get(drama_id)
                    item = incoming.get(drama_id)
                    if old is None:
                        merged[drama_id] = item
                        continue
                    if item is None:
                        merged[drama_id] = old
                        continue
                    # Multiple admin pages upload concurrently. Merge by ID so
                    # an older full-list snapshot cannot reset another task's
                    # progress or erase its completed episodes.
                    result = dict(old)
                    result.update(item)
                    old_eps = old.get('episodes') or []
                    new_eps = item.get('episodes') or []
                    # A ready incoming snapshot is the authoritative result
                    # of a tolerant upload: it may intentionally contain
                    # fewer episodes because corrupt files were skipped.
                    # Do not let the old expected count/progress resurrect a
                    # failed episode after the task has completed.
                    if item.get('uploadStatus') == 'ready':
                        result['episodes'] = new_eps
                        source_count = max(
                            int(old.get('sourceEpisodeCount') or 0),
                            int(old.get('episodeCount') or 0),
                            int(item.get('sourceEpisodeCount') or 0),
                            int(item.get('episodeCount') or 0),
                            len(new_eps)
                        )
                        result['sourceEpisodeCount'] = source_count
                        result['episodeCount'] = source_count
                        result['playableEpisodeCount'] = int(item.get('playableEpisodeCount') if item.get('playableEpisodeCount') is not None else len(new_eps))
                        result['skippedEpisodeIds'] = item.get('skippedEpisodeIds') or []
                        result['uploadCurrent'] = int(item.get('uploadCurrent') or source_count)
                        result['uploadProgress'] = float(item.get('uploadProgress') if item.get('uploadProgress') is not None else 100)
                        accounted = len(new_eps) + len(result['skippedEpisodeIds'])
                        if accounted < source_count:
                            result['uploadStatus'] = 'failed'
                            result['isPublished'] = False
                            result['uploadCurrent'] = min(source_count, max([int(ep.get('id', 0)) for ep in new_eps], default=0) + 1)
                            result['uploadProgress'] = round(len(new_eps) / source_count * 100, 1)
                            result['description'] = '上传尚未完成，请从第{}集继续。'.format(result['uploadCurrent'])
                    else:
                        result['episodes'] = new_eps if len(new_eps) >= len(old_eps) else old_eps
                        result['episodeCount'] = max(int(old.get('episodeCount') or 0), int(item.get('episodeCount') or 0)) or result.get('episodeCount')
                        result['uploadCurrent'] = max(int(old.get('uploadCurrent') or 0), int(item.get('uploadCurrent') or 0)) or result.get('uploadCurrent')
                        result['uploadProgress'] = max(float(old.get('uploadProgress') or 0), float(item.get('uploadProgress') or 0))
                    if old.get('uploadStatus') == 'ready' and item.get('uploadStatus') != 'ready':
                        result['uploadStatus'] = 'ready'
                        result['isPublished'] = old.get('isPublished', True)
                    if old.get('serverRecovered'):
                        # Stale browsers must not replace recovered media with a
                        # failed snapshot simply because the original total is larger.
                        combined = {int(ep['id']): ep for ep in old_eps}
                        for ep in new_eps:
                            if os.path.isfile(os.path.join(ROOT, 'videos', os.path.basename(ep.get('url', '')))):
                                combined[int(ep['id'])] = ep
                        recovered = [ep for _, ep in sorted(combined.items()) if os.path.isfile(os.path.join(ROOT, 'videos', os.path.basename(ep.get('url', ''))))]
                        expected = max(int(old.get('episodeCount') or 0), len(recovered))
                        result.update(episodes=recovered, playableEpisodeCount=len(recovered),
                                      missingEpisodeIds=sorted(set(range(1, expected + 1)) - {int(ep['id']) for ep in recovered}),
                                      uploadStatus='ready' if recovered else 'failed',
                                      isPublished=old.get('isPublished', False) if recovered else False,
                                      uploadProgress=round(len(recovered) / expected * 100, 1) if expected else 0,
                                      description='已恢复{}集，共{}集；其余集数待补齐。'.format(len(recovered), expected))
                    merged[drama_id] = result
                data['dramas'] = list(merged.values())
                temp = STATE_FILE + '.tmp'
                with open(temp, 'w', encoding='utf-8') as target:
                    json.dump(data, target, ensure_ascii=False)
                os.replace(temp, STATE_FILE)
                self.send_json(200, {'ok': True})
            except Exception as exc:
                self.send_json(500, {'error': str(exc)})
            return
        if self.path != '/api/upload':
            if self.path == '/api/drama-delete':
                try:
                    length = int(self.headers.get('content-length', '0'))
                    data = json.loads(self.rfile.read(length).decode('utf-8')) if length else {}
                    drama_id = str(data.get('id', ''))
                    if not drama_id:
                        self.send_json(400, {'error': 'invalid drama id'})
                        return
                    try:
                        with open(STATE_FILE, 'r', encoding='utf-8') as source:
                            state = json.load(source)
                    except FileNotFoundError:
                        state = {'dramas': [], 'deletedIds': []}
                    drama = next((item for item in state.get('dramas', []) if item.get('id') == drama_id), None)
                    urls = ([drama.get('cover')] if drama else []) + ([item.get('url') for item in drama.get('episodes', [])] if drama else [])
                    for url in urls:
                        match = re.match(r'^/uploads/(videos|images)/([^/]+)$', str(url or ''))
                        if match:
                            target = os.path.join(ROOT, match.group(1), match.group(2))
                            if os.path.abspath(target).startswith(os.path.abspath(os.path.join(ROOT, match.group(1))) + os.sep):
                                try: os.remove(target)
                                except FileNotFoundError: pass
                    state['dramas'] = [item for item in state.get('dramas', []) if item.get('id') != drama_id]
                    state['deletedIds'] = list(dict.fromkeys(state.get('deletedIds', []) + [drama_id]))
                    temp = STATE_FILE + '.tmp'
                    with open(temp, 'w', encoding='utf-8') as target:
                        json.dump(state, target, ensure_ascii=False)
                    os.replace(temp, STATE_FILE)
                    self.send_json(200, {'ok': True, 'removed': bool(drama)})
                except Exception as exc:
                    self.send_json(500, {'error': str(exc)})
                return
            self.send_error(404)
            return
        try:
            UPLOAD_LOCK.acquire()
            assert_storage()  # Recheck after waiting in the queue.
            length = int(self.headers.get('content-length', '0'))
            if length > MAX_FILE + 10 * 1024 * 1024:
                self.send_error(413, 'file too large')
                return
            # A non-H.264 input temporarily needs the uploaded source plus its
            # converted output. Fail cleanly before receiving it if that safe
            # working space is unavailable.
            free = shutil.disk_usage(ROOT).free
            required = length * 2 + 512 * 1024 * 1024
            if free < required:
                cleanup_orphaned_videos()
                free = shutil.disk_usage(ROOT).free
                if free < required:
                    self.send_json(507, {'error': '服务器存储空间不足，请清理空间后重试'})
                    return
            form = cgi.FieldStorage(fp=self.rfile, headers=self.headers, environ={
                'REQUEST_METHOD': 'POST', 'CONTENT_TYPE': self.headers.get('content-type', ''),
                'CONTENT_LENGTH': str(length)
            })
            kind = form.getfirst('type', 'cover')
            field = form['file'] if 'file' in form else None
            if field is None or not getattr(field, 'filename', None):
                self.send_json(400, {'error': 'invalid file'})
                return
            is_video = kind == 'video'
            filename = re.sub(r'[^a-zA-Z0-9._-]', '', os.path.basename(field.filename)) or 'upload.bin'
            target_dir = os.path.join(ROOT, 'videos' if is_video else 'images')
            target = os.path.join(target_dir, f'{int(time.time() * 1000)}-{filename}')
            with open(target, 'wb') as out:
                shutil.copyfileobj(field.file, out, length=1024 * 1024)
            drama_id = re.sub(r'[^a-zA-Z0-9_-]', '', form.getfirst('dramaId', ''))
            episode_id = form.getfirst('episode', '')
            url = '/uploads/{}/{}'.format('videos' if is_video else 'images', os.path.basename(target))
            if drama_id:
                manifest = load_session(drama_id)
                if is_video and str(episode_id).isdigit():
                    manifest['episodes'] = [item for item in manifest.get('episodes', []) if int(item.get('id', 0)) != int(episode_id)]
                    manifest['episodes'].append({'id': int(episode_id), 'title': '第{}集'.format(episode_id), 'duration': '00:30', 'url': url, 'status': 'processing'})
                    manifest['episodes'].sort(key=lambda item: item['id'])
                elif not is_video:
                    manifest['cover'] = url
                save_session(drama_id, manifest)
            if is_video:
                try:
                    normalize_video(target)
                except Exception:
                    if drama_id and str(episode_id).isdigit():
                        manifest = load_session(drama_id)
                        for item in manifest.get('episodes', []):
                            if int(item.get('id', 0)) == int(episode_id): item['status'] = 'failed'
                        save_session(drama_id, manifest)
                    # Do not keep a truncated/unreadable source around.  It
                    # can otherwise be mistaken for a resumable episode and
                    # consumes data-disk space until the next cleanup pass.
                    pass  # Preserve source media for diagnosis and retry.
                    # A bad episode is data-level failure, not an upload
                    # request failure. Return 200 with an explicit skipped
                    # marker so the client advances to the next episode
                    # instead of retrying the same corrupt file four times
                    # and aborting the whole series.
                    self.send_json(200, {'skipped': True, 'episode': int(episode_id or 0), 'error': '视频文件损坏或格式无法解析，已跳过'})
                    return
                if drama_id and str(episode_id).isdigit():
                    manifest = load_session(drama_id)
                    for item in manifest.get('episodes', []):
                        if int(item.get('id', 0)) == int(episode_id): item['status'] = 'ready'
                    save_session(drama_id, manifest)
            self.send_json(200, {'url': url})
        except Exception as exc:
            self.send_json(500, {'error': str(exc)})
        finally:
            UPLOAD_LOCK.release()

    def do_DELETE(self):
        if not self.path.startswith('/api/admin/chats/'):
            self.send_error(404); return
        user_id = self.path.rsplit('/', 1)[-1]
        if not re.fullmatch(r'U\d+', user_id):
            self.send_json(400, {'error': '用户会话无效'}); return
        try:
            with CHAT_LOCK:
                chats = load_chats()
                removed = chats.setdefault('conversations', {}).pop(user_id, None)
                if removed is not None:
                    save_chats(chats)
            self.send_json(200, {'ok': True, 'removed': removed is not None})
        except Exception as exc:
            self.send_json(500, {'error': str(exc)})

    def do_PATCH(self):
        if not self.path.startswith('/api/users/'):
            self.send_error(404); return
        try:
            user_id = self.path.rsplit('/', 1)[-1]
            body = read_json_body(self)
            with USER_LOCK:
                data = load_users()
                user = next((item for item in data.get('users', []) if str(item.get('id')) == user_id), None)
                if user is None:
                    self.send_json(404, {'error': '用户不存在'}); return
                if 'nickname' in body and str(body['nickname']).strip(): user['nickname'] = str(body['nickname']).strip()[:30]
                if 'phone' in body:
                    phone = str(body['phone']).strip()
                    if not re.fullmatch(r'1\d{10}', phone): self.send_json(400, {'error': '手机号格式错误'}); return
                    if any(item is not user and item.get('phone') == phone for item in data.get('users', [])): self.send_json(409, {'error': '手机号已被使用'}); return
                    user['phone'] = phone
                if body.get('memberLevel') in ('none', 'experience', 'gold', 'diamond', 'honor', 'supreme', 'wushuang'):
                    level = body['memberLevel']
                    user['memberLevel'] = level
                    if level == 'none':
                        user['memberExpire'] = ''
                    elif level in DAILY_REFERRAL_REWARDS:
                        # 2026-10-09：付费档位写入到期日，作为每日补贴的停发依据。
                        user['memberExpire'] = time.strftime(
                            '%Y-%m-%d', time.localtime(time.time() + REFERRAL_MEMBER_DAYS * 86400))
                    # 一次性邀请奖励已取消，改由结算线程每日发放。
                if 'enabled' in body: user['enabled'] = bool(body['enabled'])
                save_users(data)
            self.send_json(200, {'user': public_user(user)})
        except Exception as exc:
            self.send_json(400, {'error': str(exc)})

    def send_json(self, status, data):
        payload = json.dumps(data).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, fmt, *args):
        print(fmt % args, flush=True)

from payment_gateway import install as install_payments
install_payments(UploadHandler, globals())
from access_control import install as install_access
install_access(UploadHandler, globals())

# 2026-10-09：邀请每日补贴结算线程（daemon=True，主进程退出即结束）。
threading.Thread(target=_referral_settle_worker, daemon=True).start()

ThreadingHTTPServer(('127.0.0.1', 3100), UploadHandler).serve_forever()



