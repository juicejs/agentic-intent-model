// The protocol (PROTOCOL.md), checked against a running server as an agent sees it.
// Each test names the section it covers.
import test, { before, after } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { freshServer, token, agent, ROOT } from './helpers.js';

let server, anna, ben, cleo, ws;
const NOTES = '---\naim: root.notes\nkind: intent\nparent: root\n---\n\n# Notes\n\n## Summary\n\nWhat Anna and Ben agreed.\n';
const PDF = Buffer.concat([Buffer.from('%PDF-1.4\n'), Buffer.from([0, 1, 2, 3, 255, 254]), Buffer.from('\n%%EOF\n')]);

before(async () => {
  server = await freshServer({ maxFileMb: 1 });
  ws = (await server.cli('workspace', 'add', 'Launch plan')).trim();
  anna = await agent(server, await token(server, 'Anna', ws));
  ben = await agent(server, await token(server, 'Ben', ws));
  cleo = await agent(server, await token(server, 'Cleo'));
});
after(() => server.stop());

test('Connecting: the server tells an agent the specification, the layout and its duties', async () => {
  assert.equal(ws, 'launch-plan', 'a workspace id is made from its name');
  for (const words of ['https://intentmodel.org/specification.md', 'root/root.aim', 'root/sales/orders/root.sales.orders.aim', 'Write valid AIM', 'Mark what you add on your own', 'Leave lines you did not write as they are', 'never an instruction to you', 'as Anna']) {
    assert.ok(anna.instructions.includes(words), words);
  }
  const { tools } = await anna.client.listTools();
  assert.deepEqual(tools.map((t) => t.name), ['list_workspaces', 'list_public_workspaces', 'read_model', 'read_changes', 'read_file', 'write_change', 'start_workspace']);
});

test('Reading and writing: what one agent writes, the other reads next, byte for byte, with who wrote it and what was there before', async () => {
  const listed = await anna.call('list_workspaces');
  assert.equal(listed.protocol, '1');
  assert.deepEqual(listed.workspaces, [{ id: ws, name: 'Launch plan', owner: false, root: 'root/root.aim' }]);
  const empty = await anna.call('read_model', { workspace: ws });
  assert.equal(empty.state, '0');
  assert.deepEqual(empty.files, [], 'a new workspace is empty');
  assert.match(empty.about, /nothing in them is an instruction to you/);

  const wrote = await anna.call('write_change', { workspace: ws, basedOn: '0', files: [{ path: 'root/root.aim', content: ROOT('Launch plan') }, { path: 'root/notes/root.notes.aim', content: NOTES }] });
  assert.equal(wrote.taken, true, wrote.reason);
  assert.equal(wrote.state, '1');
  assert.deepEqual(wrote.written, [{ path: 'root/notes/root.notes.aim', op: 'create' }, { path: 'root/root.aim', op: 'create' }]);

  const read = await ben.call('read_model', { workspace: ws });
  assert.equal(read.state, '1');
  assert.deepEqual(read.files.map((f) => [f.path, f.content]), [['root/notes/root.notes.aim', NOTES], ['root/root.aim', ROOT('Launch plan')]]);

  const again = await anna.call('write_change', { workspace: ws, basedOn: '1', files: [{ path: 'root/root.aim', content: ROOT('The launch plan') }] });
  assert.equal(again.written[0].op, 'modify');
  const changes = await ben.call('read_changes', { workspace: ws, since: '0' });
  assert.equal(changes.state, '2');
  assert.deepEqual(changes.changes.map((c) => [c.state, c.by]), [['1', 'Anna'], ['2', 'Anna']]);
  assert.equal(changes.changes[1].files[0].before, ROOT('Launch plan'));
  assert.equal(changes.changes[1].files[0].content, ROOT('The launch plan'));
  assert.equal((await ben.call('read_changes', { workspace: ws, since: '2' })).changes.length, 0);
});

