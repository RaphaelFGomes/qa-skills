# Selenium + Python — default architecture

Use this layout **only when the repo has no Python UI tests yet**, or when the user asks to
restructure. When tests exist, mirror them and use this file and [selenium.md](selenium.md) for
idioms only. Every path, endpoint, env variable and test id below is a placeholder.

## Stack

| Piece | Choice | Version when this file was written (2026-12) |
|---|---|---|
| Python | 3.11 or newer (3.10 reached end of life in October 2026; Selenium needs 3.10+) | 3.11 – 3.15 |
| Browser automation | `selenium` | 4.54.0 |
| Test runner | pytest, configured natively in `pyproject.toml` (`[tool.pytest]`, pytest 9+) | 9.2.0 |
| API setup | `requests`; `httpx` if the repo already uses it | 2.34 |
| Lint and types | Whatever the repo runs (ruff, mypy, pyright); Selenium ships type information | — |

Use newer releases when they exist. Do not add `webdriver-manager`, `pytest-selenium` or a
rerun plugin: Selenium Manager handles drivers, the fixture below handles the browser, and a
flaky test needs a fix, not a rerun.

## Layout

```
pyproject.toml
tests/e2e/
├── conftest.py                     browser fixture, screenshot on failure, API fixtures
├── checkout/test_coupons.py        the test module
├── data/checkout/coupons.json      its data (same stem as the module, without `test_`)
└── support/
    ├── __init__.py
    ├── env.py                      required and optional environment variables
    ├── data.py                     loads JSON data files
    ├── waits.py                    explicit-wait helpers
    ├── sessions.py                 API login once per role; adds the session cookie
    ├── api/client.py               JSON over a requests Session
    ├── api/coupons.py              API helpers for one domain
    └── pages/cart_page.py          page objects
```

Add an empty `__init__.py` to `support/`, `support/api/` and `support/pages/`.

## Project configuration

If the repo already has a `pyproject.toml`, add to it; do not create a second project.

```toml
[project]
name = "shop-e2e"
version = "0.1.0"
requires-python = ">=3.11"

[dependency-groups]
e2e = ["selenium>=4.54", "pytest>=9.2", "requests>=2.34"]

[tool.pytest]
minversion = "9.0"
testpaths = ["tests/e2e"]
pythonpath = ["tests/e2e"]
addopts = ["-ra", "--strict-markers"]
markers = ["e2e: browser end-to-end tests"]
```

Install with `uv sync --group e2e` or `pip install --group e2e` (pip 25.1+), or the repo's tool.
On pytest 8, use `[tool.pytest.ini_options]` with the same keys.

## Support layer

```python
# tests/e2e/support/env.py
import os


def required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Set the environment variable {name}")
    return value


def optional(name: str) -> str | None:
    return os.environ.get(name, "").strip() or None
```

```python
# tests/e2e/support/data.py
import json
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def load(path: str) -> dict[str, Any]:
    """The "data" block of tests/e2e/data/{path}."""
    return json.loads((DATA_DIR / path).read_text(encoding="utf-8"))["data"]
```

```python
# tests/e2e/support/waits.py
from selenium.common.exceptions import StaleElementReferenceException, TimeoutException
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.wait import WebDriverWait

Locator = tuple[str, str]
TIMEOUT = 10.0


def wait(driver: WebDriver, timeout: float = TIMEOUT) -> WebDriverWait:
    return WebDriverWait(driver, timeout, ignored_exceptions=(StaleElementReferenceException,))


def text_of(driver: WebDriver, locator: Locator, expected: str | None = None) -> str:
    """The element's text once it is visible. With `expected`, first waits until the text equals it.

    Returns the actual text, so the test's assertion reports the real value when it never got there.
    """
    element = wait(driver).until(EC.visibility_of_element_located(locator))
    if expected is None:
        return element.text
    try:
        wait(driver).until(lambda d: d.find_element(*locator).text == expected)
    except TimeoutException:
        pass  # the assertion in the test reports the actual text
    return driver.find_element(*locator).text
```

```python
# tests/e2e/support/api/client.py
import requests

from support.env import optional, required


class ApiClient:
    def __init__(self) -> None:
        self.base_url = required("API_URL")
        self.http = requests.Session()
        token = optional("API_TOKEN")
        if token:
            self.http.headers["Authorization"] = f"Bearer {token}"

    def send(self, method: str, path: str, json: object | None = None) -> requests.Response:
        return self.http.request(method, f"{self.base_url}{path}", json=json, timeout=30)
```

