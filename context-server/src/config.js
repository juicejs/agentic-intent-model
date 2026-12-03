// The server's settings, from the environment (README: "Settings").
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
export const VERSION = JSON.parse(fs.readFileSync(path.join(here, '..', 'package.json'), 'utf8')).version;

export function config(env = process.env) {
  const mb = Number(env.INTENTMODEL_MAX_FILE_MB || 25);
  return {
    dataDir: path.resolve(env.INTENTMODEL_DATA || './data'),
    port: Number(env.PORT || 8080),
    host: env.HOST || '0.0.0.0',
    maxFileBytes: Math.round((Number.isFinite(mb) && mb > 0 ? mb : 25) * 1024 * 1024),
    specUrl: env.INTENTMODEL_SPEC_URL || 'https://intentmodel.org/specification.md',
    // A folder laid out as the specification repository, read instead of fetching from specUrl.
    specDir: env.INTENTMODEL_SPEC_DIR ? path.resolve(env.INTENTMODEL_SPEC_DIR) : null,
    // The landing page at / (web/index.html): in the image, /app/web.
    webDir: path.resolve(env.INTENTMODEL_WEB || path.join(here, '..', 'web')),
  };
}
