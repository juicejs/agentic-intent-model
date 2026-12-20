"""Run the offline claims walkthrough with python3 -B -m examples.claims_demo.server."""
import argparse
import hashlib
import json
import threading
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import NamedTemporaryFile

from .model import BASELINE, PREVIEW, inspect_model, propose
from .review import review


HERE = Path(__file__).resolve().parent
ASSETS = {'index.html': 'text/html', 'style.css': 'text/css', 'app.js': 'text/javascript'}
MAX_BODY = 64 * 1024
RECENT = 10
FIELDS = {'propose': {'text'}, 'approve': set(), 'withdraw': set(), 'submit': set(),
          'decide': {'day', 'outcome'}, 'pay': set(), 'finish': set()}
inspect = lru_cache(maxsize=16)(inspect_model)


def digest(source):
    return hashlib.sha256(source.encode('utf-8')).hexdigest()


def token(data):
    # Include the draft and the event log. The approved revision alone cannot
    # distinguish a replacement proposal or a different case in another tab.
    return digest(json.dumps(data, sort_keys=True))


class StaleState(ValueError):
    pass


def read_model(path, expected):
    source = path.read_bytes().decode('utf-8')
    if digest(source) != expected:
        raise ValueError(f'{path.parent.name}/{path.name} changed outside the walkthrough. '
                         'Restore the saved copy first.')
    return source


def save(files):
    """Finish writing each temporary file before replacing any existing data."""
    staged = {}
    try:
        for path, text in files.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile(dir=path.parent, delete=False) as handle:
                staged[path] = Path(handle.name)
                handle.write(text.encode('utf-8'))
        for path, temporary in staged.items():
            temporary.replace(path)
    finally:
        for temporary in staged.values():
            temporary.unlink(missing_ok=True)


def event(kind, day, actor, role):
    return dict(kind=kind, day=day, actor=actor, role=role)


class Walkthrough:
    """Keep the approved model and case snapshots separate from the local journal."""

    def __init__(self, directory):
        self.root = Path(directory).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        if not self.path('state.json').exists() and any(self.root.iterdir()):
            raise ValueError('Choose an empty data directory or an existing claims walkthrough.')
        self.example = inspect(propose(BASELINE))
        self.lock = threading.Lock()

    def path(self, name):
        target = self.root / name
        if target.resolve() != target:
            raise ValueError('The walkthrough cannot use linked data files.')
        return target

    def snapshot(self, number):
        return self.path(f'runs/CLM-{number:03d}/claims.aim')

    def load(self, journal):
        blank = dict(revision=0, active=None, active_request=None, draft=None,
                     draft_request=None, run=None, history=[])
        if not journal.exists():
            return blank
        data = json.loads(journal.read_text(encoding='utf-8'))
        if not isinstance(data, dict) or data.keys() != blank.keys():
            raise ValueError('This state file does not describe a claims walkthrough.')
        return data

    def run_view(self, run, sources):
        if run is None:
            return None
        number = run['number']
        source = sources[number]
        return dict(id=f'CLM-{number:03d}', revision=run['revision'], source=source,
                    days=inspect(source)['days'], events=run['events'],
                    review=review(source, run['events']))

    def request(self, action=None, body=None, *, if_match=None):
        # A browser can send two clicks concurrently. Each sees the previous commit.
        with self.lock:
            journal = self.path('state.json')
            data = self.load(journal)
            if if_match is not None and if_match != f'"{token(data)}"':
                raise StaleState('Another tab changed the walkthrough. Reload and review it before continuing.')
            target = self.path('aim/claims/claims.aim')
            active = read_model(target, data['active']) if data['active'] else None
            recent = data['history'][:RECENT]
            if data['run']:
                recent.append(data['run'])
            sources = {r['number']: read_model(self.snapshot(r['number']), r['digest']) for r in recent}
            writes = {}
            if action is not None:
                if action not in FIELDS or not isinstance(body, dict) or set(body) != FIELDS[action]:
                    raise ValueError('Unexpected request fields.')
                if action in ('propose', 'approve', 'withdraw'):
                    active = self.edit(data, action, body, active, target, writes)
                elif action == 'submit':
                    if not active:
                        raise ValueError('Approve a model before submitting a claim.')
                    if data['run']:
                        raise ValueError('Finish the current claim first.')
                    number = len(data['history']) + 1
                    snapshot = self.snapshot(number)
                    if snapshot.exists():
                        raise ValueError('A saved claim already uses that number.')
                    writes[snapshot] = sources[number] = active
                    data['run'] = dict(number=number, revision=data['revision'], digest=data['active'],
                                       events=[event('submitted', 0, 'Mira', 'Employee')])
                else:
                    self.advance(data, action, body, sources)
                writes[journal] = json.dumps(data, indent=2, ensure_ascii=False) + '\n'

            result = dict(baseline=BASELINE, example=self.example, revision=data['revision'], token=token(data),
                          active=inspect(active) if active else None, active_request=data['active_request'],
                          draft=inspect(data['draft']) if data['draft'] else None,
                          draft_request=data['draft_request'], run=self.run_view(data['run'], sources),
                          history=[self.run_view(run, sources) for run in data['history'][:RECENT]])
            if writes:
                save(writes)
            return result

    def edit(self, data, action, body, active, target, writes):
        if action == 'propose':
            text = body['text']
            data['draft'] = propose(text, active)
            if data['draft'] == active:
                raise ValueError('That deadline is already in force. Choose a different number of working days.')
            data['draft_request'] = 'Imported AIM model' if text.startswith('---') else text
            return active
        if not data['draft']:
            raise ValueError('Propose a change first.')
        if action == 'approve':
            if active is None:
                config = self.path('AGENTS.md')
                if config.exists() or target.exists():
                    raise ValueError('The walkthrough cannot overwrite an existing project.')
                writes[config] = PREVIEW
            active = data['draft']
            writes[target] = active
            data['active'] = digest(active)
            data['active_request'] = data['draft_request']
            data['revision'] += 1
        data['draft'] = data['draft_request'] = None
        return active

    def advance(self, data, action, body, sources):
        run = data['run']
        if not run:
            raise ValueError('Submit a claim first.')
        events = run['events']
        last = events[-1]
        if action == 'decide':
            if last['kind'] != 'submitted':
                raise ValueError('This claim already has a decision.')
            day, outcome = body['day'], body['outcome']
            if type(day) is not int or not 1 <= day <= 10 or outcome not in ('approved', 'returned'):
                raise ValueError('Choose approval or return and a working day from 1 to 10.')
            # Advancing the simulated clock can fire this case's timer before Leo acts.
            limit = inspect(sources[run['number']])['days']
            if day > limit:
                events.append(event('escalated', limit, 'Finance', 'Finance'))
            events.append(event(outcome, day, 'Leo', 'Approver'))
        elif action == 'pay':
            if last['kind'] != 'approved':
                raise ValueError('Only an approved, unpaid claim can be paid.')
            events.append(event('paid', last['day'], 'Finance', 'Finance'))
        elif action == 'finish':
            if last['kind'] not in ('paid', 'returned'):
                raise ValueError('Only a paid or returned claim can be filed.')
            data['history'].insert(0, run)
            data['run'] = None


