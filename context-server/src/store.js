// The data folder. Plain files that anyone can read, and back up by copying the folder:
//
//   people.json                      who may connect: each person's name, the SHA-256 of their token,
//                                    and the workspaces they reach. Written by the admin commands.
//   workspaces/<id>/workspace.json   the workspace's name, its owner, and whether it is public.
//   workspaces/<id>/changes.jsonl    every change, one line each, in order: its number, when, by whom,
//                                    and each file's path, what it became and what it was before.
//   workspaces/<id>/objects/<hash>   every version of every file, named by its SHA-256, never changed.
//   workspaces/<id>/files/…          the files as they stand now, byte for byte as written: a mirror to
//                                    read, copy or put under git, rebuilt from the log when it differs.
//
// The log is the record. A change is in once its line is written whole, and the mirror follows it. One
// server process owns a data folder; the admin commands may run beside it.

import fsp from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import { Refusal } from './paths.js';

export const sha256 = (data) => crypto.createHash('sha256').update(data).digest('hex');
const now = () => new Date().toISOString();

async function writeDurably(file, data) {
  await fsp.mkdir(path.dirname(file), { recursive: true });
  const tmp = `${file}.${process.pid}.${crypto.randomBytes(4).toString('hex')}.tmp`;
  const handle = await fsp.open(tmp, 'w');
  try {
    await handle.writeFile(data);
    await handle.sync();
  } finally {
    await handle.close();
  }
  await fsp.rename(tmp, file);
}
export const writeJson = (file, value) => writeDurably(file, `${JSON.stringify(value, null, 2)}\n`);

async function readJson(file, fallback) {
  try {
    return JSON.parse(await fsp.readFile(file, 'utf8'));
  } catch (err) {
    if (err.code === 'ENOENT') return fallback;
    throw err;
  }
}

async function appendLine(file, line) {
  const handle = await fsp.open(file, 'a');
  try {
    await handle.write(`${line}\n`);
    await handle.sync();
  } finally {
    await handle.close();
  }
}

const stamp = async (file) => {
  const stat = await fsp.stat(file).catch(() => null);
  return stat ? `${stat.mtimeMs}:${stat.size}` : 'none';
};

// Text is what is valid UTF-8 and holds no NUL; everything else is kept and served as bytes.
const utf8 = new TextDecoder('utf-8', { fatal: true });
export function isText(buffer) {
  if (buffer.includes(0)) return false;
  try {
    utf8.decode(buffer);
    return true;
  } catch {
    return false;
  }
}

const WORKSPACE_ID = /^[a-z0-9][a-z0-9-]{0,59}$/;
export const isWorkspaceId = (id) => typeof id === 'string' && WORKSPACE_ID.test(id);
export function slugOf(name) {
  const slug = String(name || '')
    .normalize('NFKD')
    .replace(/[̀-ͯ]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 40)
    .replace(/-+$/, '');
  return slug || 'workspace';
}

// A state names how far a workspace's log reached: the number of its last change, "0" before any.
export function checkState(value, latest, what = 'basedOn') {
  const text = typeof value === 'number' ? String(value) : typeof value === 'string' ? value.trim() : '';
  if (!/^\d{1,15}$/.test(text) || Number(text) > latest) {
    throw new Refusal('bad_state', `${what} must be a state this workspace has had, as a read_model, read_changes or write_change answer names it; ${JSON.stringify(value ?? null)} is not one.`);
  }
  return Number(text);
}

// One after the other: a workspace takes one change at a time.
function serial() {
  let last = Promise.resolve();
  return (work) => {
    const run = last.then(work, work);
    last = run.catch(() => {});
    return run;
  };
}

class Workspace {
  constructor(store, id) {
    this.store = store;
    this.id = id;
    this.dir = path.join(store.workspacesDir, id);
    this.logFile = path.join(this.dir, 'changes.jsonl');
    this.entries = [];
    this.index = new Map(); // path -> { sha256, size, text }
    this.meta = null;
    this.metaStamp = null;
    this.queue = serial();
  }

  get seq() {
    return this.entries.length ? this.entries[this.entries.length - 1].seq : 0;
  }

