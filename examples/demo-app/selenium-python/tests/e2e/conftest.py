import re
from collections.abc import Generator, Iterator
from pathlib import Path

import pytest
from selenium import webdriver
from selenium.webdriver.remote.webdriver import WebDriver

from support.api.books import BooksApi
from support.api.client import ApiClient
from support.data import load
from support.env import optional
from support.seed import Member, Seed
from support.sessions import sign_in

MEMBERS = load("members.json")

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


@pytest.fixture
def seed() -> Iterator[Seed]:
    """This test's own members, books and loans, all deleted when the test ends, pass or fail."""
    records = Seed()
    yield records
    records.clean_up()


@pytest.fixture
def member(seed: Seed, driver: WebDriver) -> Member:
    """A member of this test's own, signed in to the browser."""
    member = seed.member(MEMBERS["member"])
    sign_in(driver, member.token)
    return member


@pytest.fixture(scope="session")
def books_api() -> BooksApi:
    """Catalog reads, as a signed-out visitor."""
    return BooksApi(ApiClient())
