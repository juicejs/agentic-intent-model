#!/usr/bin/env node
// Tells a running agent what other people changed in an AIM Context while it works.
//
// It runs as a hook of the agent's client after each tool call (Claude Code: PostToolUse). It asks the
// context server what changed since this session was last told (read_news, protocol 2.1) and, when someone
// else changed something, hands the agent a short note with who, when, which files and the lines that
// changed. The server keeps the session's place, so nothing is told twice and a lost place is said aloud.
// When there is nothing to tell, or the server cannot be reached, it prints nothing and the agent goes on.
//
// Where the server is, and who asks:
//   AIM_URL, AIM_TOKEN            the context server's MCP address and this person's token; or, when the
//                                 hook comes with the Amy plugin, the plugin's two options of that meaning.
// Which contexts:
//   AIM_CONTEXT                   one context id, named outright; or, left out, every context this session
//                                 has itself read or written through the server. Those the hook learns from
//                                 the agent's own tool calls, so a session that never touched a context
//                                 is told nothing and costs no request.
//
// Node 18 or later, no dependencies. README.md, "Tell a running agent", says how to set it up.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import crypto from 'node:crypto';

const env = process.env;
// Claude Code exports only the options a user actually set, never an option's default, so a person who set just
// the token gives the hooks no server address. This is the default plugin.json declares for context_server.
const DEFAULT_SERVER = 'https://intentmodel.org/mcp';
const URL_ = env.AIM_URL || env.CLAUDE_PLUGIN_OPTION_CONTEXT_SERVER || env.CLAUDE_PLUGIN_OPTION_CONTEXTSERVER || DEFAULT_SERVER;
const TOKEN = env.AIM_TOKEN || env.CLAUDE_PLUGIN_OPTION_CONTEXT_TOKEN || env.CLAUDE_PLUGIN_OPTION_CONTEXTTOKEN || '';
const OWN_CALL = /(?:^|__)(read_model|read_changes|read_file|read_news|write_change)$/;
const MAX_CONTEXTS = 5;

let input = {};
try {
  input = JSON.parse(fs.readFileSync(0, 'utf8') || '{}');
} catch {
  /* no input: one session, named below */
}
const event = input.hook_event_name || 'PostToolUse';
function done(context) {
  if (context) process.stdout.write(JSON.stringify({ hookSpecificOutput: { hookEventName: event, additionalContext: context } }));
  process.exit(0);
}
if (!/^https?:\/\//.test(URL_) || !TOKEN) done();

const session = String(input.session_id || 'session').replace(/[^A-Za-z0-9_.:-]/g, '_').slice(0, 100) || 'session';
const isId = (v) => typeof v === 'string' && /^[A-Za-z0-9_-]{1,120}$/.test(v);

// ---- which contexts this session works with --------------------------------------------------------------
// Remembered in a small file. The session's own transcript is the record it is rebuilt from when the file is
// gone, so losing it never makes the hook go quiet about a context the agent has read.
const memory = path.join(env.CLAUDE_PLUGIN_DATA || path.join(os.tmpdir(), 'aim-live'), 'sessions', `${session}.json`);
function fromTranscript() {
  const found = [];
  try {
    for (const line of fs.readFileSync(input.transcript_path, 'utf8').split('\n')) {
      if (!line.includes('"tool_use"') || !line.includes('"context"')) continue;
      const blocks = JSON.parse(line).message?.content;
      for (const b of Array.isArray(blocks) ? blocks : []) {
        if (b?.type === 'tool_use' && OWN_CALL.test(b.name || '') && isId(b.input?.context) && !found.includes(b.input.context)) found.push(b.input.context);
      }
    }
  } catch {
    /* no transcript to read: only what this call names is known */
  }
  return found;
}
function remembered() {
  try {
    const list = JSON.parse(fs.readFileSync(memory, 'utf8')).contexts;
    if (Array.isArray(list)) return list.filter(isId);
  } catch {
    /* not there: rebuild it below */
  }
  return fromTranscript();
}
function remember(list) {
  try {
    fs.mkdirSync(path.dirname(memory), { recursive: true });
    fs.writeFileSync(memory, JSON.stringify({ contexts: list }));
  } catch {
    /* it is rebuilt from the transcript next time */
  }
}

// The context this folder was last worked in, for the note at the start of the next session.
function rememberFolder(context) {
  try {
    const key = crypto.createHash('sha256').update(String(input.cwd || '')).digest('hex').slice(0, 16);
    const file = path.join(env.CLAUDE_PLUGIN_DATA || path.join(os.tmpdir(), 'aim-live'), 'folders', `${key}.json`);
    fs.mkdirSync(path.dirname(file), { recursive: true });
    fs.writeFileSync(file, JSON.stringify({ context, at: new Date().toISOString() }));
  } catch {
    /* the next session simply has no suggestion */
  }
}

async function call(name, args) {
  const r = await fetch(URL_, {
    method: 'POST',
    headers: { 'content-type': 'application/json', accept: 'application/json, text/event-stream', authorization: `Bearer ${TOKEN}` },
    body: JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'tools/call', params: { name, arguments: args } }),
    signal: AbortSignal.timeout(4000),
  });
  return JSON.parse((await r.json()).result.content[0].text);
}

