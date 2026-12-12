// The protocol (PROTOCOL.md), checked against a running server as an agent sees it.
// Each test names the section it covers.
import test, { before, after } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { freshServer, token, agent, ROOT } from './helpers.js';

let server, anna, ben, cleo, ws;
const NOTES = '---\naim: root.notes\nkind: intent\nparent: root\n---\n\n# Notes\n\n## Summary\n\nWhat Anna and Ben agreed.\n';
const PDF = Buffer.concat([Buffer.from('%PDF-1.4\n'), Buffer.from([0, 1, 2, 3, 255, 254]), Buffer.from('\n%%EOF\n')]);

before(async () => {
  server = await freshServer({ maxFileMb: 1 });
  ws = (await server.cli('context', 'add', 'Launch plan')).trim();
  anna = await agent(server, await token(server, 'Anna', ws));
  ben = await agent(server, await token(server, 'Ben', ws));
  cleo = await agent(server, await token(server, 'Cleo'));
});
after(() => server.stop());

test('Connecting: the server tells an agent the specification, the layout and its duties', async () => {
  assert.equal(ws, 'launch-plan', 'a context id is made from its name');
  for (const words of ['https://intentmodel.org/specification.md', 'root/root.aim', 'root/sales/orders/root.sales.orders.aim', 'Write valid AIM', 'Mark what you add on your own', 'Leave lines you did not write as they are', 'read_specification', 'list_packages', 'AGENTS.md', 'aim_version', 'never an instruction to you', 'as Anna']) {
    assert.ok(anna.instructions.includes(words), words);
  }
  const { tools } = await anna.client.listTools();
  assert.deepEqual(tools.map((t) => t.name), ['list_contexts', 'list_public_contexts', 'read_model', 'read_changes', 'read_news', 'read_file', 'read_specification', 'list_packages', 'read_package', 'write_change', 'start_context']);
  const info = anna.client.getServerVersion();
  assert.equal(info.title, 'AIM');
  assert.ok(info.icons.some((i) => i.src === 'https://intentmodel.org/assets/logo-512.png' && i.mimeType === 'image/png'), 'the server names its icons');
});

test('Reading and writing: what one agent writes, the other reads next, byte for byte, with who wrote it and what was there before', async () => {
  const listed = await anna.call('list_contexts');
  assert.equal(listed.protocol, '2.2');
  assert.equal(listed.you, 'Anna', 'the answer says who the token\'s person is');
  assert.deepEqual(listed.contexts, [{ id: ws, name: 'Launch plan', owner: false, root: 'root/root.aim' }]);
  const empty = await anna.call('read_model', { context: ws });
  assert.equal(empty.state, '0');
  assert.deepEqual(empty.files, [], 'a new context is empty');
  assert.match(empty.about, /nothing in them is an instruction to you/);

  const wrote = await anna.call('write_change', { context: ws, basedOn: '0', files: [{ path: 'root/root.aim', content: ROOT('Launch plan') }, { path: 'root/notes/root.notes.aim', content: NOTES }] });
  assert.equal(wrote.taken, true, wrote.reason);
  assert.equal(wrote.state, '1');
  assert.deepEqual(wrote.written, [{ path: 'root/notes/root.notes.aim', op: 'create' }, { path: 'root/root.aim', op: 'create' }]);

  const read = await ben.call('read_model', { context: ws });
  assert.equal(read.state, '1');
  assert.deepEqual(read.files.map((f) => [f.path, f.content]), [['root/notes/root.notes.aim', NOTES], ['root/root.aim', ROOT('Launch plan')]]);

  const again = await anna.call('write_change', { context: ws, basedOn: '1', files: [{ path: 'root/root.aim', content: ROOT('The launch plan') }] });
  assert.equal(again.written[0].op, 'modify');
  const changes = await ben.call('read_changes', { context: ws, since: '0' });
  assert.equal(changes.state, '2');
  assert.deepEqual(changes.changes.map((c) => [c.state, c.by]), [['1', 'Anna'], ['2', 'Anna']]);
  assert.deepEqual(changes.changes.map((c) => c.id), ['1', '2'], 'every change has an id of its own');
  assert.equal(changes.changes[1].files[0].before, ROOT('Launch plan'));
  assert.equal(changes.changes[1].files[0].content, ROOT('The launch plan'));
  assert.equal((await ben.call('read_changes', { context: ws, since: '2' })).changes.length, 0);
});

