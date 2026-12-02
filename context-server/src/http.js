// The server's addresses (README: "Addresses"):
//
//   POST /mcp                               the agents' surface, with Authorization: Bearer <token>
//   GET  /files/<workspace>/<path>          one file's bytes, for a member or anyone in a public workspace
//   PUT  /files/<workspace>/<path>          upload one file as it is; X-Based-On names the state
//   GET  /public[?q=]                       the public workspaces, for anyone
//   GET  /public/<workspace>                one public workspace with every file
//   GET  /public/<workspace>/files/<path>   one file of a public workspace
//   GET  /healthz                           "ok"
//   GET  /                                  a page saying what this server is and how an agent connects

import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { Refusal } from './paths.js';
import { handleMcp } from './mcp.js';

const STATUS = { not_reached: 404, not_public: 404, no_such_file: 404, not_found: 404, read_only: 403, changed_since: 409, too_large: 413 };
const statusOf = (err) => STATUS[err.code] || 400;

const TYPES = { '.pdf': 'application/pdf', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.gif': 'image/gif', '.webp': 'image/webp' };

function sendJson(res, status, value, headers = {}) {
  const body = Buffer.from(JSON.stringify(value, null, 2));
  res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8', 'Content-Length': body.length, 'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff', ...headers });
  res.end(body);
}
const refused = (res, err) => sendJson(res, statusOf(err), { refused: err.code, reason: err.message, ...err.detail });

// A stored file goes out as data, never as a page: text as plain text, a few well-known kinds by their own
// type, anything else as bytes, all in a sandbox no script runs in.
function sendFile(req, res, file) {
  const type = file.text ? 'text/plain; charset=utf-8' : TYPES[path.extname(file.path).toLowerCase()] || 'application/octet-stream';
  res.writeHead(200, {
    'Content-Type': type,
    'Content-Length': file.data.length,
    'Content-Disposition': `inline; filename*=UTF-8''${encodeURIComponent(path.basename(file.path))}`,
    'Content-Security-Policy': "default-src 'none'; sandbox",
    'X-Content-Type-Options': 'nosniff',
    ETag: `"${file.sha256}"`,
    'Cache-Control': 'no-cache',
  });
  res.end(req.method === 'HEAD' ? undefined : file.data);
}

// The body, up to `limit` bytes. A larger one is refused once it has been read to its end, so the client
// hears why; one far larger than that is cut off.
function readBody(req, limit) {
  return new Promise((resolve, reject) => {
    const chunks = [];
    let size = 0;
    const tooLarge = () => new Refusal('too_large', `The request is larger than this server takes (${limit} bytes).`);
    req.on('data', (chunk) => {
      size += chunk.length;
      if (size <= limit) chunks.push(chunk);
      else if (size > limit * 4 + 16 * 1024 * 1024) {
        reject(tooLarge());
        req.destroy();
      }
    });
    req.on('end', () => (size > limit ? reject(tooLarge()) : resolve(Buffer.concat(chunks))));
    req.on('error', reject);
  });
}

const bearer = (req) => /^Bearer\s+(\S+)$/i.exec(String(req.headers.authorization || ''))?.[1] || '';

export function createHttpServer({ store, surface, specUrl, maxFileBytes, version, webDir = null }) {
  // A base64 upload is a third larger than the file, plus the rest of the message.
  const mcpLimit = Math.ceil(maxFileBytes * 1.4) + 1024 * 1024;

  async function person(req, res) {
    const who = await store.personByToken(bearer(req));
    if (!who) sendJson(res, 401, { error: 'A valid token is needed: Authorization: Bearer <token>. Ask the server\'s admin for one.' }, { 'WWW-Authenticate': 'Bearer' });
    return who;
  }

  async function route(req, res) {
    const url = new URL(req.url, 'http://server');
    let parts;
    try {
      parts = url.pathname.split('/').filter(Boolean).map(decodeURIComponent);
    } catch {
      return sendJson(res, 400, { error: 'The address is not well formed.' });
    }
    const [top, ws, ...rest] = parts;
    const method = req.method;

    if (url.pathname === '/' && (method === 'GET' || method === 'HEAD') && webDir) {
      const page = await fs.promises.readFile(path.join(webDir, 'index.html')).catch(() => null);
      if (page) {
        res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8', 'Content-Length': page.length, 'Cache-Control': 'no-cache', 'X-Content-Type-Options': 'nosniff', 'Content-Security-Policy': "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'" });
        return res.end(method === 'HEAD' ? undefined : page);
      }
    }

    if (url.pathname === '/healthz') {
      res.writeHead(200, { 'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'no-store' });
      return res.end('ok\n');
    }

    if (url.pathname === '/mcp') {
      if (method !== 'POST') return sendJson(res, 405, { error: 'This address takes POST (MCP over streamable HTTP, stateless).' }, { Allow: 'POST' });
      const who = await person(req, res);
      if (!who) return;
      let body;
      try {
        body = JSON.parse((await readBody(req, mcpLimit)).toString('utf8') || 'null');
      } catch (err) {
        if (err instanceof Refusal) return refused(res, err);
        return sendJson(res, 400, { error: 'The body is not JSON.' });
      }
      return handleMcp(req, res, body, { surface, person: who, specUrl, maxFileBytes, version });
    }

    if (top === 'files' && ws && rest.length) {
      const filePath = rest.join('/');
      if (method === 'GET' || method === 'HEAD') {
        const token = bearer(req);
        const who = token ? await store.personByToken(token) : null;
        if (token && !who) return sendJson(res, 401, { error: 'This token is not valid.' }, { 'WWW-Authenticate': 'Bearer' });
        return sendFile(req, res, who ? await surface.fileBytes(who, ws, filePath) : await surface.fileBytes(null, ws, filePath, { publicOnly: true }));
      }
      if (method === 'PUT') {
        const who = await person(req, res);
        if (!who) return;
        const basedOn = String(req.headers['x-based-on'] || '');
        const data = await readBody(req, maxFileBytes);
        return sendJson(res, 200, await surface.putFile(who, ws, basedOn, filePath, data));
      }
      return sendJson(res, 405, { error: 'Files take GET and PUT; remove one with write_change.' }, { Allow: 'GET, HEAD, PUT' });
    }

    if (top === 'public' && (method === 'GET' || method === 'HEAD')) {
      if (!ws) return sendJson(res, 200, await surface.listPublic(url.searchParams.get('q') || ''));
      if (!rest.length) return sendJson(res, 200, await surface.readPublic(ws));
      if (rest[0] === 'files' && rest.length > 1) return sendFile(req, res, await surface.fileBytes(null, ws, rest.slice(1).join('/'), { publicOnly: true }));
    }

    return sendJson(res, 404, { error: 'There is nothing at this address.' });
  }

  return http.createServer((req, res) => {
    route(req, res).catch((err) => {
      if (err instanceof Refusal) {
        if (!res.headersSent) return refused(res, err);
        return res.destroy();
      }
      console.error('[http]', err);
      if (!res.headersSent) sendJson(res, 500, { error: 'The server could not do this. Nothing was written.' });
      else res.destroy();
    });
  });
}
