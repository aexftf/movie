"""Tianshu payments. Orders and membership changes share one atomic users.json save."""
import hashlib
import hmac
import json
import os
import secrets
import socket
import time
from urllib.error import URLError
from urllib.parse import urlencode, urlsplit, parse_qs
from urllib.request import Request, build_opener, HTTPRedirectHandler

# The provider gateway is slow and intermittently unreachable; a single short
# timeout would strand payable orders. Retry before giving up.
GATEWAY_TIMEOUT = 45
GATEWAY_ATTEMPTS = 3

# 金额单位为「分」。★ 至尊会员 ¥45000 = 4500000 分、无双会员 ¥90000 = 9000000 分，
# **均超出上游网关声明区间 ¥100~¥20000**，自助下单会被上游拒绝（见 GATEWAY_AMOUNT_UNAVAILABLE），
# 需走 U 充值或后台人工开通。
# ★ RANK 由本字典的键序推导，新增档位必须追加在末位，否则等级高低会算错。
PRICES = {'experience': 30000, 'gold': 300000, 'diamond': 600000, 'honor': 1500000, 'supreme': 4500000, 'wushuang': 9000000}
NAMES = {'experience': '体验会员', 'gold': '黄金会员', 'diamond': '钻石会员', 'honor': '荣耀会员', 'supreme': '至尊会员', 'wushuang': '无双会员'}
RANK = {level: index for index, level in enumerate(['none', *PRICES])}


class PaymentError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def sign(params, secret):
    values = []
    for key in sorted(params):
        value = params[key]
        if key == 'sign' or value is None or value == '':
            continue
        if isinstance(value, (dict, list, bool)):
            raise PaymentError('支付参数格式错误')
        values.append(f'{key}={value}')
    return hashlib.md5(('&'.join(values) + secret).encode('utf-8')).hexdigest()


def config():
    try:
        with open(os.environ.get('SHORTMAX_PAYMENT_CONFIG', '/var/lib/shortmax/payment-config.json'), encoding='utf-8') as source:
            value = json.load(source)
    except (OSError, ValueError):
        value = {}
    if value.get('enabled') is not True:
        raise PaymentError('支付通道尚未开通，请联系客服', 503)
    if not all(isinstance(value.get(k), str) and value[k].strip() for k in ('gateway', 'mchKey', 'secret', 'publicOrigin')):
        raise PaymentError('支付配置不完整，请联系客服', 503)
    if urlsplit(value['gateway']).scheme != 'https':
        raise PaymentError('支付网关必须配置 HTTPS 地址', 503)
    if urlsplit(value['publicOrigin']).scheme not in ('http', 'https'):
        raise PaymentError('支付回调地址配置无效', 503)
    if not isinstance(value.get('channels'), dict) or not value['channels']:
        raise PaymentError('尚未配置支付通道', 503)
    if any(k not in ('wechat', 'alipay', 'bank') or not isinstance(v, str) or not v.strip() for k, v in value['channels'].items()):
        raise PaymentError('支付通道配置无效', 503)
    return value


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class GatewayRejected(PaymentError):
    """The gateway answered, but refused the request with a business code.

    Kept separate from transport failures: a refusal means *nothing was created*,
    so telling the user to "query later" would be misleading. `code` is the
    provider's own code (e.g. 608 'no channel matched this amount').
    """

    def __init__(self, code, message, status=400):
        super().__init__(message, status)
        self.code = code


# Provider business codes that mean "this amount cannot be served right now".
# 608 is what we actually observe for the ¥300 / ¥3000 tiers: the declared range
# is ¥100~¥20000, but amounts inside it are only accepted when an upstream pool
# matches, so small tiers fail while large ones succeed.
# 610 = 金额落在上游「声明区间」之外（实测 ¥45000 这类超区间金额会拿到 610）。
# ★ 必须和 608 一起当作「明确拒绝」处理：否则 610 会掉进下面的兜底分支，
#   被报成「支付平台暂未确认订单，请稍后查询」并把订单挂成 UNKNOWN ——
#   等于让用户去查询一笔永远不会存在的订单。
GATEWAY_AMOUNT_UNAVAILABLE = {'608', '610'}


