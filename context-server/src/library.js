// The specification and the packages, which the server hands to an agent (protocol: "5.2").
//
// With INTENTMODEL_SPEC_DIR set they are read from that folder on every call. Otherwise they are fetched
// from the base of the specification's address, kept in memory for an hour and in the data folder for good,
// so that a restart or an outage still serves the last copy.

import fsp from 'node:fs/promises';
import path from 'node:path';
import { Refusal } from './paths.js';
import { writeJson } from './store.js';

const KEEP_MS = 60 * 60 * 1000; // a fetched copy is used this long before the source is asked again
const RETRY_MS = 60 * 1000; // after a failed fetch, a kept copy is used this long before the source is tried again
const TIMEOUT_MS = 10 * 1000;
const MAX_BYTES = 2 * 1024 * 1024;
const DOCUMENT = /^(reference|guides)\/[A-Za-z0-9._-]+\.md$/;
const PACKAGE = /^[a-z0-9][a-z0-9_-]{0,59}$/;
const PACKAGE_FILE = /^[A-Za-z0-9][A-Za-z0-9._-]*$/;

const SPECIFICATION_FILE = 'specification.md';
const INDEX_FILE = 'packages/index.json';

export function createLibrary({ specUrl, specDir = null, dataDir }) {
  const base = new URL('.', specUrl).href.replace(/\/$/, '');
  const addressOf = (rel) => (rel === SPECIFICATION_FILE ? specUrl : `${base}/${rel}`);
  const keptDir = path.join(dataDir, 'library');
  const memory = new Map(); // rel -> { text, asOf, at, retryAt }

  const notAvailable = (rel) =>
    new Refusal('not_available', specDir
      ? `This server's specification folder has no ${rel}, and it holds no earlier copy. Tell the server's admin.`
      : `This server cannot reach ${addressOf(rel)} and holds no earlier copy of it. Try again later, or tell the server's admin.`);

  async function fromFolder(rel) {
    const file = path.join(specDir, rel);
    try {
      const [text, stat] = await Promise.all([fsp.readFile(file, 'utf8'), fsp.stat(file)]);
      return { text, asOf: stat.mtime.toISOString() };
    } catch (err) {
      if (err.code === 'ENOENT') return null;
      throw notAvailable(rel);
    }
  }

  async function fromSource(rel) {
    const res = await fetch(addressOf(rel), { signal: AbortSignal.timeout(TIMEOUT_MS), headers: { Accept: 'text/plain, text/markdown, application/json, */*' } });
    if (res.status === 404) {
      await res.body?.cancel();
      return null;
    }
    if (!res.ok) {
      await res.body?.cancel();
      throw new Error(`HTTP ${res.status}`);
    }
    if (Number(res.headers.get('content-length')) > MAX_BYTES) {
      await res.body?.cancel();
      throw new Error('too large');
    }
    const chunks = [];
    let size = 0;
    for await (const chunk of res.body) {
      size += chunk.length;
      if (size > MAX_BYTES) throw new Error('too large');
      chunks.push(chunk);
    }
    return { text: Buffer.concat(chunks).toString('utf8'), asOf: new Date().toISOString() };
  }

  async function fromKept(rel) {
    try {
      const kept = JSON.parse(await fsp.readFile(path.join(keptDir, `${rel}.json`), 'utf8'));
      return typeof kept.text === 'string' && !Number.isNaN(Date.parse(kept.asOf)) ? { text: kept.text, asOf: kept.asOf } : null;
    } catch {
      return null;
    }
  }

  // One file as { text, asOf }, or null when the source says there is no such file.
  async function get(rel) {
    if (specDir) return fromFolder(rel);
    const held = memory.get(rel);
    const nowMs = Date.now();
    if (held && (nowMs < held.at + KEEP_MS || nowMs < held.retryAt)) return held;
    try {
      const got = await fromSource(rel);
      if (!got) return null;
      const entry = { ...got, at: nowMs, retryAt: 0 };
      memory.set(rel, entry);
      await writeJson(path.join(keptDir, `${rel}.json`), { asOf: got.asOf, text: got.text }).catch((err) => console.error('[library]', err));
      return entry;
    } catch {
      const kept = held || (await fromKept(rel));
      if (!kept) throw notAvailable(rel);
      const entry = { text: kept.text, asOf: kept.asOf, at: 0, retryAt: nowMs + RETRY_MS };
      memory.set(rel, entry);
      return entry;
    }
  }

  const view = ({ text, asOf }) => ({ asOf, text });

  async function index() {
    const got = await get(INDEX_FILE);
    let parsed;
    try {
      parsed = JSON.parse(got?.text);
    } catch {
      parsed = null;
    }
    if (!parsed || !Array.isArray(parsed.packages)) throw notAvailable(INDEX_FILE);
    return { asOf: got.asOf, aim_version: parsed.aim_version, packages: parsed.packages };
  }

  return {
    async readSpecification(document) {
      if (document === undefined || document === null) {
        const got = await get(SPECIFICATION_FILE);
        if (!got) throw notAvailable(SPECIFICATION_FILE);
        return { specification: specUrl, ...view(got) };
      }
      if (typeof document !== 'string' || !DOCUMENT.test(document)) {
        throw new Refusal('bad_document', `${JSON.stringify(document)} is not a document of the specification. Give the path the specification names, such as reference/values-and-checks.md or guides/modelling.md.`);
      }
      const got = await get(document);
      if (!got) throw new Refusal('no_such_document', `The specification has no document ${document}. Read the specification to see which documents it names.`);
      return { specification: specUrl, document, address: addressOf(document), ...view(got) };
    },

    async listPackages() {
      const { asOf, aim_version, packages } = await index();
      const listed = packages.map((p) => ({ ...p, address: addressOf(`packages/${p?.file}`) }));
      return { address: addressOf(INDEX_FILE), asOf, aim_version, packages: listed };
    },

    async readPackage(name) {
      const unknown = () => new Refusal('no_such_package', `There is no package ${JSON.stringify(name ?? null)}. list_packages names the packages.`);
      if (typeof name !== 'string' || !PACKAGE.test(name)) throw unknown();
      const entry = (await index()).packages.find((p) => p?.aim === name);
      if (!entry || typeof entry.file !== 'string' || !PACKAGE_FILE.test(entry.file)) throw unknown();
      const rel = `packages/${entry.file}`;
      const got = await get(rel);
      if (!got) throw unknown();
      return { name, version: entry.version, address: addressOf(rel), ...view(got) };
    },
  };
}
