// A real server on a fresh data folder, and agents that talk to it over MCP as any client would.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js';
import { startServer } from '../src/server.js';
import { run } from '../src/cli.js';

export async function freshServer({ maxFileMb = 1, dataDir = fs.mkdtempSync(path.join(os.tmpdir(), 'aim-context-server-test-')), specUrl = 'https://intentmodel.org/specification.md', specDir = null } = {}) {
  const started = await startServer({ dataDir, port: 0, host: '127.0.0.1', maxFileBytes: maxFileMb * 1024 * 1024, specUrl, specDir });
  const base = `http://127.0.0.1:${started.port}`;
  return {
    ...started,
    dataDir,
    base,
    cli: (...args) => admin(dataDir, args),
    stop: () => new Promise((resolve) => {
      started.server.close(resolve);
      started.server.closeAllConnections();
    }),
  };
}

// Run an admin command against a data folder and return what it printed.
export async function admin(dataDir, args) {
  const out = [];
  const write = process.stdout.write;
  process.stdout.write = (chunk) => {
    out.push(String(chunk));
    return true;
  };
  try {
    await run([...args, '--data', dataDir], {});
  } finally {
    process.stdout.write = write;
  }
  return out.join('');
}

export async function token(server, name, ...contexts) {
  const printed = await server.cli('token', 'add', '--name', name, ...contexts.flatMap((w) => ['--context', w]));
  return printed.trim().split('\n').pop();
}

export async function agent(server, secret) {
  const client = new Client({ name: 'test-agent', version: '1.0.0' });
  await client.connect(new StreamableHTTPClientTransport(new URL(`${server.base}/mcp`), { requestInit: { headers: { Authorization: `Bearer ${secret}` } } }));
  const call = async (name, args = {}) => {
    const r = await client.callTool({ name, arguments: args });
    return { ...JSON.parse(r.content[0].text), ...(r.isError ? { isError: true } : {}) };
  };
  return { client, call, instructions: client.getInstructions() };
}

export const ROOT = (title) => `---\naim: root\nkind: intent\n---\n\n# ${title}\n\n## Summary\n\nWhat we work on.\n`;
