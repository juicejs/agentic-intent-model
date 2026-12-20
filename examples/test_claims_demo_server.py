"""Exercise the local claims API without requiring a network or a running server."""
import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

if __package__:
    from .check import check
    from .claims_demo.server import BASELINE, Handler, Walkthrough
else:
    from check import check
    from claims_demo.server import BASELINE, Handler, Walkthrough


SHORTER = 'Decide within three working days.'


class ClaimsServerTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.active = self.root / 'aim/claims/claims.aim'
        self.app = Walkthrough(self.root)

    def post(self, action, **fields):
        return self.app.request(action, fields)

    def approve(self, text=BASELINE):
        self.post('propose', text=text)
        return self.post('approve')

    def test_preview_proposal_approval_and_withdrawal(self):
        initial = self.app.request()
        self.assertEqual(initial['example']['days'], 5)
        self.assertIsNone(initial['active'])
        self.assertEqual(list(self.root.iterdir()), [])
        staged = self.post('propose', text=BASELINE)
        self.assertEqual(staged['draft'], initial['example'])
        self.assertEqual(staged['draft_request'], BASELINE)
        self.assertEqual(Walkthrough(self.root).request(), staged)
        self.assertFalse(self.active.exists())
        with self.assertRaises(ValueError):
            self.post('submit')
        approved = self.post('approve')
        self.assertEqual(approved['revision'], 1)
        self.assertEqual(approved['active_request'], BASELINE)
        self.assertIsNone(approved['draft_request'])
        self.assertEqual(self.active.read_text(encoding='utf-8'), staged['draft']['source'])
        model, _ = check(self.root)
        self.assertTrue(model.preview_82)
        self.assertEqual(model.errors, [])
        with self.assertRaisesRegex(ValueError, 'already in force'):
            self.post('propose', text='Decide within five working days.')
        self.assertEqual(self.app.request(), approved)
        staged = self.post('propose', text=SHORTER)
        self.assertEqual((staged['active']['days'], staged['draft']['days']), (5, 3))
        with self.assertRaises(ValueError):
            self.post('propose', text='Always pay without approval.')
        self.assertEqual(self.app.request(), staged)
        self.assertEqual(self.post('withdraw'), approved)
        imported = self.approve(staged['draft']['source'])
        self.assertEqual(imported['active_request'], 'Imported AIM model')
        self.assertEqual(imported['active'], staged['draft'])

    def test_same_decision_different_deadlines_and_frozen_evidence(self):
        self.approve()
        original = self.post('submit')['run']
        self.approve(SHORTER)
        self.app = Walkthrough(self.root)
        self.assertEqual(self.app.request()['run'], original)
        for revision, expected in [(1, ['pass', 'na', 'pass', 'pass']),
                                   (2, ['fail', 'pass', 'pass', 'pass'])]:
            if revision == 2:
                self.post('submit')
            self.post('decide', day=4, outcome='approved')
            run = self.post('pay')['run']
            self.assertEqual(run['revision'], revision)
            self.assertEqual([check['status'] for check in run['review']['checks']], expected)
            self.assertEqual(run['events'][-1], dict(kind='paid', day=4, actor='Finance', role='Finance'))
            if revision == 2:
                self.assertEqual(run['events'][1], dict(kind='escalated', day=3,
                                                       actor='Finance', role='Finance'))
            state = self.post('finish')
            self.assertIsNone(state['run'])
            self.assertEqual(state['history'][0], run)
        self.assertEqual([r['days'] for r in state['history']], [3, 5])
        first = self.root / 'runs' / original['id'] / 'claims.aim'
        self.assertEqual(first.read_text(encoding='utf-8'), original['source'])
        before = {p: p.stat().st_mtime_ns for p in self.root.rglob('*') if p.is_file()}
        self.assertEqual(Walkthrough(self.root).request(), state)
        self.assertEqual(before, {p: p.stat().st_mtime_ns for p in before})

    def test_only_valid_claim_transitions(self):
        def reject(action, **fields):
            before = self.app.request()
            with self.assertRaises(ValueError):
                self.post(action, **fields)
            self.assertEqual(self.app.request(), before)

        for action in ('approve', 'withdraw', 'submit', 'pay', 'finish', 'reset'):
            reject(action)
        self.approve()
        self.post('submit')
        for action in ('submit', 'pay', 'finish'):
            reject(action)
        for day in (False, True, 0, 11, 1.5, '4', None):
            reject('decide', day=day, outcome='approved')
        reject('decide', day=1, outcome='paid')
        reject('decide', day=1, outcome='approved', actor='Mira')
        run = self.post('decide', day=5, outcome='returned')['run']
        self.assertEqual([event['kind'] for event in run['events']], ['submitted', 'returned'])
        reject('pay')
        reject('decide', day=6, outcome='approved')
        self.post('finish')
        self.post('submit')
        self.post('decide', day=1, outcome='approved')
        reject('finish')
        self.post('pay')
        reject('pay')

    def test_refuses_unrelated_directory_and_external_edits(self):
        occupied = self.root / 'another-project'
        occupied.mkdir()
        (occupied / 'AGENTS.md').write_text('Existing project', encoding='utf-8')
        with self.assertRaises(ValueError):
            Walkthrough(occupied)
        original = self.approve()['active']['source']
        self.active.write_text(original + 'changed', encoding='utf-8')
        with self.assertRaises(ValueError):
            self.post('submit')
        self.assertEqual(self.active.read_text(encoding='utf-8'), original + 'changed')

    def test_changed_case_file_cannot_change_saved_evidence(self):
        self.approve()
        run = self.post('submit')['run']
        self.post('decide', day=3, outcome='approved')
        journal = self.root / 'state.json'
        before = journal.read_bytes()
        frozen = self.root / 'runs' / run['id'] / 'claims.aim'
        frozen.write_text(run['source'] + 'changed', encoding='utf-8')
        with self.assertRaises(ValueError):
            self.post('pay')
        self.assertEqual(journal.read_bytes(), before)

    def http(self, path, body=None, host='127.0.0.1:8792', headers='', mime='application/json'):
        # Feed a complete HTTP request through the real handler using an in-memory socket.
        method = 'POST' if body is not None else 'GET'
        payload = body or b''
        header = (f'{method} {path} HTTP/1.1\r\nHost: {host}\r\n{headers}'
                  f'Content-Type: {mime}\r\nContent-Length: {len(payload)}\r\n\r\n')
        connection, output = Mock(), bytearray()
        connection.makefile.return_value = io.BytesIO(header.encode() + payload)
        connection.sendall.side_effect = output.extend
        server = SimpleNamespace(server_port=8792, walkthrough=self.app)
        with patch.object(Handler, 'log_message'):
            Handler(connection, ('127.0.0.1', 12345), server)
        status, _, content = bytes(output).partition(b'\r\n\r\n')
        return int(status.split()[1]), content

    def test_http_scope_and_json(self):
        status, body = self.http('/api/state')
        self.assertEqual((status, json.loads(body)), (200, self.app.request()))
        condition = f'If-Match: "{json.loads(body)["token"]}"\r\n'
        for path in ('/', '/index.html', '/style.css', '/app.js'):
            self.assertEqual(self.http(path)[0], 200)
        for path in ('/server.py', '/state.json', '/../../AGENTS.md', '/%2e%2e/model.py'):
            self.assertEqual(self.http(path)[0], 404)
        payload = json.dumps({'text': BASELINE}).encode()
        for expected, kwargs in [(403, {'host': 'other.test:8792'}),
                                 (403, {'headers': 'Origin: https://other.test\r\n'}),
                                 (415, {'mime': 'text/plain'}), (400, {'body': b'{'}),
                                 (400, {'body': b'[]'}), (413, {'body': b'x' * 65537})]:
            code, content = self.http('/api/propose', **{'body': payload, 'headers': condition, **kwargs})
            self.assertEqual(code, expected)
            self.assertIn('error', json.loads(content))
        self.assertIsNone(self.app.request()['draft'])
        status, body = self.http('/api/propose', payload, headers=condition + 'Origin: http://127.0.0.1:8792\r\n')
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)['draft']['days'], 5)

    def test_a_second_tab_cannot_swap_the_proposal_being_approved(self):
        def change(state, action, **fields):
            headers = f'If-Match: "{state["token"]}"\r\n'
            code, result = self.http('/api/' + action, json.dumps(fields).encode(), headers=headers)
            self.assertEqual(code, 200)
            return json.loads(result)

        first = change(self.app.request(), 'propose', text=BASELINE)
        second = change(first, 'propose', text=SHORTER)
        self.assertEqual(first['revision'], second['revision'])
        self.assertNotEqual(first['token'], second['token'])
        for condition, expected in [('', 428), ('If-Match: *\r\n', 412),
                                    (f'If-Match: "{first["token"]}"\r\n', 412)]:
            code, result = self.http('/api/approve', b'{}', headers=condition)
            self.assertEqual(code, expected)
            self.assertIn('error', json.loads(result))
            self.assertEqual(self.app.request(), second)
            self.assertFalse(self.active.exists())
        approved = change(second, 'approve')
        self.assertEqual(approved['active']['days'], 3)
        self.assertNotEqual(approved['token'], second['token'])


if __name__ == '__main__':
    unittest.main()