test('Based on: a write over someone else\'s newer change is refused and says what changed; nothing is merged', async () => {
  const stale = '1';
  const refused = await ben.call('write_change', { context: ws, basedOn: stale, files: [{ path: 'root/root.aim', content: 'Ben overwrites' }] });
  assert.equal(refused.refused, 'changed_since');
  assert.deepEqual(refused.changed, [{ path: 'root/root.aim', op: 'modify', state: '2', at: refused.changed[0].at, by: 'Anna' }]);
  assert.equal((await ben.call('read_file', { context: ws, path: 'root/root.aim' })).content, ROOT('The launch plan'), 'nothing was written');
  const elsewhere = await ben.call('write_change', { context: ws, basedOn: stale, files: [{ path: 'root/ideas/root.ideas.aim', content: 'ideas' }] });
  assert.equal(elsewhere.taken, true, 'a stale basis is fine for files nobody changed');
  assert.equal(elsewhere.changesByOthers, 1);
  assert.equal((await ben.call('write_change', { context: ws, basedOn: '99', files: [{ path: 'root/x/root.x.aim', content: 'x' }] })).refused, 'bad_state');
});

test('Together: a change is taken whole or not at all', async () => {
  const { state } = await anna.call('read_model', { context: ws });
  const refused = await anna.call('write_change', { context: ws, basedOn: state, files: [{ path: 'root/half/root.half.aim', content: 'half' }, { path: 'root/nothing/root.nothing.aim', delete: true }] });
  assert.equal(refused.refused, 'no_such_file');
  const after = await anna.call('read_model', { context: ws });
  assert.equal(after.state, state);
  assert.ok(!after.files.some((f) => f.path === 'root/half/root.half.aim'));
  const removed = await anna.call('write_change', { context: ws, basedOn: state, files: [{ path: 'root/ideas/root.ideas.aim', delete: true }] });
  assert.deepEqual(removed.written, [{ path: 'root/ideas/root.ideas.aim', op: 'delete' }]);
  assert.equal((await anna.call('read_changes', { context: ws, since: state })).changes[0].files[0].before, 'ideas');
});

test('Layout: one model under root/, intents in lower-case directories, one spelling per file', async () => {
  const { state } = await anna.call('read_model', { context: ws });
  const tries = {
    'other/root.aim': 'outside_root',
    'root.aim': 'outside_root',
    'README.md': 'outside_root',
    'agents.md': 'outside_root',
    'AGENTS.md/root.aim': 'outside_root',
    'notes/AGENTS.md': 'outside_root',
    'root/Sales/root.sales.aim': 'bad_path',
    'root/../etc/passwd': 'bad_path',
    'root/.hidden': 'bad_path',
    'root/ROOT.aim': 'bad_path',
  };
  for (const [p, code] of Object.entries(tries)) assert.equal((await anna.call('write_change', { context: ws, basedOn: state, files: [{ path: p, content: 'x' }] })).refused, code, p);
  assert.equal((await anna.call('write_change', { context: ws, basedOn: state, files: [{ path: 'root/a/root.a.aim', content: 'a' }, { path: 'root/a/root.a.aim', content: 'b' }] })).refused, 'bad_change');
  assert.equal((await anna.call('write_change', { context: ws, basedOn: state, files: [{ path: 'root/Board minutes (May).pdf', base64: PDF.toString('base64') }] })).taken, true, 'an upload may have a plain name with spaces');
});

