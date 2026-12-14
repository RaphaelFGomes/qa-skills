"""REQ-001 non-functional: every page works with a keyboard alone (WCAG 2.2 AA, keyboard operable)."""

from collections.abc import Callable
from typing import Any

import pytest
from selenium.webdriver.remote.webdriver import WebDriver

from support import keyboard
from support.data import load
from support.pages.book_page import BookPage
from support.pages.catalog_page import CatalogPage
from support.pages.loans_page import LoansPage
from support.seed import Member, Seed

DATA = load("loans/keyboard.json")

pytestmark = pytest.mark.e2e

PAGES = [
    pytest.param(lambda driver, book: CatalogPage(driver).open(), id="the catalog"),
    pytest.param(lambda driver, book: BookPage(driver).open(book["id"]), id="a book's page"),
    pytest.param(lambda driver, book: LoansPage(driver).open(), id="My loans"),
]


@pytest.fixture
def member_owing_a_fine(seed: Seed, member: Member) -> Member:
    """The test's signed-in member, owing a small fine, so My loans also offers 'Pay fines'."""
    late = DATA["scope"]["lateLoan"]
    seed.return_loan(member, seed.loan(member, seed.book(late["book"]), age_days=late["ageDays"]))
    return member


@pytest.mark.parametrize("open_page", PAGES)
def test_1_reaches_every_link_and_button_with_tab_and_shift_tab_without_trapping_focus(
    seed: Seed,
    member_owing_a_fine: Member,
    driver: WebDriver,
    open_page: Callable[[WebDriver, dict[str, Any]], object],
) -> None:
    book = seed.book(DATA["scenarios"]["it1"]["book"])
    seed.loan(member_owing_a_fine, book)
    open_page(driver, book)
    controls = keyboard.controls(driver)

    forward = keyboard.walk(driver)
    backward = keyboard.walk(driver, backwards=True)

    assert not forward.trapped, "Tab stopped moving the focus before it left the page"
    assert forward.missed(controls) == []
    assert not backward.trapped, "Shift+Tab stopped moving the focus before it left the page"
    assert backward.missed(controls) == []


def test_2_borrows_renews_returns_and_pays_fines_with_the_keyboard_alone(
    seed: Seed, member_owing_a_fine: Member, driver: WebDriver
) -> None:
    it2 = DATA["scenarios"]["it2"]
    keys = it2["keys"]
    book = seed.book(it2["book"])
    catalog = CatalogPage(driver).open(search=book["title"])

    keyboard.operate(driver, catalog.borrow_button(book["id"]), keys["borrow"])
    loans = LoansPage(driver).open()
    assert book["title"] in loans.titles()

    row = loans.row(book["title"])
    keyboard.operate(driver, row.renew_button, keys["renew"])
    assert row.renewals_left(it2["renewalsLeftAfterRenewal"]) == it2["renewalsLeftAfterRenewal"]

    keyboard.operate(driver, row.return_button, keys["return"])
    assert book["title"] not in loans.titles()

    keyboard.operate(driver, loans.PAY_FINES, keys["payFines"])
    assert loans.fines_total(it2["owedAfterPaying"]) == it2["owedAfterPaying"]
