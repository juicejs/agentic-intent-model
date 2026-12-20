// The plugin's hooks, run as Claude Code runs them: a child process with the plugin's options in its environment.
// fetch is replaced by a stand-in (preloaded with --import) that records where the request went and answers
// locally, so no test reaches a real server.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath, pathToFileURL } from 'node:url';

const hooks = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'plugin', 'hooks');
const DEFAULT = 'https://intentmodel.org/mcp';

function runHook(file, env, input = {}) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'aim-hook-test-'));
  const log = path.join(dir, 'requests.log');
  const stub = path.join(dir, 'stub.mjs');
  fs.writeFileSync(stub, `import fs from 'node:fs';
globalThis.fetch = async (url, init) => {
  fs.appendFileSync(${JSON.stringify(log)}, JSON.stringify({ url: String(url), auth: init.headers.authorization }) + '\\n');
  const tool = JSON.parse(init.body).params.name;
  const answers = { list_contexts: { you: 'Ana', contexts: [] }, read_news: { first: true, context: { name: 'Plan' } } };
  return { json: async () => ({ result: { content: [{ text: JSON.stringify(answers[tool] || {}) }] } }) };
};
`);
  const clean = { ...process.env, CLAUDE_PLUGIN_DATA: dir };
  for (const k of Object.keys(clean)) if (/^(AIM_|CLAUDE_PLUGIN_OPTION_)/.test(k)) delete clean[k];
  const r = spawnSync(process.execPath, ['--import', pathToFileURL(stub).href, path.join(hooks, file)], {
    env: { ...clean, ...env },
    input: JSON.stringify(input),
    encoding: 'utf8',
  });
  const requests = fs.existsSync(log) ? fs.readFileSync(log, 'utf8').trim().split('\n').filter(Boolean).map((l) => JSON.parse(l)) : [];
  return { status: r.status, out: r.stdout ? JSON.parse(r.stdout).hookSpecificOutput.additionalContext : '', requests };
}

test('session start: with only the token set, it asks the default server', () => {
  const r = runHook('aim-session-start.mjs', { CLAUDE_PLUGIN_OPTION_CONTEXT_TOKEN: 'secret' });
  assert.equal(r.status, 0);
  assert.equal(r.requests.length, 1);
  assert.equal(r.requests[0].url, DEFAULT);
  assert.equal(r.requests[0].auth, 'Bearer secret');
  assert.match(r.out, /connected to the AIM context server intentmodel\.org/);
  assert.doesNotMatch(r.out, /not connected/);
});

test('session start: a server that was set is used instead of the default', () => {
  const r = runHook('aim-session-start.mjs', { CLAUDE_PLUGIN_OPTION_CONTEXT_TOKEN: 'secret', CLAUDE_PLUGIN_OPTION_CONTEXT_SERVER: 'http://localhost:9/mcp' });
  assert.equal(r.requests[0].url, 'http://localhost:9/mcp');
});

test('session start: without a token it says it is not connected and asks nothing', () => {
  const r = runHook('aim-session-start.mjs', {});
  assert.match(r.out, /installed but not connected/);
  assert.ok(r.out.includes('https://intentmodel.org/registry/#yours'));
  assert.doesNotMatch(r.out, /own server|localhost/i);
  assert.equal(r.requests.length, 0);
});

test('live hook: with only the token set, it asks the default server', () => {
  const r = runHook('aim-live-hook.mjs', { CLAUDE_PLUGIN_OPTION_CONTEXT_TOKEN: 'secret', AIM_CONTEXT: 'plan' }, { session_id: 's1' });
  assert.equal(r.status, 0);
  assert.ok(r.requests.length >= 1);
  assert.equal(r.requests[0].url, DEFAULT);
  assert.equal(r.requests[0].auth, 'Bearer secret');
  assert.match(r.out, /AIM Context "Plan"/);
});

test('live hook: a server that was set is used instead of the default', () => {
  const r = runHook('aim-live-hook.mjs', { AIM_TOKEN: 't', AIM_URL: 'http://localhost:9/mcp', AIM_CONTEXT: 'plan' }, { session_id: 's1' });
  assert.equal(r.requests[0].url, 'http://localhost:9/mcp');
});

test('live hook: without a token it prints nothing and asks nothing', () => {
  const r = runHook('aim-live-hook.mjs', { AIM_CONTEXT: 'plan' }, { session_id: 's1' });
  assert.equal(r.out, '');
  assert.equal(r.requests.length, 0);
});