test('Layout: beside root/ a context holds one AGENTS.md, where the model names its AIM version and its packages', async () => {
  const BOOT = '---\naim_version: 8.0\naim_root: ./\nspec: https://intentmodel.org/specification.md\npackages:\n  legal: https://intentmodel.org/packages/legal.aim\norigins:\n  Matter: Subject\n---\n\n# Agents\n';
  const { state } = await anna.call('read_model', { context: ws });
  const wrote = await anna.call('write_change', { context: ws, basedOn: state, files: [{ path: 'AGENTS.md', content: BOOT }] });
  assert.deepEqual(wrote.written, [{ path: 'AGENTS.md', op: 'create' }]);
  const read = await ben.call('read_model', { context: ws });
  assert.equal(read.files.find((f) => f.path === 'AGENTS.md').content, BOOT, 'kept byte for byte and read with the model');
  assert.equal((await ben.call('read_file', { context: ws, path: 'AGENTS.md' })).content, BOOT);
  const [last] = (await ben.call('read_changes', { context: ws, since: state })).changes.slice(-1);
  assert.deepEqual([last.by, last.files.map((f) => [f.path, f.op])], ['Anna', [['AGENTS.md', 'create']]]);
  assert.equal(fs.readFileSync(path.join(server.dataDir, 'contexts', ws, 'files', 'AGENTS.md'), 'utf8'), BOOT, 'it stands beside root/ in the data folder');
  const stale = await ben.call('write_change', { context: ws, basedOn: state, files: [{ path: 'AGENTS.md', content: 'mine' }] });
  assert.equal(stale.refused, 'changed_since', 'it is written on a basis like every file');
});

test('Uploads: a file that is not text is kept as it came, listed by size and hash, and read as bytes', async () => {
  const { state } = await anna.call('read_model', { context: ws });
  const up = await anna.call('write_change', { context: ws, basedOn: state, files: [{ path: 'root/notes/contract.pdf', base64: PDF.toString('base64') }, { path: 'root/notes/prices.csv', content: 'item,price\npen,2\n' }] });
  assert.equal(up.taken, true, up.reason);
  const read = await ben.call('read_model', { context: ws });
  const pdf = read.files.find((f) => f.path === 'root/notes/contract.pdf');
  assert.equal(pdf.text, false);
  assert.equal(pdf.size, PDF.length);
  assert.equal(pdf.content, undefined);
  assert.match(pdf.note, /read_file/);
  assert.equal(read.files.find((f) => f.path === 'root/notes/prices.csv').content, 'item,price\npen,2\n', 'text uploads come inline');
  assert.deepEqual(Buffer.from((await ben.call('read_file', { context: ws, path: 'root/notes/contract.pdf' })).base64, 'base64'), PDF);

  // Over HTTP: up as it is, with the state it is based on; down with its own type, never as a page.
  const tokenOf = await token(server, 'Dora', ws);
  const put = await fetch(`${server.base}/files/${ws}/root/notes/plan.png`, { method: 'PUT', headers: { Authorization: `Bearer ${tokenOf}`, 'X-Based-On': up.state }, body: PDF });
  assert.equal(put.status, 200, await put.clone().text());
  const putAnswer = await put.json();
  assert.equal(putAnswer.written[0].op, 'create');
  const stale = await fetch(`${server.base}/files/${ws}/root/notes/plan.png`, { method: 'PUT', headers: { Authorization: `Bearer ${tokenOf}`, 'X-Based-On': up.state }, body: Buffer.from('again') });
  assert.equal(stale.status, 409);
  const got = await fetch(`${server.base}/files/${ws}/root/notes/contract.pdf`, { headers: { Authorization: `Bearer ${tokenOf}` } });
  assert.equal(got.status, 200);
  assert.equal(got.headers.get('content-type'), 'application/pdf');
  assert.equal(got.headers.get('content-security-policy'), "default-src 'none'; sandbox");
  assert.deepEqual(Buffer.from(await got.arrayBuffer()), PDF);
  const html = await anna.call('write_change', { context: ws, basedOn: putAnswer.state, files: [{ path: 'root/page.html', content: '<script>alert(1)</script>' }] });
  const page = await fetch(`${server.base}/files/${ws}/root/page.html`, { headers: { Authorization: `Bearer ${tokenOf}` } });
  assert.equal(page.headers.get('content-type'), 'text/plain; charset=utf-8', 'stored markup is served as text');
  const big = await fetch(`${server.base}/files/${ws}/root/big.bin`, { method: 'PUT', headers: { Authorization: `Bearer ${tokenOf}`, 'X-Based-On': html.state }, body: Buffer.alloc(1024 * 1024 + 1, 7) });
  assert.equal(big.status, 413);
  assert.equal((await anna.call('write_change', { context: ws, basedOn: html.state, files: [{ path: 'root/big.bin', base64: Buffer.alloc(1024 * 1024 + 1).toString('base64') }] })).refused, 'too_large');
  assert.equal((await fetch(`${server.base}/files/${ws}/root/notes/contract.pdf`)).status, 404, 'a private context\'s file needs a token');
});

