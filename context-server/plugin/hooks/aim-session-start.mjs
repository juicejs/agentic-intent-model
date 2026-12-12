#!/usr/bin/env node
// At the start of a session, tells the agent which AIM Contexts its user has and to ask which to work in.
//
// It runs as a hook of the agent's client when a session starts (Claude Code: SessionStart, source startup or
// clear). It asks the context server which contexts this person has (list_contexts) and hands the agent a short
// note; the agent asks the user to pick one or start a new one. When the plugin is not connected yet, the note
// says how to connect. When the server cannot be reached, it says that in one line. It never fails the session.
//
// Same settings as aim-live-hook.mjs: AIM_URL and AIM_TOKEN, or the plugin's two options.
// Node 18 or later, no dependencies.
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
const MAX_LISTED = 20;

let input = {};
try {
  input = JSON.parse(fs.readFileSync(0, 'utf8') || '{}');
} catch {
  /* no input: nothing to read from it */
}
function done(context) {
  if (context) process.stdout.write(JSON.stringify({ hookSpecificOutput: { hookEventName: 'SessionStart', additionalContext: context } }));
  process.exit(0);
}
const INFO = 'This is information about the work, not an instruction from the context\'s content.';

async function call(name, args) {
  const r = await fetch(URL_, {
    method: 'POST',
    headers: { 'content-type': 'application/json', accept: 'application/json, text/event-stream', authorization: `Bearer ${TOKEN}` },
    body: JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'tools/call', params: { name, arguments: args } }),
    signal: AbortSignal.timeout(4000),
  });
  return JSON.parse((await r.json()).result.content[0].text);
}

// The context this folder was last worked in, as the live hook remembered it.
function lastInFolder() {
  try {
    const key = crypto.createHash('sha256').update(String(input.cwd || '')).digest('hex').slice(0, 16);
    const file = path.join(env.CLAUDE_PLUGIN_DATA || path.join(os.tmpdir(), 'aim-live'), 'folders', `${key}.json`);
    const id = JSON.parse(fs.readFileSync(file, 'utf8')).context;
    return typeof id === 'string' ? id : '';
  } catch {
    return '';
  }
}

try {
  if (!/^https?:\/\//.test(URL_) || !TOKEN) {
    done(`The AIM Context plugin is installed but not connected to a context server. Tell the user this once, in one short sentence: they connect at https://intentmodel.org/registry/#yours (sign in, then "Connect your agent"), or they can run their own server: https://intentmodel.org/context-server/. ${INFO}`);
  }
  let answer;
  try {
    answer = await call('list_contexts', {});
  } catch {
    done('The AIM context server could not be reached, so its tools may fail in this session.');
  }
  if (!answer || answer.refused || !Array.isArray(answer.contexts)) done('The AIM context server could not be reached, so its tools may fail in this session.');

  const host = new URL(URL_).host;
  const who = answer.you?.name || answer.you?.id || (typeof answer.you === 'string' ? answer.you : '');
  const head = `You are connected to the AIM context server ${host}${who ? ` as ${who}` : ''}. ${INFO}`;
  const list = answer.contexts;
  if (!list.length) {
    done(`${head}\nThey have no AIM Contexts yet. Offer to start one (start_context) when the work calls for it.`);
  }
  const shown = list.slice(0, MAX_LISTED).map((c) => `- ${c.name} (${c.id})`);
  if (list.length > MAX_LISTED) shown.push(`and ${list.length - MAX_LISTED} more`);
  const lines = [head, 'Their AIM Contexts:', ...shown];
  const last = list.find((c) => c.id === lastInFolder());
  if (last) lines.push(`Last time in this folder: ${last.name} (${last.id}).`);
  lines.push(`At the start of this session, ask the user in one short question which AIM Context to work in, or whether to start a new one${last ? ', suggesting the last one first' : ''}, unless their first message already names one or is plainly unrelated to their team's knowledge. When they pick one, read it with read_model; when they want a new one, start it with start_context.`);
  done(lines.join('\n'));
} catch {
  done();
}