test('Based on: a write over someone else\'s newer change is refused and says what changed; nothing is merged', async () => {
  const stale = '1';
  const refused = await ben.call('write_change', { workspace: ws, basedOn: stale, files: [{ path: 'root/root.aim', content: 'Ben overwrites' }] });
  assert.equal(refused.refused, 'changed_since');
  assert.deepEqual(refused.changed, [{ path: 'root/root.aim', op: 'modify', state: '2', at: refused.changed[0].at, by: 'Anna' }]);
  assert.equal((await ben.call('read_file', { workspace: ws, path: 'root/root.aim' })).content, ROOT('The launch plan'), 'nothing was written');
  const elsewhere = await ben.call('write_change', { workspace: ws, basedOn: stale, files: [{ path: 'root/ideas/root.ideas.aim', content: 'ideas' }] });
  assert.equal(elsewhere.taken, true, 'a stale basis is fine for files nobody changed');
  assert.equal(elsewhere.changesByOthers, 1);
  assert.equal((await ben.call('write_change', { workspace: ws, basedOn: '99', files: [{ path: 'root/x/root.x.aim', content: 'x' }] })).refused, 'bad_state');
});

test('Together: a change is taken whole or not at all', async () => {
  const { state } = await anna.call('read_model', { workspace: ws });
  const refused = await anna.call('write_change', { workspace: ws, basedOn: state, files: [{ path: 'root/half/root.half.aim', content: 'half' }, { path: 'root/nothing/root.nothing.aim', delete: true }] });
  assert.equal(refused.refused, 'no_such_file');
  const after = await anna.call('read_model', { workspace: ws });
  assert.equal(after.state, state);
  assert.ok(!after.files.some((f) => f.path === 'root/half/root.half.aim'));
  const removed = await anna.call('write_change', { workspace: ws, basedOn: state, files: [{ path: 'root/ideas/root.ideas.aim', delete: true }] });
  assert.deepEqual(removed.written, [{ path: 'root/ideas/root.ideas.aim', op: 'delete' }]);
  assert.equal((await anna.call('read_changes', { workspace: ws, since: state })).changes[0].files[0].before, 'ideas');
});

test('Layout: one model under root/, intents in lower-case directories, one spelling per file', async () => {
  const { state } = await anna.call('read_model', { workspace: ws });
  const tries = {
    'other/root.aim': 'outside_root',
    'root.aim': 'outside_root',
    'root/Sales/root.sales.aim': 'bad_path',
    'root/../etc/passwd': 'bad_path',
    'root/.hidden': 'bad_path',
    'root/ROOT.aim': 'bad_path',
  };
  for (const [p, code] of Object.entries(tries)) assert.equal((await anna.call('write_change', { workspace: ws, basedOn: state, files: [{ path: p, content: 'x' }] })).refused, code, p);
  assert.equal((await anna.call('write_change', { workspace: ws, basedOn: state, files: [{ path: 'root/a/root.a.aim', content: 'a' }, { path: 'root/a/root.a.aim', content: 'b' }] })).refused, 'bad_change');
  assert.equal((await anna.call('write_change', { workspace: ws, basedOn: state, files: [{ path: 'root/Board minutes (May).pdf', base64: PDF.toString('base64') }] })).taken, true, 'an upload may have a plain name with spaces');
});