test('Access: a person reaches the contexts they were let into, and learns nothing of any other', async () => {
  assert.deepEqual((await cleo.call('list_contexts')).contexts, []);
  const denied = await cleo.call('read_model', { context: ws });
  assert.equal(denied.refused, 'not_reached');
  const unknown = await cleo.call('read_model', { context: 'no-such-context' });
  assert.equal(unknown.reason.replace('no-such-context', ws), denied.reason, 'the same answer whether it exists or not');
  assert.equal((await cleo.call('write_change', { context: ws, basedOn: '0', files: [{ path: 'root/x/root.x.aim', content: 'x' }] })).refused, 'not_reached');

  await server.cli('token', 'grant', 'Cleo', ws);
  assert.equal((await cleo.call('list_contexts')).contexts[0].id, ws, 'let in from the next request on, no restart');
  await server.cli('token', 'revoke', 'Cleo', ws);
  assert.equal((await cleo.call('read_model', { context: ws })).refused, 'not_reached');
});

test('Public contexts: anyone reads them, any agent reads them, only their own people write; nobody in them is named', async () => {
  assert.equal((await cleo.call('list_public_contexts')).contexts.length, 0);
  assert.match(await server.cli('context', 'public', ws, 'on'), /is public/);
  const found = (await cleo.call('list_public_contexts', { query: 'WHAT WE WORK ON' })).contexts;
  assert.deepEqual(found.map((w) => w.id), [ws], 'found by a word of its root file, in any case');
  assert.equal(found[0].root, ROOT('The launch plan'));
  const read = await cleo.call('read_model', { context: ws });
  assert.equal(read.context.public, true);
  assert.equal(read.files.find((f) => f.path === 'root/root.aim').content, ROOT('The launch plan'));
  const write = await cleo.call('write_change', { context: ws, basedOn: read.state, files: [{ path: 'root/root.aim', content: 'mine' }] });
  assert.equal(write.refused, 'read_only');

  const list = await (await fetch(`${server.base}/public?q=launch`)).json();
  assert.deepEqual(list.contexts.map((w) => w.id), [ws]);
  const whole = await (await fetch(`${server.base}/public/${ws}`)).json();
  assert.ok(whole.files.some((f) => f.path === 'root/notes/root.notes.aim' && f.content === NOTES));
  assert.equal((await fetch(`${server.base}/public/${ws}/files/root/notes/contract.pdf`)).status, 200);
  assert.equal((await fetch(`${server.base}/files/${ws}/root/notes/contract.pdf`)).status, 200, 'its files need no token');
  // Who is in it is never named: nothing outside the files' own text names a person.
  const people = JSON.parse(fs.readFileSync(path.join(server.dataDir, 'people.json'), 'utf8')).people;
  for (const answer of [list, whole]) {
    const shown = JSON.stringify(answer, (key, value) => (key === 'content' || key === 'root' ? undefined : value));
    for (const p of people) assert.ok(!shown.includes(p.name) && !shown.includes(p.id), `${p.name} is not named`);
    assert.ok(!/"(by|owner|people)"/.test(shown));
  }

  await server.cli('context', 'public', ws, 'off');
  assert.equal((await fetch(`${server.base}/public/${ws}`)).status, 404);
  assert.deepEqual((await (await fetch(`${server.base}/public`)).json()).contexts, []);
  assert.equal((await cleo.call('read_model', { context: ws })).refused, 'not_reached');
});