def call_gateway(settings, path, params, method):
    payload = dict(params, mchKey=settings['mchKey'], nonce=secrets.token_hex(16), timestamp=str(int(time.time() * 1000)))
    payload['sign'] = sign(payload, settings['secret'])
    url = settings['gateway'].rstrip('/') + '/api/v1/payment/' + path
    body = None
    if method == 'GET':
        url += '?' + urlencode(payload)
    else:
        body = json.dumps(payload, ensure_ascii=False).encode('utf-8')
    try:
        # The provider's Cloudflare edge rejects requests without a User-Agent
        # (error 1010 browser_signature_banned). Python's urllib default UA is
        # blocked as well, so a stable identifier must be set explicitly.
        request = Request(url, data=body, method=method, headers={'Content-Type': 'application/json',
                                                                  'Accept': 'application/json',
                                                                  'User-Agent': 'ShortMax/1.0'})
        # The gateway responds slowly and intermittently (observed 5-40s).
        # Retry read timeouts so a slow response is not mistaken for a failure:
        # on `init` that would strand a real, payable order as UNKNOWN.
        last_error = None
        for attempt in range(GATEWAY_ATTEMPTS):
            try:
                with build_opener(NoRedirect()).open(request, timeout=GATEWAY_TIMEOUT) as response:
                    result = json.loads(response.read(1024 * 1024))
                break
            except (socket.timeout, TimeoutError, URLError) as exc:
                last_error = exc
                if attempt < GATEWAY_ATTEMPTS - 1:
                    time.sleep(2)
        else:
            raise last_error
        code = str(result.get('code'))
        if code != '200' or not isinstance(result.get('data'), dict):
            # Surface the provider's own code so the caller can tell a genuine
            # refusal (nothing created) apart from a transport timeout.
            if code in GATEWAY_AMOUNT_UNAVAILABLE:
                raise GatewayRejected(code, '该充值档位暂时无法受理，请更换档位或联系客服', 409)
            raise GatewayRejected(code, '支付平台暂未确认订单，请稍后查询，勿重复付款', 502)
        return result['data']
    except GatewayRejected:
        raise
    except Exception:
        # Transport-level failure (timeout / DNS / TLS). The request may or may
        # not have reached the provider, so the order is left UNKNOWN for query.
        # Do not expose signed URLs, upstream messages, or merchant secrets.
        raise PaymentError('支付平台暂未确认订单，请稍后查询，勿重复付款', 502) from None


def public_order(order):
    return {k: order.get(k) for k in ('id', 'level', 'amount', 'method', 'status', 'payUrl', 'createdAt', 'paidAt')}


