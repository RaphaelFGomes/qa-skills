// UI performance measurements for the perf-ui example, run in CI.
//
// The perf-ui skill drives a browser through an MCP adapter and passes its collectors, unchanged, to
// the adapter's "evaluate JavaScript" tool. CI has no MCP session, so this script plays the adapter:
// it drives Chromium with Playwright and evaluates the same collector file, unchanged, after each
// navigation. It writes the raw results; the perf-ui skill turns them into its report.
//
// Usage (from examples/demo-app, after `npm install` and `playwright install chromium`):
//   node ../ci/perf-ui-collect.mjs <baseUrl> <out.json>
import { readFile, writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';

const require = createRequire(new URL('../demo-app/package.json', import.meta.url));
const { chromium } = require('@playwright/test');

const base = process.argv[2] ?? 'http://127.0.0.1:3000';
const out = process.argv[3] ?? 'perf-ui-raw.json';
const RUNS = 5;
const VIEWPORT = { width: 1280, height: 800 };
const collector = await readFile(new URL('../../skills/perf-ui/assets/collectors/page-load.js', import.meta.url), 'utf8');

async function api(method, path, { token, body } = {}) {
  const res = await fetch(base + path, {
    method,
    headers: { Accept: 'application/json', ...(body ? { 'Content-Type': 'application/json' } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  const text = await res.text();
  if (!res.ok) throw new Error(`${method} ${path}: ${res.status} ${text}`);
  return text ? JSON.parse(text) : null;
}

// A member of its own with two books on loan, so "My loans" shows a realistic list. The sign-in
// stands for the user logging in before the first run, which the skill asks the user to do.
const email = `perf-ui-${Date.now()}@library.test`;
await api('POST', '/api/members', { token: process.env.API_TOKEN_LIBRARIAN,
  body: { name: 'Perf Reader', email, password: process.env.DEMO_MEMBER_PASSWORD } });
const { token } = await api('POST', '/api/auth/login', { body: { email, password: process.env.DEMO_MEMBER_PASSWORD } });
const available = await api('GET', '/api/books?available=true&pageSize=2');
for (const book of available.data) await api('POST', '/api/loans', { token, body: { bookId: book.id } });

// Signed in as the member on every page: that is the state REQ-001's acceptance criteria measure
// (members see a Borrow button on each book). The search matches 3 of the 120 books.
const targets = [
  { label: 'CI · Catalog, signed in', url: `${base}/`, signedIn: true },
  { label: 'CI · Catalog search "harbor" (3 results), signed in', url: `${base}/?q=harbor`, signedIn: true },
  { label: 'CI · My loans (2 books on loan)', url: `${base}/loans`, signedIn: true },
];

const browser = await chromium.launch();
const result = {
  generated_at: new Date().toISOString().slice(0, 16).replace('T', ' '),
  adapter: 'playwright',
  browser: `Chromium ${browser.version()}`,
  conditions: { viewport: `${VIEWPORT.width}x${VIEWPORT.height}`, cpu_throttling: 'none', network: 'none (same machine as the app)' },
  runs_per_target: RUNS,
  targets: [],
};
for (const target of targets) {
  // One context per target, kept across its runs: run 1 is cold, runs 2+ reuse the cache, as in a
  // browser session driven by an MCP adapter.
  const context = await browser.newContext({ viewport: VIEWPORT });
  if (target.signedIn) {
    await context.addCookies([{ name: 'sid', value: token, url: base, httpOnly: true, sameSite: 'Lax' }]);
  }
  const page = await context.newPage();
  const loads = [];
  for (let run = 1; run <= RUNS; run += 1) {
    await page.goto(target.url, { waitUntil: 'commit' });
    loads.push(await page.evaluate(`(${collector})()`));
  }
  result.targets.push({ label: target.label, environment: 'CI', url: target.url, loads });
  await context.close();
}
await browser.close();
await writeFile(out, `${JSON.stringify(result, null, 2)}\n`);
console.log(`wrote ${out}: ${result.targets.length} targets x ${RUNS} loads (${result.browser})`);