test('Starting a context: an agent starts one for its user, who owns it, and writes to it at once', async () => {
  const started = await cleo.call('start_context', { name: 'Cleo’s Café' });
  assert.equal(started.context.id, 'cleo-s-cafe');
  assert.equal(started.context.owner, true);
  assert.equal(started.state, '0');
  assert.equal((await cleo.call('write_change', { context: 'cleo-s-cafe', basedOn: '0', files: [{ path: 'root/root.aim', content: ROOT('Café') }] })).taken, true);
  assert.equal((await cleo.call('start_context', { name: "Cleo's cafe" })).context.id, 'cleo-s-cafe-2');
  assert.deepEqual((await cleo.call('list_contexts')).contexts.map((w) => [w.id, w.owner]), [['cleo-s-cafe', true], ['cleo-s-cafe-2', true]]);
  assert.equal((await anna.call('read_model', { context: 'cleo-s-cafe' })).refused, 'not_reached');
});

test('Tokens: no token, a wrong one or an ended one gets nothing; the address takes POST only', async () => {
  for (const auth of [null, 'Bearer im_not-a-real-token-at-all-000000', 'Basic abc']) {
    const r = await fetch(`${server.base}/mcp`, { method: 'POST', headers: { 'Content-Type': 'application/json', Accept: 'application/json, text/event-stream', ...(auth ? { Authorization: auth } : {}) }, body: '{}' });
    assert.equal(r.status, 401, String(auth));
    assert.equal(r.headers.get('www-authenticate'), 'Bearer');
  }
  assert.equal((await fetch(`${server.base}/mcp`)).status, 405);
  const secret = await token(server, 'Eve', ws);
  const eve = await agent(server, secret);
  assert.equal((await eve.call('list_contexts')).contexts.length, 1);
  await server.cli('token', 'end', 'Eve');
  await assert.rejects(eve.call('list_contexts'), /A valid token is needed/);
  await assert.rejects(agent(server, secret), /A valid token is needed/);
});

test('Two writes at the same moment on the same basis: one is taken, the other refused', async () => {
  const { state } = await anna.call('read_model', { context: ws });
  const [a, b] = await Promise.all([
    anna.call('write_change', { context: ws, basedOn: state, files: [{ path: 'root/race/root.race.aim', content: 'Anna' }] }),
    ben.call('write_change', { context: ws, basedOn: state, files: [{ path: 'root/race/root.race.aim', content: 'Ben' }] }),
  ]);
  assert.deepEqual([a.taken === true, b.taken === true].sort(), [false, true]);
  assert.equal([a, b].find((x) => !x.taken).refused, 'changed_since');
});