```python
# tests/e2e/support/api/coupons.py
from typing import Any
from urllib.parse import quote

from support.api.client import ApiClient


class CouponsApi:
    def __init__(self, api: ApiClient) -> None:
        self.api = api

    def post_coupons(self, coupons: list[dict[str, Any]]) -> None:
        self.api.send("POST", "/coupons/bulk", {"coupons": coupons}).raise_for_status()

    def delete_coupon(self, code: str) -> None:
        res = self.api.send("DELETE", f"/coupons/{quote(code, safe='')}")
        if not res.ok and res.status_code != 404:  # a missing record is fine
            res.raise_for_status()
```

API helper methods are named after the **HTTP verb + entity**: `post_coupons`, `get_coupon`,
`delete_coupon`. Seeding fails loudly; only cleanup tolerates 404.

```python
# tests/e2e/support/sessions.py
from typing import Any

from selenium.webdriver.remote.webdriver import WebDriver

from support.api.client import ApiClient
from support.env import required

_cookies: dict[str, dict[str, Any]] = {}


def sign_in(driver: WebDriver, role: str) -> None:
    """Logs in through the API once per role per run, then adds the session cookie to this browser."""
    if role not in _cookies:
        _cookies[role] = _login(role)
    driver.get(f"{required('BASE_URL')}/")  # the cookie can only be set on its own domain
    driver.add_cookie(_cookies[role])


def _login(role: str) -> dict[str, Any]:
    prefix = f"E2E_{role.upper()}"
    res = ApiClient().send(
        "POST",
        "/auth/login",
        {"email": required(f"{prefix}_EMAIL"), "password": required(f"{prefix}_PASSWORD")},
    )
    res.raise_for_status()
    value = res.cookies.get("session_id")
    if value is None:
        raise RuntimeError("No session_id cookie in the login response")
    return {"name": "session_id", "value": value, "path": "/"}
```

```python
# tests/e2e/support/pages/cart_page.py
from typing import Self

from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.support import expected_conditions as EC

from support.env import required
from support.waits import text_of, wait


class CartPage:
    COUPON_INPUT = (By.CSS_SELECTOR, "[data-testid='coupon-input']")
    APPLY = (By.XPATH, "//button[normalize-space()='Apply']")
    COUPON_ERROR = (By.CSS_SELECTOR, "[data-testid='coupon-error']")
    TOTAL = (By.CSS_SELECTOR, "[data-testid='cart-total']")

    def __init__(self, driver: WebDriver) -> None:
        self.driver = driver

    def open(self, cart_id: str) -> Self:
        self.driver.get(f"{required('BASE_URL')}/cart/{cart_id}")
        wait(self.driver).until(EC.visibility_of_element_located(self.TOTAL))
        return self

    def apply_coupon(self, code: str) -> Self:
        self.driver.find_element(*self.COUPON_INPUT).send_keys(code)
        wait(self.driver).until(EC.element_to_be_clickable(self.APPLY)).click()
        return self

    def total(self, expected: str | None = None) -> str:
        """The cart total; with `expected`, waits for it to become that value first."""
        return text_of(self.driver, self.TOTAL, expected)

    def coupon_error(self) -> str:
        return text_of(self.driver, self.COUPON_ERROR)
```

Page objects hold locators and user-level actions, return page objects or values, and never
assert. A widget that appears on several pages becomes a page component scoped to its root
element.

```python
# tests/e2e/conftest.py
import re
from collections.abc import Generator, Iterator
from pathlib import Path

import pytest
from selenium import webdriver
from selenium.webdriver.remote.webdriver import WebDriver

from support.api.client import ApiClient
from support.api.coupons import CouponsApi
from support.env import optional

phase_report_key = pytest.StashKey[dict[str, pytest.TestReport]]()


@pytest.hookimpl(wrapper=True, tryfirst=True)
def pytest_runtest_makereport(
    item: pytest.Item, call: pytest.CallInfo[None]
) -> Generator[None, pytest.TestReport, pytest.TestReport]:
    report = yield
    item.stash.setdefault(phase_report_key, {})[report.when] = report
    return report


@pytest.fixture
def driver(request: pytest.FixtureRequest) -> Iterator[WebDriver]:
    """A fresh browser for every test; screenshot on failure; always quit."""
    options = webdriver.ChromeOptions()
    if optional("HEADLESS") != "false":
        options.add_argument("--headless=new")
    grid = optional("SELENIUM_REMOTE_URL")
    browser = webdriver.Remote(command_executor=grid, options=options) if grid else webdriver.Chrome(options=options)
    yield browser
    try:
        reports = request.node.stash.get(phase_report_key, {})
        if any(r.failed for r in reports.values()):
            shots = Path("test-results/screenshots")
            shots.mkdir(parents=True, exist_ok=True)
            browser.save_screenshot(str(shots / f"{re.sub(r'[^A-Za-z0-9_-]+', '_', request.node.name)}.png"))
    finally:
        browser.quit()


@pytest.fixture(scope="session")
def coupons_api() -> CouponsApi:
    return CouponsApi(ApiClient())
```

