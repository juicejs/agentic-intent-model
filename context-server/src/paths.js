// Where a file may stand in a context (protocol: "Layout").
//
// One model per context, under the root directory `root/`. An .aim file's directories are the
// namespace segments of the intent it belongs to (`root/sales/orders/root.sales.orders.aim`), so they
// are lower-case AIM segments. Any other file (an upload: a PDF, an image, a spreadsheet) may stand in
// any directory under `root/`, with a plain name. Beside `root/` stands at most one file, `AGENTS.md`:
// the model's bootstrap as the specification has it (its AIM version, its packages). Nothing else
// outside `root/` belongs to the context.

export const ROOT_DIR = 'root';
export const ROOT_FILE = `${ROOT_DIR}/${ROOT_DIR}.aim`;
export const AGENTS_FILE = 'AGENTS.md';

const MAX_PATH = 400;
const MAX_DEPTH = 12;
const SEGMENT = /^[A-Za-z0-9][A-Za-z0-9._ ()+,-]{0,119}$/;
const AIM_DIR = /^[a-z][a-z0-9_]*$/;
const AIM_FILE = /^[A-Za-z0-9][A-Za-z0-9._-]*\.aim$/;

export class Refusal extends Error {
  constructor(code, message, detail = {}) {
    super(message);
    this.code = code;
    this.detail = detail;
  }
}

// The path as given, checked; or a refusal saying what is wrong with it.
export function checkPath(value) {
  const path = typeof value === 'string' ? value : '';
  if (!path) throw new Refusal('bad_path', 'Every file needs a path, such as root/root.aim.');
  if (path.length > MAX_PATH) throw new Refusal('bad_path', `${path.slice(0, 60)}… is longer than ${MAX_PATH} characters.`);
  if (path.includes('\\') || path.startsWith('/') || path.endsWith('/')) throw new Refusal('bad_path', `${path} is not a relative file path with forward slashes.`);
  if (path === AGENTS_FILE) return path;
  const segments = path.split('/');
  if (segments.length > MAX_DEPTH) throw new Refusal('bad_path', `${path} is deeper than ${MAX_DEPTH} levels.`);
  if (segments[0] !== ROOT_DIR || segments.length < 2) {
    throw new Refusal('outside_root', `${path} is outside ${ROOT_DIR}/. A context holds one model, under its root, with only ${AGENTS_FILE} beside it; another model takes another context (start_context).`);
  }
  for (const segment of segments) {
    if (!SEGMENT.test(segment) || segment.endsWith(' ') || segment.endsWith('.') || segment.includes('..')) {
      throw new Refusal('bad_path', `${path}: "${segment}" is not allowed. Use letters, digits, spaces and . _ - ( ) + , and begin with a letter or digit.`);
    }
  }
  const name = segments[segments.length - 1];
  if (name.toLowerCase().endsWith('.aim')) {
    const dirs = segments.slice(1, -1);
    const wrong = dirs.find((d) => !AIM_DIR.test(d));
    if (wrong) throw new Refusal('bad_path', `${path}: an .aim file's directories are its intent's namespace segments, in lower case (a-z, 0-9, _), and "${wrong}" is not one.`);
    if (!AIM_FILE.test(name)) throw new Refusal('bad_path', `${path}: an .aim file's name uses letters, digits, . _ and -.`);
  }
  return path;
}