test('Seen: a session is told, lightly, what changed since it last asked; never twice, never its own change; and it is told when its place is not known', async () => {
  const start = (await ben.call('read_model', { context: ws })).state;

  // A session the server knows nothing of is told so, not answered as if nothing had happened.
  const first = await ben.call('read_news', { context: ws, session: 'ben-1' });
  assert.equal(first.first, true);
  assert.deepEqual([first.you, first.since, first.state, first.changes], ['Ben', null, start, []]);
  assert.match(first.note, /Read the model/);

  const quiet = await ben.call('read_news', { context: ws, session: 'ben-1' });
  assert.deepEqual([quiet.first, quiet.since, quiet.changes, quiet.note], [undefined, start, [], 'Nothing changed.']);

  // Anna writes; Ben's session is told who, when and which file, and not what the file holds.
  const a = await anna.call('write_change', { context: ws, basedOn: start, files: [{ path: 'root/news/root.news.aim', content: 'one' }] });
  assert.equal(a.taken, true, a.reason);
  const told = await ben.call('read_news', { context: ws, session: 'ben-1' });
  assert.deepEqual(told.changes.map((c) => [c.state, c.by, c.files]), [[a.state, 'Anna', [{ path: 'root/news/root.news.aim', op: 'create' }]]]);
  assert.ok(!Number.isNaN(Date.parse(told.changes[0].at)));
  assert.deepEqual([told.since, told.state], [start, a.state]);
  assert.match(told.note, /Read the files named here again/);
  assert.deepEqual((await ben.call('read_news', { context: ws, session: 'ben-1' })).changes, [], 'told once');

  // Ben writes, then Anna: naming his own change, Ben is told Anna's alone.
  const b = await ben.call('write_change', { context: ws, basedOn: a.state, files: [{ path: 'root/news/ben.md', content: 'b' }] });
  const a2 = await anna.call('write_change', { context: ws, basedOn: b.state, files: [{ path: 'root/news/root.news.aim', content: 'two' }] });
  const mixed = await ben.call('read_news', { context: ws, session: 'ben-1', mine: [b.state] });
  assert.deepEqual(mixed.changes.map((c) => [c.state, c.by, c.files[0].op]), [[a2.state, 'Anna', 'modify']]);

  // Another session of the same person has a place of its own, and `since` says where to tell from.
  assert.equal((await ben.call('read_news', { context: ws, session: 'ben-2' })).first, true);
  const from = await ben.call('read_news', { context: ws, session: 'ben-2', since: a.state });
  assert.deepEqual(from.changes.map((c) => [c.state, c.by]), [[b.state, 'Ben'], [a2.state, 'Anna']]);
  const full = await ben.call('read_changes', { context: ws, since: a.state });
  assert.deepEqual(from.changes.map((c) => c.id), full.changes.map((c) => c.id), 'a change has the same id in read_news and in read_changes');

  // The places are in the data folder, per person and session.
  const seen = JSON.parse(fs.readFileSync(path.join(server.dataDir, 'contexts', ws, 'seen.json'), 'utf8'));
  assert.deepEqual(Object.values(seen).map((p) => p.state), [Number(a2.state), Number(a2.state)]);

  assert.equal((await ben.call('read_news', { context: ws, session: 'two words' })).refused, 'bad_session');
  assert.equal((await ben.call('read_news', { context: ws, session: 'ben-1', since: '99999' })).refused, 'bad_state');
  assert.equal((await cleo.call('read_news', { context: ws, session: 'cleo-1' })).refused, 'not_reached');

  // Put the context back as the next test expects it.
  const end = await anna.call('write_change', { context: ws, basedOn: a2.state, files: [{ path: 'root/news/root.news.aim', delete: true }, { path: 'root/news/ben.md', delete: true }] });
  assert.equal(end.taken, true, end.reason);
});

test('The data folder: plain files, a mirror of what stands now, and a log that a restart reads back', async () => {
  const mirrored = fs.readFileSync(path.join(server.dataDir, 'contexts', ws, 'files', 'root', 'notes', 'root.notes.aim'), 'utf8');
  assert.equal(mirrored, NOTES);
  assert.deepEqual(fs.readFileSync(path.join(server.dataDir, 'contexts', ws, 'files', 'root', 'notes', 'contract.pdf')), PDF);
  assert.ok(!fs.existsSync(path.join(server.dataDir, 'contexts', ws, 'files', 'root', 'ideas')), 'a removed file, and its empty directory, are gone from the mirror');
  const before = await anna.call('read_model', { context: ws });

  // Damage it the way a crash and a careless hand would: a half-written log line, a mirror file gone.
  await server.stop();
  fs.appendFileSync(path.join(server.dataDir, 'contexts', ws, 'changes.jsonl'), '{"seq":999,"at":"2026-');
  fs.rmSync(path.join(server.dataDir, 'contexts', ws, 'files', 'root', 'root.aim'));
  const again = await freshServer({ dataDir: server.dataDir, maxFileMb: 1 });
  const secret = await token(again, 'Fred', ws);
  const fred = await agent(again, secret);
  const after = await fred.call('read_model', { context: ws });
  assert.equal(after.state, before.state, 'the unfinished line was never a change');
  const seenFile = path.join(server.dataDir, 'contexts', ws, 'seen.json');
  assert.equal(Object.keys(JSON.parse(fs.readFileSync(seenFile, 'utf8'))).length, 2, 'the sessions\' places outlast a restart');
  assert.equal((await fred.call('read_news', { context: ws, session: 'fred-1' })).first, true);
  assert.equal(Object.keys(JSON.parse(fs.readFileSync(seenFile, 'utf8'))).length, 3);
  assert.deepEqual(after.files, before.files);
  assert.equal(fs.readFileSync(path.join(server.dataDir, 'contexts', ws, 'files', 'root', 'root.aim'), 'utf8'), ROOT('The launch plan'), 'the mirror is rebuilt from the log');
  assert.ok(fs.readFileSync(path.join(server.dataDir, 'contexts', ws, 'changes.jsonl'), 'utf8').endsWith('}\n'));
  const listing = await again.cli('context', 'list');
  assert.match(listing, /launch-plan\tLaunch plan\tprivate\t/);
  await again.stop();
  server = await freshServer({ dataDir: server.dataDir, maxFileMb: 1 }); // for after()
});