  async freshMeta() {
    const file = path.join(this.dir, 'workspace.json');
    const at = await stamp(file);
    if (at !== this.metaStamp) {
      this.meta = await readJson(file, null);
      this.metaStamp = at;
    }
    return this.meta;
  }

  apply(entry) {
    this.entries.push(entry);
    for (const f of entry.files) {
      if (f.op === 'delete') this.index.delete(f.path);
      else this.index.set(f.path, { sha256: f.sha256, size: f.size, text: f.text });
    }
  }

  async load() {
    await this.freshMeta();
    let text = '';
    try {
      text = await fsp.readFile(this.logFile, 'utf8');
    } catch (err) {
      if (err.code !== 'ENOENT') throw err;
    }
    // A line cut short by a crash was never a change: it is dropped, and everything before it stands.
    const end = text.lastIndexOf('\n') + 1;
    if (end < text.length) {
      console.warn(`[store] ${this.id}: dropping an unfinished last line of changes.jsonl`);
      await fsp.truncate(this.logFile, Buffer.byteLength(text.slice(0, end)));
      text = text.slice(0, end);
    }
    for (const line of text.split('\n')) if (line.trim()) this.apply(JSON.parse(line));
    await this.mirror(null);
    return this;
  }

  objectFile(hash) {
    return path.join(this.dir, 'objects', hash);
  }
  async putObject(hash, data) {
    const file = this.objectFile(hash);
    if (await fsp.stat(file).catch(() => null)) return;
    await writeDurably(file, data);
  }
  readObject(hash) {
    return fsp.readFile(this.objectFile(hash));
  }

  // Bring the mirror in line with the log: the given paths, or every path the log names.
  async mirror(paths) {
    const all = paths || [...new Set(this.entries.flatMap((e) => e.files.map((f) => f.path)))];
    for (const p of all) {
      const target = path.join(this.dir, 'files', ...p.split('/'));
      const want = this.index.get(p);
      if (!want) {
        await fsp.rm(target, { force: true });
        await this.prune(path.dirname(target));
        continue;
      }
      const have = await fsp.readFile(target).catch(() => null);
      if (have && sha256(have) === want.sha256) continue;
      await writeDurably(target, await this.readObject(want.sha256));
    }
  }
  async prune(dir) {
    const top = path.join(this.dir, 'files');
    while (dir.startsWith(top) && dir !== top) {
      const left = await fsp.readdir(dir).catch(() => null);
      if (!left || left.length) return;
      await fsp.rmdir(dir).catch(() => {});
      dir = path.dirname(dir);
    }
  }

  // One change, whole or not at all. `wanted`: [{ path, remove } | { path, data: Buffer }], checked.
  write({ person, basedOn, wanted }) {
    return this.queue(async () => {
      const base = checkState(basedOn, this.seq);
      const touched = new Set(wanted.map((w) => w.path));
      const changed = [];
      for (const entry of this.entries) {
        if (entry.seq <= base) continue;
        for (const f of entry.files) if (touched.has(f.path)) changed.push({ path: f.path, op: f.op, state: String(entry.seq), at: entry.at, by: entry.by.name });
      }
      if (changed.length) {
        const first = changed[0];
        throw new Refusal(
          'changed_since',
          `${changed.length === 1 ? `${first.path} was` : `${changed.length} of your files were`} changed since the state you based this write on, first by ${first.by} at ${first.at}. Nothing was written and nothing is merged: read_changes since your state, redo your change on what is there now, and write again based on the new state.`,
          { changed },
        );
      }
      const byLower = new Map([...this.index.keys()].map((p) => [p.toLowerCase(), p]));
      const files = [];
      for (const w of [...wanted].sort((a, b) => (a.path < b.path ? -1 : 1))) {
        const other = byLower.get(w.path.toLowerCase());
        if (other && other !== w.path) throw new Refusal('bad_path', `${w.path} differs from ${other} only in capitals; the two would be one file in a checkout. Write to ${other}.`);
        const current = this.index.get(w.path);
        if (w.remove) {
          if (!current) throw new Refusal('no_such_file', `${w.path} is not in the workspace, so it cannot be deleted. Nothing was written.`);
          files.push({ path: w.path, op: 'delete', before: current.sha256 });
          continue;
        }
        const hash = sha256(w.data);
        await this.putObject(hash, w.data);
        files.push({ path: w.path, op: current ? 'modify' : 'create', sha256: hash, size: w.data.length, text: isText(w.data), ...(current ? { before: current.sha256 } : {}) });
      }
      const entry = { seq: this.seq + 1, at: now(), by: { person: person.id, name: person.name }, files };
      await appendLine(this.logFile, JSON.stringify(entry));
      this.apply(entry);
      await this.mirror(files.map((f) => f.path));
      return { entry, base };
    });
  }
}

