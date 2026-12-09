# Selenium — version notes and idioms for every binding

Written for **Selenium 4.54** (2026-11-23, the same version for every binding and the Grid).
Selenium 5 is not released: there is no beta and no release date. Minimum runtimes on 4.54: Java
11, Python 3.10, Node 22, .NET Framework 4.6.2 / .NET 8. Read the version notes first: the repo
may be on an older release, and generated code must run on the version it has installed.

This file holds what is the same in every binding. The default architecture is in
[java.md](java.md) and [python.md](python.md). Every URL, env variable, cookie name and test id
below is a placeholder: replace it with the repo's real one, or flag it `<!-- REVIEW -->`.

## Version notes

| Modern form | Since | Before that version |
|---|---|---|
| Selenium Manager resolves, downloads and caches the driver: `new ChromeDriver(options)` with no path | 4.6 | The repo's existing driver setup; never add a driver manager |
| Selenium Manager downloads the browser too (Chrome / Firefox / Edge) | 4.11 / 4.12 / 4.14 | A browser installed on the machine |
| Relative locators `straightAbove/Below/LeftOf/RightOf` | 4.28 | `above/below/toLeftOf/toRightOf` |
| Relative locators searched from an element or shadow root | 4.50 Java/.NET · 4.53 Python | Search from the driver |
| Java: `getDownloadedFiles()` on Grid | current | `getDownloadableFiles()` (deprecated) |
| Java: custom `ExpectedCondition` as a lambda, without Guava's `Function` | 4.51 | Same lambda works |
| Python: type information shipped (`py.typed`) | 4.40 | Untyped |

**Never generate.** Each of these is what an agent reproduces from old tutorials; Selenium's own
docs list them as outdated:

- `DesiredCapabilities` or raw capability maps: use the browser's `Options` class.
- Driver managers (WebDriverManager, `webdriver-manager`, the `webdrivers` gem), driver binary
  paths, `executable_path`, `PATH` setup steps.
- `Thread.sleep`, `time.sleep`, `driver.sleep`; implicit waits mixed with explicit waits.
- Absolute XPath, XPath copied from DevTools, generated class names.
- Java `findElementBy*` and Python `find_element_by_*` (removed); use `findElement(By…)` /
  `find_element(By…)`.
- `setHeadless(true)` / `options.headless = True` (removed): headless is the
  `--headless=new` argument (Chrome, Edge) or `-headless` (Firefox).
- `(long, TimeUnit)` timeouts: use `Duration`. `BrowserType`: use `Browser`.
- The Chrome DevTools Protocol: `HasDevTools`, `execute_cdp_cmd`, .NET `Manage().Network`. It is
  Chromium-only and a stopgap; Firefox CDP was removed in 4.29.
- Grid 3 commands (`-role hub`, `-role node`): Grid 4 uses `standalone`, `hub`, `node`.
- `close()` in teardown: use `quit()`. A driver shared between tests or kept in a global.
- `PageFactory` and `@FindBy`: the docs file them under legacy. Declare `By` locators instead.

**WebDriver BiDi is not used in generated tests by default.** It is the standard that replaces
CDP for console logs, JavaScript errors, network interception and basic-auth prompts, but on 4.54
nothing in it is formally stable: Java marks every BiDi class `@Beta`, and the high-level network
APIs in Python and JavaScript are documented as subject to change. So:

- assert on the DOM, not on network traffic;
- when a case can only be proven with BiDi (stub a 500, capture console errors, answer a basic-auth
  prompt), say so in the preview, mark it `<!-- REVIEW -->`, and use BiDi only if the user agrees;
  otherwise list the case under "Not automated here";
- if the repo already uses BiDi, mirror it.

## Locators

Priority, in Selenium terms:

1. The repo's test-id attribute: `By.cssSelector("[data-testid='coupon-apply']")`.
2. A stable `id` or `name`: `By.id("email")`, `By.name("email")`.
3. Accessible text, anchored to the element type, for elements without a test id:
   `By.xpath("//button[normalize-space()='Apply']")`, or the label's `for` attribute to reach an
   input. Selenium has no role locator; this is the closest stable equivalent.
4. Never layout XPath (`//div[3]/span`), never styling classes.

