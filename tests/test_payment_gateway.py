import ast
import copy
import io
import json
import sys
import threading
import time
import unittest
from unittest.mock import patch, mock_open
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, str(Path(__file__).parents[1] / 'deploy'))
from payment_gateway import Payments, PaymentError, GatewayRejected, sign, install


class PaymentsTest(unittest.TestCase):
    def setUp(self):
        self.state = {'users': [{'id': 'buyer', 'memberLevel': 'none', 'inviterId': 'inviter'},
                                {'id': 'inviter', 'balance': 0, 'totalEarnings': 0}], 'tokens': {}}
        # Exercise the actual reward function without executing the production server.
        tree = ast.parse((Path(__file__).parents[1] / 'deploy/upload-server.py').read_text(encoding='utf-8'))
        reward = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'credit_referral_reward')
        scope = {'time': time, 'REFERRAL_REWARD': 200}
        exec(compile(ast.Module(body=[reward], type_ignores=[]), '<reward>', 'exec'), scope)
        self.calls = []
        self.settings = {'enabled': True, 'gateway': 'https://example.com', 'mchKey': '123', 'secret': 'test-secret',
                         'publicOrigin': 'https://app.example.com', 'channels': {'wechat': 'wechat-test'}}
        self.ns = {'USER_LOCK': threading.RLock(), 'load_users': lambda: copy.deepcopy(self.state), 'save_users': self.save,
                   'find_authenticated_user': lambda handler, data: next((u for u in data['users'] if u['id'] == handler), None),
                   'credit_referral_reward': scope['credit_referral_reward']}
        self.payments = Payments(self.ns, lambda: self.settings, self.gateway)

    def save(self, data):
        self.state = copy.deepcopy(data)

    def gateway(self, settings, path, params, method):
        self.calls.append((path, params, method))
        o = self.state['paymentOrders'][params['mchOrderNo']]
        return self.result(o['id'], 'PROCESSING')

    def create(self, level='honor'):
        return self.payments.create('buyer', {'level': level, 'method': 'wechat', 'amount': 1})

    def result(self, order_id, status='SUCCESS', **changes):
        o = self.state['paymentOrders'][order_id]
        result = {'mchKey': '123', 'mchOrderNo': order_id, 'serialOrderNo': 'PAY-' + order_id,
                  'amount': o['amount'], 'realAmount': o['amount'], 'payStatus': status,
                  'nonce': 'abcdefgh', 'timestamp': 1790247000000,
                  'url': {'payUrl': 'https://cashier.example.com/pay'}}
        result.update(changes)
        return result

    def notify(self, result):
        result = {k: v for k, v in result.items() if k != 'url'}
        result['sign'] = sign(result, self.settings['secret'])
        self.payments.notify(result)

    def test_document_signature(self):
        params = {'mchOrderNo': 'order000000000001', 'mchKey': '10008', 'timestamp': 1636972859708,
                  'product': 'wechat', 'amount': 20000, 'nonce': '9663d619bb64e95c86d3f00456698400',
                  'notifyUrl': 'http://www.xxx.com/notify/url'}
        # The prose example has a stale digest. The provider's live
        # generatePaymentSign tool (2026-09-24, public dummy credentials)
        # returns this digest for exactly these documented parameters.
        self.assertEqual(sign(params, 'kys-IPuCLXXG6w-leKkrD4ObK'), '14299aaa6bcb2a4e8bcbbf3f764782c9')
        self.assertEqual(sign({'a': 0, 'b': '', 'c': None, 'sign': 'ignored'}, 's'), sign({'a': 0}, 's'))

    def test_server_price_and_duplicate_clicks(self):
        with ThreadPoolExecutor(max_workers=8) as pool:
            orders = list(pool.map(lambda _: self.create(), range(8)))
        self.assertEqual(len({o['id'] for o in orders}), 1)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(orders[0]['amount'], 1500000)
        self.assertEqual(self.state['users'][0]['memberLevel'], 'none')

    def test_duplicate_concurrent_callbacks_reward_once(self):
        order = self.create()
        result = self.result(order['id'])
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(lambda _: self.notify(result), range(8)))
        self.assertEqual(self.state['users'][0]['memberLevel'], 'honor')
        self.assertEqual(len(self.state['users'][0]['rechargeRecords']), 1)
        self.assertEqual(self.state['users'][1]['balance'], 500)
        self.notify(self.result(order['id'], 'PROCESSING'))
        self.assertEqual(self.state['paymentOrders'][order['id']]['status'], 'SUCCESS')

    def test_tamper_and_amount_mismatch_rejected(self):
        order = self.create()
        result = self.result(order['id'])
        for changes in ({'realAmount': 1}, {'realAmount': None}, {'realAmount': '1500000'}, {'amount': 1},
                        {'mchKey': 'other'}, {'serialOrderNo': 'different'}, {'mchUserId': 'other'}):
            with self.subTest(changes=changes), self.assertRaises(PaymentError):
                self.notify(dict(result, **changes))
        result.pop('url')
        result['sign'] = 'f' * 32
        with self.assertRaises(PaymentError):
            self.payments.notify(result)
        self.assertEqual(self.state['users'][0]['memberLevel'], 'none')
        self.assertEqual(self.state['users'][1]['balance'], 0)

    def test_query_repairs_missed_callback_and_denies_other_users(self):
        order = self.create('gold')
        with self.assertRaises(PaymentError):
            self.payments.query('inviter', order['id'])
        self.payments.gateway = lambda settings, path, params, method: self.result(params['mchOrderNo'])
        self.assertEqual(self.payments.query('buyer', order['id'])['status'], 'SUCCESS')
        self.assertEqual(self.state['users'][1]['balance'], 200)

    def test_timeout_keeps_order_without_membership(self):
        def timeout(*args):
            raise PaymentError('timeout', 502)
        self.payments.gateway = timeout
        order = self.create()
        self.assertEqual(order['status'], 'UNKNOWN')
        self.assertEqual(self.create()['id'], order['id'])
        self.assertEqual(self.state['users'][0]['memberLevel'], 'none')

    def test_gateway_refusal_marks_terminal_and_frees_next_attempt(self):
        # Observed live 2026-09-28: product 9999 answers code 608
        # "金额未匹配到通道" for the ¥300 / ¥3000 tiers. That is a refusal, not a
        # timeout -- nothing was created upstream, so the order must become a
        # terminal EXCEPTION (not UNKNOWN), otherwise the app would tell the user
        # to wait and query an order that will never exist.
        def refuse(*args):
            raise GatewayRejected('608', '该充值档位暂时无法受理，请更换档位或联系客服', 409)
        self.payments.gateway = refuse
        order = self.create(level='honor')
        self.assertEqual(order['status'], 'EXCEPTION')
        self.assertIsNone(order.get('payUrl'))
        self.assertEqual(self.state['users'][0]['memberLevel'], 'none')
        # A refused order must not block the next attempt: EXCEPTION is absent
        # from create()'s pending list, so switching to another tier can proceed.
        self.payments.gateway = self.gateway
        retry = self.create(level='diamond')
        self.assertNotEqual(retry['id'], order['id'])
        self.assertEqual(retry['status'], 'PROCESSING')

    def test_gateway_refusal_is_not_swallowed_as_unknown(self):
        # Guard the regression directly: a refused init must never surface as
        # UNKNOWN, because UNKNOWN implies "maybe payable, go query it".
        def refuse(*args):
            raise GatewayRejected('608', 'unavailable', 409)
        self.payments.gateway = refuse
        order = self.create()
        self.assertNotEqual(order['status'], 'UNKNOWN')
        self.assertEqual(order['status'], 'EXCEPTION')

    def test_test_orders_do_not_activate(self):
        order = self.create()
        self.notify(self.result(order['id'], 'TEST'))
        self.assertEqual(self.state['users'][0]['memberLevel'], 'none')

    def test_atomic_save_failure_can_retry(self):
        order = self.create()
        def fail(data):
            raise OSError('disk full')
        self.ns['save_users'] = fail
        with self.assertRaises(OSError):
            self.notify(self.result(order['id']))
        self.assertEqual(self.state['users'][0]['memberLevel'], 'none')
        self.ns['save_users'] = self.save
        self.notify(self.result(order['id']))
        self.assertEqual(self.state['users'][1]['balance'], 500)

    def test_notify_http_response_and_disabled_configuration(self):
        order = self.create()
        body = self.result(order['id'])
        body.pop('url')
        body['sign'] = sign(body, self.settings['secret'])
        ns = dict(self.ns, read_json_body=lambda handler, limit: body)
        class Handler:
            path = '/api/payments/notify'
            def __init__(self):
                self.wfile = io.BytesIO()
            def send_json(self, status, value):
                self.status, self.value = status, value
            def send_response(self, status):
                self.status = status
            def send_header(self, *args):
                pass
            def end_headers(self):
                pass
            def do_GET(self):
                raise AssertionError('unexpected fallback')
            def do_POST(self):
                raise AssertionError('unexpected fallback')
        with patch('payment_gateway.config', return_value=self.settings):
            install(Handler, ns)
            # Default arguments bind at definition, so provide config through
            # the actual config file boundary used by the installed service.
            with patch('payment_gateway.open', mock_open(read_data=json.dumps(self.settings))):
                handler = Handler()
                handler.do_POST()
                self.assertEqual(handler.status, 200)
                self.assertEqual(handler.wfile.getvalue(), b'SUCCESS')
                body['sign'] = 'invalid'
                handler = Handler()
                handler.do_POST()
                self.assertEqual(handler.status, 403)
                self.assertEqual(handler.wfile.getvalue(), b'')
        with patch('payment_gateway.config', side_effect=PaymentError('disabled', 503)):
            handler = Handler()
            handler.path = '/api/payments/config'
            handler.do_GET()
            self.assertEqual(handler.value, {'enabled': False, 'methods': []})