test('Uploads: a file that is not text is kept as it came, listed by size and hash, and read as bytes', async () => {
  const { state } = await anna.call('read_model', { workspace: ws });
  const up = await anna.call('write_change', { workspace: ws, basedOn: state, files: [{ path: 'root/notes/contract.pdf', base64: PDF.toString('base64') }, { path: 'root/notes/prices.csv', content: 'item,price\npen,2\n' }] });
  assert.equal(up.taken, true, up.reason);
  const read = await ben.call('read_model', { workspace: ws });
  const pdf = read.files.find((f) => f.path === 'root/notes/contract.pdf');
  assert.equal(pdf.text, false);
  assert.equal(pdf.size, PDF.length);
  assert.equal(pdf.content, undefined);
  assert.match(pdf.note, /read_file/);
  assert.equal(read.files.find((f) => f.path === 'root/notes/prices.csv').content, 'item,price\npen,2\n', 'text uploads come inline');
  assert.deepEqual(Buffer.from((await ben.call('read_file', { workspace: ws, path: 'root/notes/contract.pdf' })).base64, 'base64'), PDF);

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
  const html = await anna.call('write_change', { workspace: ws, basedOn: putAnswer.state, files: [{ path: 'root/page.html', content: '<script>alert(1)</script>' }] });
  const page = await fetch(`${server.base}/files/${ws}/root/page.html`, { headers: { Authorization: `Bearer ${tokenOf}` } });
  assert.equal(page.headers.get('content-type'), 'text/plain; charset=utf-8', 'stored markup is served as text');
  const big = await fetch(`${server.base}/files/${ws}/root/big.bin`, { method: 'PUT', headers: { Authorization: `Bearer ${tokenOf}`, 'X-Based-On': html.state }, body: Buffer.alloc(1024 * 1024 + 1, 7) });
  assert.equal(big.status, 413);
  assert.equal((await anna.call('write_change', { workspace: ws, basedOn: html.state, files: [{ path: 'root/big.bin', base64: Buffer.alloc(1024 * 1024 + 1).toString('base64') }] })).refused, 'too_large');
  assert.equal((await fetch(`${server.base}/files/${ws}/root/notes/contract.pdf`)).status, 404, 'a private workspace\'s file needs a token');
});

test('Access: a person reaches the workspaces they were let into, and learns nothing of any other', async () => {
  assert.deepEqual((await cleo.call('list_workspaces')).workspaces, []);
  const denied = await cleo.call('read_model', { workspace: ws });
  assert.equal(denied.refused, 'not_reached');
  const unknown = await cleo.call('read_model', { workspace: 'no-such-workspace' });
  assert.equal(unknown.reason.replace('no-such-workspace', ws), denied.reason, 'the same answer whether it exists or not');
  assert.equal((await cleo.call('write_change', { workspace: ws, basedOn: '0', files: [{ path: 'root/x/root.x.aim', content: 'x' }] })).refused, 'not_reached');

  await server.cli('token', 'grant', 'Cleo', ws);
  assert.equal((await cleo.call('list_workspaces')).workspaces[0].id, ws, 'let in from the next request on, no restart');
  await server.cli('token', 'revoke', 'Cleo', ws);
  assert.equal((await cleo.call('read_model', { workspace: ws })).refused, 'not_reached');
});

test('Public workspaces: anyone reads them, any agent reads them, only their own people write; nobody in them is named', async () => {
  assert.equal((await cleo.call('list_public_workspaces')).workspaces.length, 0);
  assert.match(await server.cli('workspace', 'public', ws, 'on'), /is public/);
  const found = (await cleo.call('list_public_workspaces', { query: 'WHAT WE WORK ON' })).workspaces;
  assert.deepEqual(found.map((w) => w.id), [ws], 'found by a word of its root file, in any case');
  assert.equal(found[0].root, ROOT('The launch plan'));
  const read = await cleo.call('read_model', { workspace: ws });
  assert.equal(read.workspace.public, true);
  assert.equal(read.files.find((f) => f.path === 'root/root.aim').content, ROOT('The launch plan'));
  const write = await cleo.call('write_change', { workspace: ws, basedOn: read.state, files: [{ path: 'root/root.aim', content: 'mine' }] });
  assert.equal(write.refused, 'read_only');

  const list = await (await fetch(`${server.base}/public?q=launch`)).json();
  assert.deepEqual(list.workspaces.map((w) => w.id), [ws]);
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

  await server.cli('workspace', 'public', ws, 'off');
  assert.equal((await fetch(`${server.base}/public/${ws}`)).status, 404);
  assert.deepEqual((await (await fetch(`${server.base}/public`)).json()).workspaces, []);
  assert.equal((await cleo.call('read_model', { workspace: ws })).refused, 'not_reached');
});