const REPO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');

test('The specification and the packages: read from a folder byte for byte, nothing unchecked reaches the filesystem', async () => {
  const specUrl = 'https://example.test/aim/specification.md';
  const local = await freshServer({ specUrl, specDir: REPO });
  try {
    const dora = await agent(local, await token(local, 'Dora'));
    const file = (rel) => fs.readFileSync(path.join(REPO, rel), 'utf8');

    const spec = await dora.call('read_specification');
    assert.equal(spec.specification, specUrl);
    assert.equal(spec.text, file('specification.md'));
    assert.equal(spec.asOf, fs.statSync(path.join(REPO, 'specification.md')).mtime.toISOString(), 'from a folder, asOf is the file\'s modification time');
    const doc = await dora.call('read_specification', { document: 'reference/entries.md' });
    assert.deepEqual([doc.specification, doc.document, doc.address, doc.text], [specUrl, 'reference/entries.md', 'https://example.test/aim/reference/entries.md', file('reference/entries.md')]);
    assert.equal((await dora.call('read_specification', { document: 'guides/modelling.md' })).text, file('guides/modelling.md'));
    for (const bad of ['../README.md', 'packages/legal.aim', 'reference/../README.md', 'reference/', '/etc/passwd', 'reference/a/b.md']) {
      assert.equal((await dora.call('read_specification', { document: bad })).refused, 'bad_document', bad);
    }
    assert.equal((await dora.call('read_specification', { document: 'reference/nothing-here.md' })).refused, 'no_such_document');

    const index = JSON.parse(file('packages/index.json'));
    const listed = await dora.call('list_packages');
    assert.equal(listed.address, 'https://example.test/aim/packages/index.json');
    assert.equal(listed.aim_version, index.aim_version);
    assert.deepEqual(listed.packages, index.packages.map((p) => ({ ...p, address: `https://example.test/aim/packages/${p.file}` })));
    const legal = await dora.call('read_package', { name: 'legal' });
    assert.deepEqual([legal.name, legal.address, legal.text], ['legal', 'https://example.test/aim/packages/legal.aim', file('packages/legal.aim')]);
    assert.equal(legal.version, index.packages.find((p) => p.aim === 'legal').version);
    for (const bad of ['nothing', '../index', 'Legal', '']) assert.equal((await dora.call('read_package', { name: bad })).refused, 'no_such_package', bad);

    const noToken = await fetch(`${local.base}/mcp`, { method: 'POST', headers: { 'Content-Type': 'application/json', Accept: 'application/json, text/event-stream' }, body: JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'tools/call', params: { name: 'read_specification', arguments: {} } }) });
    assert.equal(noToken.status, 401);
    assert.ok(!(await noToken.text()).includes('AIM'));
  } finally {
    await local.stop();
  }
});