Declare locators as constants on the page object, separate from the code that finds elements.
Find elements when you use them; never keep a `WebElement` across a page update (stale element).

## Waits

- One mechanism per session: **explicit waits only** (`WebDriverWait` / `driver.wait`). Leave the
  implicit wait at 0. If the repo sets an implicit wait, do not add one more; report it.
- Wait for the condition the next line depends on: visible, clickable, text equal to, element
  gone, URL changed, number of windows.
- `ExpectedConditions` (Java), `expected_conditions` (Python) and `until` (JavaScript) are
  current. .NET removed them: use a lambda with `WebDriverWait.Until`.
- To assert on text that updates asynchronously, wait until it equals the expected value, then
  assert on the actual value so a failure shows the real text (see the helpers in the language
  references).
- A flaky test is a missing condition. Never fix it with a longer timeout or a sleep.

## Sessions and authentication

- **One fresh browser per test**, created and quit by the fixture or extension, even when the
  test fails. Take a screenshot on failure before quitting.
- **Local or remote** comes from the environment: create a `RemoteWebDriver` /
  `webdriver.Remote` when `SELENIUM_REMOTE_URL` (or the repo's variable) is set, a local driver
  otherwise. Never hard-code a Grid URL.
- **Log in through the API**, once per role per run, and reuse the session cookie: open any page
  on the app's domain, add the cookie, then navigate to the page under test. The cookie must be
  added while the browser is on the cookie's domain (`InvalidCookieDomainException` otherwise),
  and a `Secure` cookie needs an `https` page. Only the test of the login form itself logs in
  through the UI.
- Two-factor prompts, CAPTCHAs and third-party identity providers are not automated through the
  UI; ask for a test-only bypass or an API token.

## Grid

- Local Grid: `java -jar selenium-server-<version>.jar standalone`, or the
  `selenium/standalone-chrome` Docker image with the same version as the client.
- Tests read the Grid URL from the environment and pass the same `Options` object as locally.

## Files

- **Uploads**: send the absolute path to the `<input type="file">` with `sendKeys`; never click it.
  On a Grid, set a local file detector so the client uploads the file to the node.
- **Downloads**: do not download through the browser. Drive the UI until the download link
  exists, read its `href`, and fetch it with the test's HTTP client, sending the browser's session
  cookie. Then parse the bytes and assert on content. Only on a Grid with managed downloads
  (node started with `--enable-managed-downloads true`, client `setEnableDownloads(true)` /
  `enable_downloads = True`) may the browser download, then `getDownloadedFiles()` /
  `get_downloadable_files()` and `downloadFile` / `download_file` retrieve the file.

## Windows, frames and shadow DOM

- New tab or window: store the current handle, click, wait for the number of windows to be 2,
  switch to the handle that is not the original. Switch back and close the extra window at the
  end of the test.
- Frames: `switchTo().frame(locator)` after waiting for the frame
  (`frameToBeAvailableAndSwitchToIt`), then `switchTo().defaultContent()`.
- Shadow DOM: `element.getShadowRoot()` / `element.shadow_root`, then find inside it with CSS.

## Other bindings (mirror only)

This skill has no default architecture for these. Mirror the repo's tests and apply the rules
above. Binding-specific traps:

| Binding | Notes |
|---|---|
| JavaScript / TypeScript | Every command returns a promise: `await` all of them, including `driver.quit()`. Build with `new Builder().forBrowser(Browser.CHROME).setChromeOptions(options).build()`. Waits: `await driver.wait(until.elementLocated(by), ms)`. TypeScript types come from `@types/selenium-webdriver`, which lags behind the binding: if a new API is missing from the types, flag it rather than casting it away. Node's `fetch` works for API setup. |
| C# | `WebDriverWait.Until(d => …)` with a lambda (no `ExpectedConditions` in Selenium 4). `Quit()` in teardown, not `Close()`. `AddAdditionalOption`, not `AddAdditionalCapability`. NUnit, xUnit v3 and MSTest are all current; mirror the repo. `HttpClient` for API setup. |
| Ruby | `Selenium::WebDriver::Wait.new(timeout: 10).until { … }`. `options:` not `:desired_capabilities`. No `webdrivers` gem. |
| Kotlin | Uses the Java binding: every Java rule applies, with `Duration` timeouts. |