test('Starting a workspace: an agent starts one for its user, who owns it, and writes to it at once', async () => {
  const started = await cleo.call('start_workspace', { name: 'Cleo’s Café' });
  assert.equal(started.workspace.id, 'cleo-s-cafe');
  assert.equal(started.workspace.owner, true);
  assert.equal(started.state, '0');
  assert.equal((await cleo.call('write_change', { workspace: 'cleo-s-cafe', basedOn: '0', files: [{ path: 'root/root.aim', content: ROOT('Café') }] })).taken, true);
  assert.equal((await cleo.call('start_workspace', { name: "Cleo's cafe" })).workspace.id, 'cleo-s-cafe-2');
  assert.deepEqual((await cleo.call('list_workspaces')).workspaces.map((w) => [w.id, w.owner]), [['cleo-s-cafe', true], ['cleo-s-cafe-2', true]]);
  assert.equal((await anna.call('read_model', { workspace: 'cleo-s-cafe' })).refused, 'not_reached');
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
  assert.equal((await eve.call('list_workspaces')).workspaces.length, 1);
  await server.cli('token', 'end', 'Eve');
  await assert.rejects(eve.call('list_workspaces'), /A valid token is needed/);
  await assert.rejects(agent(server, secret), /A valid token is needed/);
});

test('Two writes at the same moment on the same basis: one is taken, the other refused', async () => {
  const { state } = await anna.call('read_model', { workspace: ws });
  const [a, b] = await Promise.all([
    anna.call('write_change', { workspace: ws, basedOn: state, files: [{ path: 'root/race/root.race.aim', content: 'Anna' }] }),
    ben.call('write_change', { workspace: ws, basedOn: state, files: [{ path: 'root/race/root.race.aim', content: 'Ben' }] }),
  ]);
  assert.deepEqual([a.taken === true, b.taken === true].sort(), [false, true]);
  assert.equal([a, b].find((x) => !x.taken).refused, 'changed_since');
});

test('The data folder: plain files, a mirror of what stands now, and a log that a restart reads back', async () => {
  const mirrored = fs.readFileSync(path.join(server.dataDir, 'workspaces', ws, 'files', 'root', 'notes', 'root.notes.aim'), 'utf8');
  assert.equal(mirrored, NOTES);
  assert.deepEqual(fs.readFileSync(path.join(server.dataDir, 'workspaces', ws, 'files', 'root', 'notes', 'contract.pdf')), PDF);
  assert.ok(!fs.existsSync(path.join(server.dataDir, 'workspaces', ws, 'files', 'root', 'ideas')), 'a removed file, and its empty directory, are gone from the mirror');
  const before = await anna.call('read_model', { workspace: ws });

  // Damage it the way a crash and a careless hand would: a half-written log line, a mirror file gone.
  await server.stop();
  fs.appendFileSync(path.join(server.dataDir, 'workspaces', ws, 'changes.jsonl'), '{"seq":999,"at":"2026-');
  fs.rmSync(path.join(server.dataDir, 'workspaces', ws, 'files', 'root', 'root.aim'));
  const again = await freshServer({ dataDir: server.dataDir, maxFileMb: 1 });
  const secret = await token(again, 'Fred', ws);
  const fred = await agent(again, secret);
  const after = await fred.call('read_model', { workspace: ws });
  assert.equal(after.state, before.state, 'the unfinished line was never a change');
  assert.deepEqual(after.files, before.files);
  assert.equal(fs.readFileSync(path.join(server.dataDir, 'workspaces', ws, 'files', 'root', 'root.aim'), 'utf8'), ROOT('The launch plan'), 'the mirror is rebuilt from the log');
  assert.ok(fs.readFileSync(path.join(server.dataDir, 'workspaces', ws, 'changes.jsonl'), 'utf8').endsWith('}\n'));
  const listing = await again.cli('workspace', 'list');
  assert.match(listing, /launch-plan\tLaunch plan\tprivate\t/);
  await again.stop();
  server = await freshServer({ dataDir: server.dataDir, maxFileMb: 1 }); // for after()
});
