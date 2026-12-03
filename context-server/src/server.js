#!/usr/bin/env node
// Runs the context server: `npm start`, or the Docker image's command.
import { Store } from './store.js';
import { createSurface } from './surface.js';
import { createHttpServer } from './http.js';
import { createLibrary } from './library.js';
import { config, VERSION } from './config.js';

export async function startServer(settings = config()) {
  const store = await new Store(settings.dataDir).init();
  const library = createLibrary({ specUrl: settings.specUrl, specDir: settings.specDir, dataDir: settings.dataDir });
  const surface = createSurface({ store, maxFileBytes: settings.maxFileBytes, specUrl: settings.specUrl, library });
  const server = createHttpServer({ store, surface, specUrl: settings.specUrl, maxFileBytes: settings.maxFileBytes, version: VERSION, webDir: settings.webDir });
  await new Promise((resolve) => server.listen(settings.port, settings.host, resolve));
  return { server, store, surface, port: server.address().port };
}

if (import.meta.url === `file://${process.argv[1]}` || process.argv[1]?.endsWith('/src/server.js')) {
  const settings = config();
  const { server, store, port } = await startServer(settings);
  const people = (await store.people()).filter((p) => !p.endedAt).length;
  console.log(`AIM context server ${VERSION}: listening on ${port}, data in ${settings.dataDir}, ${people} ${people === 1 ? 'person' : 'people'} with a token`);
  if (!people) console.log('Nobody can connect yet. Make a token: node src/cli.js token add --name <you>   (in Docker: docker exec <container> node src/cli.js token add --name <you>)');
  const stop = () => server.close(() => process.exit(0));
  process.on('SIGTERM', stop);
  process.on('SIGINT', stop);
}