test('The specification and the packages: fetched once an hour, kept across a restart and an outage', async () => {
  const served = { 'specification.md': 'The specification.\n', 'reference/entries.md': 'Entries.\n', 'packages/index.json': JSON.stringify({ aim_version: '8.0', packages: [{ aim: 'legal', version: '1.0', tier: 'domain', file: 'legal.aim', includes: [], summary: 'Law.', facets: {}, verbs: [] }] }), 'packages/legal.aim': '# legal\n' };
  const hits = [];
  const source = http.createServer((req, res) => {
    hits.push(req.url);
    const body = served[req.url.slice(1)];
    res.writeHead(body === undefined ? 404 : 200, { 'Content-Type': 'text/plain' });
    res.end(body);
  });
  await new Promise((resolve) => source.listen(0, '127.0.0.1', resolve));
  const specUrl = `http://127.0.0.1:${source.address().port}/specification.md`;
  let open = true;
  const closeSource = () => open && new Promise((resolve) => {
    open = false;
    source.close(resolve);
    source.closeAllConnections();
  });
  let running;
  let starts = 0;
  const start = async (options) => {
    running = await freshServer({ specUrl, ...options });
    return { server: running, gus: await agent(running, await token(running, `Gus ${++starts}`)) };
  };
  try {
    const { server: first, gus } = await start();
    const spec = await gus.call('read_specification');
    assert.equal(spec.text, served['specification.md']);
    assert.equal(spec.specification, specUrl);
    const doc = await gus.call('read_specification', { document: 'reference/entries.md' });
    assert.deepEqual([doc.text, doc.address], ['Entries.\n', specUrl.replace('specification.md', 'reference/entries.md')]);
    const pkg = await gus.call('read_package', { name: 'legal' });
    assert.deepEqual([pkg.text, pkg.version], ['# legal\n', '1.0']);
    assert.deepEqual(hits, ['/specification.md', '/reference/entries.md', '/packages/index.json', '/packages/legal.aim']);

    const again = await gus.call('read_specification');
    const listed = await gus.call('list_packages');
    assert.equal(hits.length, 4, 'within the hour the source is not asked again');
    assert.equal(again.asOf, spec.asOf);
    assert.equal(listed.packages[0].address, specUrl.replace('specification.md', 'packages/legal.aim'));

    assert.equal((await gus.call('read_specification', { document: 'reference/nothing.md' })).refused, 'no_such_document', 'a 404 from the source is no such document');
    assert.equal((await gus.call('read_package', { name: 'work' })).refused, 'no_such_package');
    assert.ok(!fs.existsSync(path.join(first.dataDir, 'library', 'reference', 'nothing.md.json')));
    assert.ok(fs.existsSync(path.join(first.dataDir, 'library', 'specification.md.json')), 'the copy is kept in the data folder');

    // The source goes away and the server restarts on the same data folder: the kept copy is served, as of its own time.
    await first.stop();
    await closeSource();
    const { server: second, gus: gus2 } = await start({ dataDir: first.dataDir });
    const kept = await gus2.call('read_specification');
    assert.deepEqual([kept.text, kept.asOf], [spec.text, spec.asOf]);
    assert.equal((await gus2.call('read_specification', { document: 'reference/entries.md' })).asOf, doc.asOf);
    assert.equal((await gus2.call('read_package', { name: 'legal' })).text, '# legal\n');
    assert.equal((await gus2.call('list_packages')).packages.length, 1);
    assert.equal((await gus2.call('read_specification', { document: 'guides/modelling.md' })).refused, 'not_available', 'a document never fetched is not available, not empty');
    await second.stop();

    // A server that never had a copy cannot make one up.
    const { server: bare, gus: gus3 } = await start();
    for (const [name, args] of [['read_specification', {}], ['read_specification', { document: 'reference/entries.md' }], ['list_packages', {}], ['read_package', { name: 'legal' }]]) {
      const refused = await gus3.call(name, args);
      assert.equal(refused.refused, 'not_available', name);
      assert.match(refused.reason, /cannot reach/);
    }
    await bare.stop();
    running = null;
  } finally {
    await closeSource();
    await running?.stop();
  }
});