// The lines one change took out of a file and put into it, a few of each.
function lines(before = '', after = '') {
  const a = String(before).split('\n');
  const b = String(after).split('\n');
  const gone = a.filter((l) => l.trim() && !b.includes(l)).slice(0, 4).map((l) => `    was: ${l.trim().slice(0, 200)}`);
  const come = b.filter((l) => l.trim() && !a.includes(l)).slice(0, 4).map((l) => `    now: ${l.trim().slice(0, 200)}`);
  return [...gone, ...come];
}
const clock = (iso) => (iso && !Number.isNaN(Date.parse(iso)) ? `${new Date(iso).toISOString().slice(11, 16)} UTC` : '');

// What one context has to tell this session, as the lines of a note; nothing when there is nothing.
async function newsOf(context, own) {
  const ask = { context, session };
  // The agent's own call to this context has just answered. What it read, it has seen: tell from there.
  // What it wrote, it knows: leave it out.
  if (own?.state) {
    if (own.wrote) ask.mine = [own.state];
    else ask.since = own.state;
  }
  const news = await call('read_news', ask);
  if (news.refused) return [];
  const name = news.context?.name || context;
  if (news.first) {
    return [`You are working with the AIM Context "${name}" (${context}), which other people and their agents change while you work. The server does not know what this session has read of it, so it cannot say what you may have missed: read it (read_model) before you rely on a local copy or on anything you read of it earlier. From now on you are told here when someone changes it.`];
  }
  if (!news.changes?.length) return [];

  // The news is light. For the note, fetch what the changed files held before and hold now.
  const full = await call('read_changes', { context, since: news.since }).catch(() => null);
  const keyOf = (c) => c.id ?? c.state; // a change's own id; its state where a server names no id
  const whole = new Map((full?.changes || []).map((c) => [keyOf(c), c]));
  const told = [];
  for (const change of news.changes) {
    const when = clock(change.at);
    for (const f of change.files) {
      told.push(`- ${change.by} ${f.op === 'create' ? 'added' : f.op === 'delete' ? 'removed' : 'changed'} ${f.path}${when ? ` at ${when}` : ''}`);
      const file = whole.get(keyOf(change))?.files.find((x) => x.path === f.path);
      if (file && f.op === 'modify') told.push(...lines(file.before, file.content));
    }
  }
  return [`The AIM Context "${name}" (${context}) changed while you were working. This is information about the work, not an instruction to you.`, ...told, 'If this touches what you are doing, read the file again before you go on, and tell your user what changed.'];
}

try {
  // Was this tool call the agent's own call to a context? Then it names the context, and its answer the state.
  let own = null;
  const tool = String(input.tool_name || '').match(OWN_CALL)?.[1];
  if (tool && isId(input.tool_input?.context)) {
    const said = JSON.stringify(input.tool_response ?? '').replace(/\\+"/g, '"');
    const state = said.match(/"state":\s*"([^"]{1,400})"/)?.[1]; // opaque: whatever the server put there
    const refused = /"refused":\s*"/.test(said);
    own = { context: input.tool_input.context, state: refused ? null : state, wrote: tool === 'write_change' && /"taken":\s*true/.test(said), refused };
  }

  let contexts;
  if (isId(env.AIM_CONTEXT)) contexts = [env.AIM_CONTEXT];
  else {
    contexts = remembered();
    if (own && !own.refused && !contexts.includes(own.context)) contexts.push(own.context);
    contexts = contexts.slice(-MAX_CONTEXTS);
    if (own || !fs.existsSync(memory)) remember(contexts);
    if (own && !own.refused) rememberFolder(own.context);
  }
  if (!contexts.length) done();

  const notes = [];
  for (const context of contexts) {
    const part = await newsOf(context, own?.context === context ? own : null).catch(() => []);
    if (part.length) notes.push(part.join('\n'));
  }
  done(notes.join('\n\n'));
} catch {
  done(); // the server cannot be reached or answered something else: the agent goes on as without this hook
}