class CallGatewayMappingTest(unittest.TestCase):
    """call_gateway must translate the provider's business codes faithfully.

    A refusal and a transport timeout have opposite meanings for the caller:
    refusal => nothing created (terminal), timeout => maybe created (queryable).
    Collapsing both into a generic 502 previously hid code 608 from the app.
    """

    def setUp(self):
        self.settings = {'gateway': 'https://gw.example.com', 'mchKey': '130', 'secret': 's'}

    def _respond(self, payload):
        """Patch urlopen so call_gateway sees `payload` as the gateway reply."""
        body = json.dumps(payload).encode()
        resp = mock_open()
        handle = io.BytesIO(body)
        cm = patch('payment_gateway.build_opener')
        opener = cm.start()
        self.addCleanup(cm.stop)
        opener.return_value.open.return_value.__enter__.return_value.read.return_value = body
        return opener

    def test_code_608_becomes_gateway_rejected(self):
        import payment_gateway
        self._respond({'code': '608', 'message': '未匹配到通道', 'data': None})
        with self.assertRaises(GatewayRejected) as ctx:
            payment_gateway.call_gateway(self.settings, 'init', {'a': 1}, 'POST')
        self.assertEqual(ctx.exception.code, '608')
        self.assertEqual(ctx.exception.status, 409)
        # The message must be actionable, not the misleading "query later" text.
        self.assertIn('更换档位', str(ctx.exception))

    def test_other_business_code_still_rejected_with_502(self):
        import payment_gateway
        self._respond({'code': '601', 'message': '重复建单', 'data': None})
        with self.assertRaises(GatewayRejected) as ctx:
            payment_gateway.call_gateway(self.settings, 'init', {'a': 1}, 'POST')
        self.assertEqual(ctx.exception.code, '601')
        self.assertEqual(ctx.exception.status, 502)

    def test_success_returns_data(self):
        import payment_gateway
        self._respond({'code': '200', 'data': {'serialOrderNo': 'X1'}})
        out = payment_gateway.call_gateway(self.settings, 'init', {'a': 1}, 'POST')
        self.assertEqual(out, {'serialOrderNo': 'X1'})

    def test_transport_failure_stays_plain_payment_error(self):
        import payment_gateway
        cm = patch('payment_gateway.build_opener')
        opener = cm.start()
        self.addCleanup(cm.stop)
        opener.return_value.open.side_effect = TimeoutError('read timed out')
        with patch('payment_gateway.time.sleep'):   # skip the retry backoff
            with self.assertRaises(PaymentError) as ctx:
                payment_gateway.call_gateway(self.settings, 'init', {'a': 1}, 'POST')
        self.assertNotIsInstance(ctx.exception, GatewayRejected)
        self.assertEqual(ctx.exception.status, 502)


if __name__ == '__main__':
    unittest.main()