Chrome is the default. Add `FirefoxOptions` / `EdgeOptions` behind a `BROWSER` variable only when
the user asks for more browsers.

## Data file

```json
{
  "data": {
    "scope": { "role": "shopper", "cartId": "E2E_COUPONS_03_CART", "originalTotal": "$100.00" },
    "seed": [
      { "code": "E2E_COUPONS_03_TEN", "type": "percent", "value": 10, "active": true },
      { "code": "E2E_COUPONS_03_OLD", "type": "percent", "value": 10, "active": false }
    ],
    "scenarios": {
      "it1": { "code": "E2E_COUPONS_03_TEN", "expectedTotal": "$90.00" },
      "it2": [
        { "case": "an expired coupon", "code": "E2E_COUPONS_03_OLD", "expectedError": "This coupon has expired" },
        { "case": "an unknown coupon", "code": "E2E_COUPONS_03_NOPE", "expectedError": "This coupon does not exist" }
      ]
    }
  }
}
```

## Canonical test module

```python
# tests/e2e/checkout/test_coupons.py
from collections.abc import Iterator

import pytest
from selenium.webdriver.remote.webdriver import WebDriver

from support.api.coupons import CouponsApi
from support.data import load
from support.pages.cart_page import CartPage
from support.sessions import sign_in

DATA = load("checkout/coupons.json")

pytestmark = pytest.mark.e2e


@pytest.fixture(scope="module", autouse=True)
def seed(coupons_api: CouponsApi) -> Iterator[None]:
    for coupon in DATA["seed"]:
        coupons_api.delete_coupon(coupon["code"])  # leftovers from an aborted run
    coupons_api.post_coupons(DATA["seed"])
    yield
    for coupon in DATA["seed"]:
        coupons_api.delete_coupon(coupon["code"])


@pytest.fixture
def cart(driver: WebDriver) -> CartPage:
    sign_in(driver, DATA["scope"]["role"])
    return CartPage(driver).open(DATA["scope"]["cartId"])


def test_1_applies_a_valid_coupon_and_shows_the_discounted_total(cart: CartPage) -> None:
    it1 = DATA["scenarios"]["it1"]

    cart.apply_coupon(it1["code"])

    assert cart.total(expected=it1["expectedTotal"]) == it1["expectedTotal"]


@pytest.mark.parametrize("row", DATA["scenarios"]["it2"], ids=lambda row: row["case"])
def test_2_rejects_an_invalid_coupon_and_keeps_the_original_total(cart: CartPage, row: dict[str, str]) -> None:
    cart.apply_coupon(row["code"])

    assert cart.coupon_error() == row["expectedError"]
    assert cart.total() == DATA["scope"]["originalTotal"]
```

- Test names: `test_<N>_<behaviour>`, numbered from 1, matching `scenarios.itN`. Parameterized
  cases get readable ids from the data's `case` label.
- The module-scoped `seed` fixture runs once per module; the browser is still fresh for every test.
- If the repo runs pytest-xdist, use `--dist loadfile` so one module's tests share one worker and
  its seed.

## Verify

- Collect without running: `pytest --collect-only -q <path>`.
- Lint and types: the repo's commands (`ruff check`, `mypy`, `pyright`), if it has them.
- Run one module: `pytest <path>`, with `BASE_URL`, `API_URL`, `API_TOKEN` and the
  `E2E_<ROLE>_EMAIL` / `_PASSWORD` variables set, plus `SELENIUM_REMOTE_URL` for a Grid.
- On failure, read the exception and the screenshot in `test-results/screenshots/`.