export class Store {
  constructor(dataDir) {
    this.dir = path.resolve(dataDir);
    this.workspacesDir = path.join(this.dir, 'workspaces');
    this.peopleFile = path.join(this.dir, 'people.json');
    this.open = new Map(); // id -> Promise<Workspace>
    this.peopleList = [];
    this.peopleStamp = null;
  }

  async init() {
    await fsp.mkdir(this.workspacesDir, { recursive: true });
    return this;
  }

  // ---- people (written by the admin commands; read again whenever the file changed) ----
  async people() {
    const at = await stamp(this.peopleFile);
    if (at !== this.peopleStamp) {
      this.peopleList = (await readJson(this.peopleFile, { people: [] })).people || [];
      this.peopleStamp = at;
    }
    return this.peopleList;
  }
  async savePeople(list) {
    await writeJson(this.peopleFile, { people: list });
    this.peopleStamp = null;
  }
  async personByToken(token) {
    if (typeof token !== 'string' || !/^im_[A-Za-z0-9_-]{20,}$/.test(token)) return null;
    const hash = sha256(token);
    return (await this.people()).find((p) => p.tokenHash === hash && !p.endedAt) || null;
  }

  // ---- workspaces ----
  async workspaceIds() {
    const entries = await fsp.readdir(this.workspacesDir, { withFileTypes: true }).catch(() => []);
    const ids = [];
    for (const e of entries) {
      if (e.isDirectory() && isWorkspaceId(e.name) && (await fsp.stat(path.join(this.workspacesDir, e.name, 'workspace.json')).catch(() => null))) ids.push(e.name);
    }
    return ids.sort();
  }

  // Its name, owner and visibility, as the file says now.
  async meta(id) {
    if (!isWorkspaceId(id)) return null;
    return readJson(path.join(this.workspacesDir, id, 'workspace.json'), null);
  }

  // The workspace with its log read and its mirror checked; null when there is none.
  async workspace(id) {
    if (!isWorkspaceId(id)) return null;
    if (!this.open.has(id)) {
      if (!(await this.meta(id))) return null;
      const loading = new Workspace(this, id).load();
      this.open.set(id, loading);
      loading.catch(() => this.open.delete(id));
    }
    const ws = await this.open.get(id);
    await ws.freshMeta();
    return ws;
  }

  async createWorkspace({ name, owner = null }) {
    const clean = String(name || '').replace(/\s+/g, ' ').trim().slice(0, 120);
    if (!clean) throw new Refusal('bad_name', 'Give the workspace a name.');
    const base = slugOf(clean);
    for (let n = 1; n < 1000; n++) {
      const id = n === 1 ? base : `${base.slice(0, 54)}-${n}`;
      try {
        await fsp.mkdir(path.join(this.workspacesDir, id));
      } catch (err) {
        if (err.code === 'EEXIST') continue;
        throw err;
      }
      await writeJson(path.join(this.workspacesDir, id, 'workspace.json'), { id, name: clean, owner, createdAt: now(), public: false, publicSince: null });
      return id;
    }
    throw new Refusal('bad_name', 'Too many workspaces share that name.');
  }

  async setPublic(id, on) {
    const meta = await this.meta(id);
    if (!meta) throw new Refusal('not_found', `There is no workspace ${JSON.stringify(id)}.`);
    meta.public = !!on;
    meta.publicSince = on ? meta.publicSince || now() : null;
    await writeJson(path.join(this.workspacesDir, id, 'workspace.json'), meta);
    return meta;
  }
}
