#!/usr/bin/env node
// The admin's commands (README: "People and contexts"). They change the data folder's files; a running
// server reads them again on its next request.
//
//   aim-context-server context add <name>                     start a context; prints its id
//   aim-context-server context list
//   aim-context-server context public <id> on|off             public: anyone may read it, agents included
//   aim-context-server token add --name <name> [--context <id>]...   a person and their token, shown once
//   aim-context-server token list
//   aim-context-server token grant <name> <context>           let a person into a context
//   aim-context-server token revoke <name> <context>
//   aim-context-server token end <name>                         the token stops working at once
//
// The data folder is INTENTMODEL_DATA, or --data <dir>, or ./data.

import crypto from 'node:crypto';
import { Store, sha256 } from './store.js';
import { Refusal } from './paths.js';

const say = (line = '') => process.stdout.write(`${line}\n`);
const fail = (message) => {
  process.stderr.write(`${message}\n`);
  process.exit(1);
};

function parse(argv) {
  const words = [];
  const flags = { context: [] };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--data' || a === '--name' || a === '--context') {
      const value = argv[++i];
      if (value === undefined) fail(`${a} needs a value.`);
      if (a === '--context') flags.context.push(value);
      else flags[a.slice(2)] = value;
    } else if (a.startsWith('--')) fail(`Unknown option ${a}.`);
    else words.push(a);
  }
  return { words, flags };
}

export const newToken = () => `im_${crypto.randomBytes(32).toString('base64url')}`;

const USAGE = `Usage:
  aim-context-server context add <name>
  aim-context-server context list
  aim-context-server context public <id> on|off
  aim-context-server token add --name <name> [--context <id>]...
  aim-context-server token list
  aim-context-server token grant <name> <context>
  aim-context-server token revoke <name> <context>
  aim-context-server token end <name>
Options: --data <dir> (default: $INTENTMODEL_DATA or ./data)`;

export async function run(argv, env = process.env) {
  const { words, flags } = parse(argv);
  const store = await new Store(flags.data || env.INTENTMODEL_DATA || './data').init();
  const [what, verb, ...args] = words;
  const people = async () => [...(await store.people())];
  const live = (list, name) => list.find((p) => !p.endedAt && p.name.toLowerCase() === String(name || '').toLowerCase());
  const known = async (id) => {
    if (!(await store.meta(id))) fail(`There is no context ${JSON.stringify(id)}. aim-context-server context list names them.`);
  };

  if (what === 'context' && verb === 'add') {
    const name = args.join(' ');
    if (!name.trim()) fail('Give the context a name: aim-context-server context add "Launch plan"');
    const id = await store.createContext({ name });
    return say(id);
  }
  if (what === 'context' && verb === 'list') {
    const list = await people();
    for (const id of await store.contextIds()) {
      const meta = await store.meta(id);
      const who = list.filter((p) => !p.endedAt && (p.contexts || []).includes(id)).map((p) => p.name);
      const owner = list.find((p) => p.id === meta.owner)?.name;
      say(`${id}\t${meta.name}\t${meta.public ? 'public' : 'private'}\t${[owner ? `${owner} (owner)` : null, ...who].filter(Boolean).join(', ') || '-'}`);
    }
    return;
  }
  if (what === 'context' && verb === 'public') {
    const [id, onOff] = args;
    if (!['on', 'off'].includes(onOff)) fail('aim-context-server context public <id> on|off');
    await known(id);
    const meta = await store.setPublic(id, onOff === 'on');
    return say(`${id} is ${meta.public ? 'public: anyone may read every file in it, and any agent may read it; only its own people write to it' : 'private: only its people reach it'}.`);
  }
  if (what === 'token' && verb === 'add') {
    const name = String(flags.name || '').trim();
    if (!name) fail('aim-context-server token add --name <name> [--context <id>]...');
    const list = await people();
    if (live(list, name)) fail(`${name} already has a token. End it first (aim-context-server token end "${name}"), or use another name.`);
    for (const id of flags.context) await known(id);
    const token = newToken();
    list.push({ id: `p_${crypto.randomBytes(8).toString('hex')}`, name, tokenHash: sha256(token), prefix: token.slice(0, 10), contexts: [...new Set(flags.context)], createdAt: new Date().toISOString(), endedAt: null });
    await store.savePeople(list);
    say(`Token for ${name} (shown once; keep it where their agent keeps its settings):`);
    say(token);
    return;
  }
  if (what === 'token' && verb === 'list') {
    for (const p of await people()) say(`${p.name}\t${p.prefix}…\t${p.endedAt ? `ended ${p.endedAt}` : 'active'}\t${(p.contexts || []).join(', ') || '-'}`);
    return;
  }
  if (what === 'token' && (verb === 'grant' || verb === 'revoke')) {
    const [name, id] = args;
    if (!name || !id) fail(`aim-context-server token ${verb} <name> <context>`);
    const list = await people();
    const p = live(list, name);
    if (!p) fail(`Nobody called ${JSON.stringify(name)} has a token.`);
    await known(id);
    const set = new Set(p.contexts || []);
    if (verb === 'grant') set.add(id);
    else set.delete(id);
    p.contexts = [...set];
    await store.savePeople(list);
    return say(`${p.name} ${verb === 'grant' ? 'reaches' : 'no longer reaches'} ${id}.`);
  }
  if (what === 'token' && verb === 'end') {
    const list = await people();
    const p = live(list, args.join(' '));
    if (!p) fail(`Nobody called ${JSON.stringify(args.join(' '))} has a token.`);
    p.endedAt = new Date().toISOString();
    await store.savePeople(list);
    return say(`${p.name}'s token no longer works.`);
  }
  say(USAGE);
  if (what) process.exitCode = 1;
}

if (process.argv[1] && (process.argv[1].endsWith('/cli.js') || process.argv[1].endsWith('/aim-context-server'))) {
  run(process.argv.slice(2)).catch((err) => fail(err instanceof Refusal ? err.message : String(err?.stack || err)));
}