class Payments:
    def __init__(self, ns, get_config=config, gateway=call_gateway):
        self.ns, self.get_config, self.gateway = ns, get_config, gateway

    def user(self, handler, data):
        user = self.ns['find_authenticated_user'](handler, data)
        if not user or not user.get('enabled', True):
            raise PaymentError('请重新登录', 401)
        return user

    def create(self, handler, body):
        settings = self.get_config()
        level, method = body.get('level'), body.get('method')
        if level not in PRICES or method not in settings['channels']:
            raise PaymentError('请选择有效会员和已开通的支付方式')
        with self.ns['USER_LOCK']:
            data = self.ns['load_users']()
            user = self.user(handler, data)
            if RANK.get(user.get('memberLevel'), 0) >= RANK[level]:
                raise PaymentError('当前会员已达到该等级，无需重复充值')
            orders = data.setdefault('paymentOrders', {})
            # One pending upgrade per user prevents double taps / network retries
            # from creating several independently payable orders.
            recent = next((o for o in reversed(list(orders.values())) if o['userId'] == user['id'] and o['status'] in ('CREATING', 'PROCESSING', 'UNKNOWN') and time.time() - o['createdAt'] < 1800), None)
            if recent:
                return public_order(recent)
            order_id = 'SM' + secrets.token_hex(16)
            order = {'id': order_id, 'userId': user['id'], 'level': level, 'amount': PRICES[level], 'method': method,
                     'product': settings['channels'][method], 'mchKey': settings['mchKey'], 'status': 'CREATING', 'createdAt': time.time()}
            orders[order_id] = order
            self.ns['save_users'](data)
        params = {'mchOrderNo': order_id, 'product': order['product'], 'amount': order['amount'], 'mchUserId': str(order['userId']),
                  'notifyUrl': settings['publicOrigin'].rstrip('/') + '/api/payments/notify',
                  'returnUrl': settings['publicOrigin'].rstrip('/') + '/#/pages/recharge/recharge?order=' + order_id,
                  'remark': NAMES[level]}
        try:
            result = self.gateway(settings, 'init', params, 'POST')
            self.apply_result(order_id, result, settings)
        except GatewayRejected:
            # The provider answered and refused: nothing was created upstream.
            # Mark the order terminal (EXCEPTION) instead of UNKNOWN so the app
            # shows "this tier is unavailable, pick another" rather than telling
            # the user to wait and query an order that will never exist.
            # EXCEPTION is also absent from the `recent` pending list above, so
            # the next attempt for a different tier is not blocked.
            # Deliberately NOT re-raised: returning the order lets the app render
            # its terminal-state panel with a "switch payment method" action,
            # which is far clearer than a bare error toast.
            with self.ns['USER_LOCK']:
                data = self.ns['load_users']()
                saved = data['paymentOrders'][order_id]
                if saved['status'] == 'CREATING':
                    saved['status'] = 'EXCEPTION'
                    self.ns['save_users'](data)
        except PaymentError:
            # Transport-level failure: the init request may have reached the
            # provider, so keep the order queryable (UNKNOWN) rather than failed.
            with self.ns['USER_LOCK']:
                data = self.ns['load_users']()
                saved = data['paymentOrders'][order_id]
                if saved['status'] == 'CREATING':
                    saved['status'] = 'UNKNOWN'
                    self.ns['save_users'](data)
            # Return the persisted order so the app can query after a timeout.
        with self.ns['USER_LOCK']:
            return public_order(self.ns['load_users']()['paymentOrders'][order_id])

    def apply_result(self, order_id, result, settings):
        with self.ns['USER_LOCK']:
            data = self.ns['load_users']()
            order = data.get('paymentOrders', {}).get(order_id)
            if not order:
                raise PaymentError('支付订单不存在', 404)
            if (str(result.get('mchKey')) != order['mchKey'] or order['mchKey'] != settings['mchKey'] or
                    result.get('mchOrderNo') != order_id or type(result.get('amount')) is not int or result['amount'] != order['amount']):
                raise PaymentError('支付订单校验失败')
            serial = result.get('serialOrderNo')
            if not isinstance(serial, str) or not serial or (order.get('serialOrderNo') and order['serialOrderNo'] != serial):
                raise PaymentError('支付流水号校验失败')
            if result.get('product') is not None and result['product'] != order['product']:
                raise PaymentError('支付通道校验失败')
            if result.get('mchUserId') is not None and str(result['mchUserId']) != str(order['userId']):
                raise PaymentError('支付用户校验失败')
            state = result.get('payStatus')
            if state not in ('PROCESSING', 'SUCCESS', 'FAIL', 'TIMEOUT', 'EXCEPTION', 'CLOSE', 'TEST'):
                raise PaymentError('支付状态无效')
            if state == 'SUCCESS' and (type(result.get('realAmount')) is not int or result['realAmount'] != order['amount']):
                raise PaymentError('实际到账金额不符，请人工核对')
            if order['status'] == 'SUCCESS':
                return  # Membership, record and referral reward already committed together.
            order['serialOrderNo'] = serial
            order['status'] = state
            pay_url = (result.get('url') or {}).get('payUrl')
            if isinstance(pay_url, str) and urlsplit(pay_url).scheme in ('http', 'https'):
                order['payUrl'] = pay_url
            if state == 'SUCCESS':
                user = next((u for u in data['users'] if u['id'] == order['userId']), None)
                if not user:
                    raise PaymentError('支付用户不存在', 409)
                # A delayed payment must not downgrade an account changed by an administrator.
                if RANK.get(user.get('memberLevel'), 0) <= RANK[order['level']]:
                    user['memberLevel'] = order['level']
                    user['memberExpire'] = time.strftime('%Y-%m-%d', time.localtime(time.time() + 365 * 86400))
                order['paidAt'] = time.time()
                user.setdefault('rechargeRecords', []).append({'id': order_id, 'level': order['level'], 'amount': order['amount'] / 100,
                    'method': order['method'], 'status': 'success', 'createdAt': time.strftime('%Y-%m-%d %H:%M:%S')})
                self.ns['credit_referral_reward'](data, user)
            self.ns['save_users'](data)

    def query(self, handler, order_id):
        settings = self.get_config()
        with self.ns['USER_LOCK']:
            data = self.ns['load_users']()
            user = self.user(handler, data)
            order = data.get('paymentOrders', {}).get(order_id)
            if not order or order['userId'] != user['id']:
                raise PaymentError('支付订单不存在', 404)
            should_query = order['status'] != 'SUCCESS' and time.time() - order.get('lastQuery', 0) >= 10
            if should_query:
                order['lastQuery'] = time.time()
                self.ns['save_users'](data)
        if should_query:
            result = self.gateway(settings, 'query', {'mchOrderNo': order_id}, 'GET')
            self.apply_result(order_id, result, settings)
        with self.ns['USER_LOCK']:
            return public_order(self.ns['load_users']()['paymentOrders'][order_id])

    def notify(self, body):
        settings = self.get_config()
        received = body.get('sign')
        if not isinstance(received, str) or not hmac.compare_digest(received.lower(), sign(body, settings['secret'])):
            raise PaymentError('支付签名校验失败', 403)
        self.apply_result(body.get('mchOrderNo'), body, settings)


