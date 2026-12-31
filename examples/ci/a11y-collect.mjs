// Accessibility scans for the a11y-audit example, run in CI.
//
// The a11y-audit skill drives a browser through an MCP adapter. It passes its collectors, unchanged, to
// the adapter's "evaluate JavaScript" tool, resizes the viewport for the reflow check, and presses Tab
// with the adapter's key-press tool for the keyboard walk. CI has no MCP session, so this script plays
// the adapter: it drives Chromium with Playwright, evaluates the same collector files unchanged, sets
// the viewport with setViewportSize and presses real keys with page.keyboard.press. It follows the
// skill's steps 3 to 5 and writes the raw results; the a11y-audit skill builds its report from them.
//
// Usage (from examples/demo-app, after `npm ci` and `playwright install chromium`):
//   node ../ci/a11y-collect.mjs <baseUrl> <out.json>
import { readFile, writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';

const require = createRequire(new URL('../demo-app/package.json', import.meta.url));
const { chromium } = require('@playwright/test');

const base = process.argv[2] ?? 'http://127.0.0.1:3000';
const out = process.argv[3] ?? 'a11y-raw.json';
const VIEWPORT = { width: 1280, height: 800 };
const REFLOW = { width: 320, height: 800 };
// Tab presses per page or state. The catalog's walk takes 52 (51 controls, then the end of the page),
// more than the skill's default a11y.max_tab_stops of 50.
const MAX_TAB_STOPS = 60;
const collector = (name) => readFile(new URL(`../../skills/a11y-audit/assets/collectors/${name}.js`, import.meta.url), 'utf8');
const [scanJs, reflowJs, focusJs] = await Promise.all(['a11y-scan', 'reflow-probe', 'focus-probe'].map(collector));
const evaluate = (page, source) => page.evaluate(`(${source})()`);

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

// A member of their own, with the loans REQ-001's accessibility scan uses: one overdue, one on time, and
// one returned late (so My loans shows a fine). The sign-in stands for the user signing in to the
// browser the adapter drives, which the skill asks the user to do.
const email = `a11y-audit-${Date.now()}@library.test`;
await api('POST', '/api/members', { token: process.env.API_TOKEN_LIBRARIAN,
  body: { name: 'Accessibility Reader', email, password: process.env.DEMO_MEMBER_PASSWORD } });
const { token } = await api('POST', '/api/auth/login', { body: { email, password: process.env.DEMO_MEMBER_PASSWORD } });
const overdue = await api('POST', '/api/loans', { token, body: { bookId: 'bk-0109' } });
await api('POST', `/api/test/loans/${overdue.id}/age`, { token, body: { days: 15 } });
await api('POST', '/api/loans', { token, body: { bookId: 'bk-0111' } });
const late = await api('POST', '/api/loans', { token, body: { bookId: 'bk-0119' } });
await api('POST', `/api/test/loans/${late.id}/age`, { token, body: { days: 15 } });
await api('POST', `/api/loans/${late.id}/return`, { token });
const overdueTitle = (await api('GET', '/api/books/bk-0109')).title;

// REQ-001's four pages (acceptance criterion 46), and one state: the refusal message My loans shows
// when an overdue loan is renewed. The app refuses the renewal, so the step changes nothing.
const renewRefused = {
  label: 'Try to renew the overdue loan',
  do: `click the button named 'Renew ${overdueTitle}'`,
  done: { selector: '[data-testid="alert"]', text: 'Overdue loans cannot be renewed. Return the book instead.' },
};
const targets = [
  { name: 'Catalog', path: '/', signedIn: true },
  { name: "A book's page", path: '/books/bk-0105', signedIn: true },
  { name: 'My loans', path: '/loans', signedIn: true },
  { name: 'Sign-in page', path: '/login', signedIn: false },
  { name: 'My loans, renewal refused', kind: 'state', path: '/loans', signedIn: true, steps: [renewRefused],
    buttons: [`Renew ${overdueTitle}`] },
];

// Step 4.1 and 4.4 of the skill: reach the page or the state, and never keep a scan of another page.
async function reach(page, target) {
  await page.goto(base + target.path, { waitUntil: 'load' });
  const heading = (await page.locator('main h1').first().textContent())?.trim();
  const landed = new URL(page.url());
  if (landed.pathname + landed.search !== target.path || ['Page not found', 'Something went wrong'].includes(heading)) {
    throw new Error(`${target.name}: landed on ${page.url()} ("${heading}"), not ${base + target.path}`);
  }
  for (const [i, step] of (target.steps ?? []).entries()) {
    await page.getByRole('button', { name: target.buttons[i], exact: true }).click();
    const done = page.locator(step.done.selector);
    await done.waitFor({ state: 'visible' });
    const text = (await done.textContent())?.trim();
    if (text !== step.done.text) throw new Error(`${target.name}: step "${step.label}" showed "${text}"`);
  }
}

async function stateStillShown(page, target) {
  for (const step of target.steps ?? []) {
    if (!(await page.locator(step.done.selector).isVisible())) return false;
  }
  return true;
}

// The skill's "complete" rule (step 5.3), as render_a11y_report.py checks it: the first element comes
// back after other stops or, for a walk that began at the top of the page, the end of the page is
// reached. A walk that began further down, where a state's steps left focus, goes on past the end.
function walkCompleted(install, stops) {
  const i0 = stops.findIndex((s) => !s.is_body && s.selector);
  if (i0 < 0) return false;
  const first = stops[i0].selector;
  const fromTop = install.focusables?.[0] === first;
  let other = false;
  for (const s of stops.slice(i0 + 1)) {
    if (s.is_body) {
      if (fromTop) return true;
      other = true;
    } else if (s.selector !== first) other = true;
    else if (other) return true;
  }
  return false;
}

// Step 5 of the skill: Tab until focus comes back round, focus stays out of the page, a trap that
// Escape can't release, or the cap.
async function keyboardWalk(page) {
  const install = await evaluate(page, focusJs);
  const stops = [];
  const escapeReleased = [];
  let completed = false;
  while (stops.length < MAX_TAB_STOPS) {
    await page.keyboard.press('Tab');
    const info = await page.evaluate(() => window.__a11yFocus.info());
    stops.push(info);
    if (walkCompleted(install, stops)) {
      completed = true;
      break;
    }
    if (info.is_body && stops.length > 1 && stops[stops.length - 2].is_body) break; // focus left the page
    const lastThree = stops.slice(-3);
    if (lastThree.length === 3 && !info.is_body && lastThree.every((s) => s.selector === info.selector)) {
      await page.keyboard.press('Escape');
      await page.keyboard.press('Tab');
      const after = await page.evaluate(() => window.__a11yFocus.info());
      stops.push(after);
      if (after.is_body || after.selector !== info.selector) escapeReleased.push(info.selector);
      else break;
    }
  }
  return { install, stops, completed, escape_released: escapeReleased };
}

const browser = await chromium.launch();
const signedIn = await browser.newContext({ viewport: VIEWPORT });
await signedIn.addCookies([{ name: 'sid', value: token, url: base, httpOnly: true, sameSite: 'Lax' }]);
const signedOut = await browser.newContext({ viewport: VIEWPORT });
const first = await signedIn.newPage();
await first.goto(base + '/', { waitUntil: 'load' });
const result = {
  generated_at: await first.evaluate(() => new Date().toLocaleString('sv')),
  adapter: 'playwright',
  browser: `Chromium ${browser.version()}`,
  viewport: `${VIEWPORT.width}x${VIEWPORT.height}`,
  max_tab_stops: MAX_TAB_STOPS,
  notes: [],
  targets: [],
};
await first.close();

for (const target of targets) {
  const page = await (target.signedIn ? signedIn : signedOut).newPage();
  await reach(page, target);
  const scan = await evaluate(page, scanJs);
  const entry = { name: target.name, kind: target.kind ?? 'page', url: base + target.path, scan };
  if (target.steps) entry.steps = target.steps;
  await page.setViewportSize(REFLOW);
  await page.waitForTimeout(300); // let the layout settle at the new width
  if (await stateStillShown(page, target)) entry.reflow = await evaluate(page, reflowJs);
  else result.notes.push(`${target.name}: the state closed at 320 px, so its reflow was not probed.`);
  await page.setViewportSize(VIEWPORT);
  await page.close();

  const walkPage = await (target.signedIn ? signedIn : signedOut).newPage();
  await reach(walkPage, target); // fresh, so focus starts where the page or the state leaves it
  entry.keyboard = await keyboardWalk(walkPage);
  await walkPage.close();
  result.targets.push(entry);
  const fails = scan.results.filter((r) => r.outcome === 'fail').reduce((n, r) => n + r.count, 0);
  console.log(`${target.name}: ${fails} failing elements, ${entry.keyboard.stops.length} Tab stops` +
    `${entry.keyboard.completed ? ' (walk completed)' : ' (walk stopped)'}${entry.reflow ? `, reflow overflow: ${entry.reflow.overflow}` : ''}`);
}
await browser.close();
await writeFile(out, `${JSON.stringify(result, null, 2)}\n`);
console.log(`wrote ${out}: ${result.targets.length} targets (${result.browser})`);