class Handler(BaseHTTPRequestHandler):
    timeout = 10

    def send(self, code, body, mime='application/json'):
        self.send_response(code)
        if mime == 'application/json':
            if 'token' in body:
                self.send_header('ETag', f'"{body["token"]}"')
            body = json.dumps(body).encode('utf-8')
        self.send_header('Content-Type', mime + '; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy', "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                         "img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; object-src 'none'")
        self.end_headers()
        self.wfile.write(body)

    def local(self):
        port = self.server.server_port
        host = self.headers.get('Host')
        allowed = {f'127.0.0.1:{port}', f'localhost:{port}'}
        if port == 80:
            allowed.update(('127.0.0.1', 'localhost'))
        return (host in allowed and self.headers.get_all('Host') == [host]
                and self.headers.get_all('Origin', []) in ([], ['http://' + host]))

    def do_GET(self):
        if not self.local():
            return self.send(403, {'error': 'Use the local walkthrough address.'})
        path = self.path.partition('?')[0]
        if path == '/api/state':
            return self.api()
        name = 'index.html' if path == '/' else path[1:]
        if name not in ASSETS or not path.startswith('/') or (HERE / name).is_symlink():
            return self.send(404, {'error': 'Unknown page.'})
        self.send(200, (HERE / name).read_bytes(), ASSETS[name])

    def do_POST(self):
        if not self.local():
            return self.send(403, {'error': 'Use the local walkthrough address.'})
        action = self.path.removeprefix('/api/')
        if not self.path.startswith('/api/') or action not in FIELDS:
            return self.send(404, {'error': 'Unknown action.'})
        if self.headers.get_content_type() != 'application/json':
            return self.send(415, {'error': 'Send a JSON request.'})
        length = self.headers.get('Content-Length', '')
        if ('Transfer-Encoding' in self.headers or not length.isascii() or not length.isdigit()
                or self.headers.get_all('Content-Length') != [length]):
            return self.send(400, {'error': 'Expected a single content length.'})
        if len(length) > 5 or int(length) > MAX_BODY:
            return self.send(413, {'error': 'The request exceeds 64 KiB.'})
        try:
            body = json.loads(self.rfile.read(int(length)).decode('utf-8'))
        except (ValueError, RecursionError):
            return self.send(400, {'error': 'Invalid JSON body.'})
        conditions = self.headers.get_all('If-Match', [])
        if len(conditions) != 1:
            return self.send(428, {'error': 'Reload the walkthrough to get the current state.'})
        self.api(action, body, conditions[0])

    def api(self, action=None, body=None, if_match=None):
        try:
            result = self.server.walkthrough.request(action, body, if_match=if_match)
        except StaleState as error:
            return self.send(412, {'error': str(error)})
        except ValueError as error:
            return self.send(400, {'error': str(error)})
        except OSError:
            return self.send(500, {'error': 'Cannot access the local walkthrough files.'})
        self.send(200, result)


def make_server(port, directory):
    walkthrough = Walkthrough(directory)
    server = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    server.walkthrough = walkthrough
    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8792, help='loopback port (default 8792)')
    parser.add_argument('--data-dir', type=Path, default=Path('build/claims-demo'),
                        help='new or existing demo directory (default build/claims-demo)')
    args = parser.parse_args()
    try:
        with make_server(args.port, args.data_dir) as server:
            print(f'Claims walkthrough at http://127.0.0.1:{server.server_port}/', flush=True)
            server.serve_forever()
    except (OSError, ValueError, OverflowError) as error:
        parser.error(str(error))
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