def install(handler_class, ns):
    payments = Payments(ns)
    def wrap(original, verb):
        def handle(handler):
            parsed = urlsplit(handler.path)
            if not parsed.path.startswith('/api/payments/'):
                return original(handler)
            try:
                if verb == 'GET' and parsed.path == '/api/payments/config':
                    try:
                        settings = config()
                        payload = {'enabled': True, 'methods': list(settings['channels']),
                                   'methodLabels': {k: str(v)[:30] for k, v in settings.get('methodLabels', {}).items() if k in settings['channels']}}
                    except PaymentError:
                        payload = {'enabled': False, 'methods': []}
                    handler.send_json(200, payload)
                elif verb == 'POST' and parsed.path == '/api/payments/orders':
                    handler.send_json(201, {'order': payments.create(handler, ns['read_json_body'](handler, 16384))})
                elif verb == 'GET' and parsed.path == '/api/payments/order':
                    handler.send_json(200, {'order': payments.query(handler, parse_qs(parsed.query).get('id', [''])[0])})
                elif verb == 'POST' and parsed.path == '/api/payments/notify':
                    body = ns['read_json_body'](handler, 16384)
                    payments.notify(body)
                    handler.send_response(200)
                    handler.send_header('Content-Type', 'text/plain; charset=utf-8')
                    handler.send_header('Content-Length', '7')
                    handler.end_headers()
                    handler.wfile.write(b'SUCCESS')
                else:
                    raise PaymentError('接口不存在', 404)
            except PaymentError as exc:
                handler.send_json(exc.status, {'error': str(exc)})
            except (ValueError, TypeError, KeyError, AttributeError):
                handler.send_json(400, {'error': '支付请求数据无效'})
            except OSError:
                handler.send_json(503, {'error': '订单暂不可用，请稍后重试'})
        return handle
    handler_class.do_GET = wrap(handler_class.do_GET, 'GET')
    handler_class.do_POST = wrap(handler_class.do_POST, 'POST')
