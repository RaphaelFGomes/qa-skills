// Starts the Demo Library on http://127.0.0.1:3000 (PORT and HOST change it). See README.md.
import { createServer } from 'node:http';
import { fileURLToPath } from 'node:url';
import { createApp } from './src/app.js';
import { Sessions } from './src/auth.js';
import { createStore } from './src/store.js';

const env = process.env;
const missing = ['DEMO_MEMBER_PASSWORD', 'DEMO_LIBRARIAN_PASSWORD'].filter((name) => !env[name]);
if (missing.length) {
  console.error(`Set ${missing.join(' and ')} before starting the app (see README.md).`);
  process.exit(1);
}

const testMode = env.DEMO_TEST_MODE === '1';
const store = createStore({
  booksFile: new URL('./data/books.json', import.meta.url),
  memberPassword: env.DEMO_MEMBER_PASSWORD,
  librarianPassword: env.DEMO_LIBRARIAN_PASSWORD,
  loadMembers: testMode ? Number(env.DEMO_LOAD_MEMBERS ?? 50) : 0,
});

// Optional fixed tokens per role, for API clients that read API_TOKEN_<ROLE> (see README.md).
const staticTokens = {};
if (env.API_TOKEN_LIBRARIAN) staticTokens[env.API_TOKEN_LIBRARIAN] = 'librarian@library.test';
if (env.API_TOKEN_MEMBER) staticTokens[env.API_TOKEN_MEMBER] = 'member-1@library.test';

const app = createApp({
  store,
  sessions: new Sessions(),
  staticDir: fileURLToPath(new URL('./public/', import.meta.url)),
  staticTokens,
  testMode,
  bugs: new Set((env.DEMO_BUG ?? '').split(',').filter(Boolean)),
  ...(env.DEMO_TODAY ? { today: () => env.DEMO_TODAY } : {}),
});

const host = env.HOST ?? '127.0.0.1';
const port = Number(env.PORT ?? 3000);
createServer((req, res) => app.handle(req, res)).listen(port, host, () => {
  const notes = [testMode && 'test mode', env.DEMO_BUG && `planted bug: ${env.DEMO_BUG}`].filter(Boolean);
  console.log(`Demo Library on http://${host}:${port}${notes.length ? ` (${notes.join(', ')})` : ''}`);
});
