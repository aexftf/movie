"""Exercise money operations without touching real users or starting a server."""
import ast
import copy
import hmac
import math
import os
import threading
import time
import unittest
from pathlib import Path

tree = ast.parse(Path(__file__).with_name('upload-server.py').read_text(encoding='utf-8'))
handler = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'UploadHandler')
post = next(n for n in handler.body if isinstance(n, ast.FunctionDef) and n.name == 'do_POST')
ns = dict(hmac=hmac, math=math, os=os, time=time, USER_LOCK=threading.RLock(), WITHDRAWAL_LOCK=threading.RLock())
exec(compile(ast.Module(body=[post], type_ignores=[]), '<handler>', 'exec'), ns)

class PayoutTests(unittest.TestCase):
    def setUp(self):
        self.data = {'users': [{'id': 'U1', 'balance': 100}]}
        self.rows = []
        ns.update(load_users=lambda: copy.deepcopy(self.data), save_users=lambda d: setattr(self, 'data', d),
                  load_withdrawals=lambda: copy.deepcopy(self.rows), save_withdrawals=lambda d: setattr(self, 'rows', d),
                  read_json_body=lambda h: h.body)
    def call(self, **overrides):
        self.path = '/api/admin/debit'
        self.body = dict(userId='U1', amount=100, note='transfer 123', requestId='one', adminPassword=os.environ.get('SHORTMAX_ADMIN_PASSWORD', 'Admin@2026'))
        self.body.update(overrides)
        ns['do_POST'](self)
        return self.status
    def send_json(self, status, data): self.status = status
    def test_debit_once(self):
        self.assertEqual(self.call(), 200)
        self.assertEqual(self.data['users'][0]['balance'], 0)
        self.assertEqual(self.call(), 200)
        self.assertEqual(len(self.data['manualPayouts']), 1)
    def test_partial(self):
        self.assertEqual(self.call(amount=30), 200)
        self.assertEqual(self.data['users'][0]['balance'], 70)
    def test_invalid(self):
        for value in [-1, 0, 101, float('nan'), float('inf'), 0.001]:
            self.assertEqual(self.call(amount=value), 400)
            self.assertEqual(self.data['users'][0]['balance'], 100)
    def test_permission(self):
        self.assertEqual(self.call(adminPassword='wrong'), 403)
        self.assertEqual(self.data['users'][0]['balance'], 100)
    def test_pending_and_paid(self):
        self.rows = [{'id': 'W1', 'userId': 'U1', 'status': 'processing'}]
        self.assertEqual(self.call(), 409)
        self.path = '/api/admin/withdraw-paid'
        self.body['id'] = 'W1'
        ns['do_POST'](self)
        ns['do_POST'](self)
        self.assertEqual(self.rows[0]['status'], 'success')
        self.assertEqual(self.data['users'][0]['balance'], 100)

if __name__ == '__main__': unittest.main()
