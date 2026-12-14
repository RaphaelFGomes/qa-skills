"""REQ-001 rules 6 and 7: returning a book from My loans, and paying the fines that block borrowing."""

import pytest
from selenium.webdriver.remote.webdriver import WebDriver

from support.data import load
from support.pages.book_page import BookPage
from support.pages.catalog_page import CatalogPage
from support.pages.loans_page import LoansPage
from support.seed import Member, Seed

DATA = load("loans/returns_and_fines.json")

pytestmark = pytest.mark.e2e


def test_1_returns_a_book_and_puts_its_copy_back_on_the_shelf(
    seed: Seed, member: Member, driver: WebDriver
) -> None:
    it1 = DATA["scenarios"]["it1"]
    book = seed.book(it1["book"])
    seed.loan(member, book)
    assert BookPage(driver).open(book["id"]).availability() == it1["availableBefore"]
    loans = LoansPage(driver).open()

    loans.row(book["title"]).return_book()

    assert book["title"] not in loans.titles()
    assert BookPage(driver).open(book["id"]).availability() == it1["availableAfter"]


def test_2_lets_a_blocked_member_borrow_again_right_after_paying_the_fines(
    seed: Seed, member: Member, driver: WebDriver
) -> None:
    it2 = DATA["scenarios"]["it2"]
    late = it2["lateLoan"]
    seed.return_loan(member, seed.loan(member, seed.book(late["book"]), age_days=late["ageDays"]))
    book = seed.book(it2["book"])

    catalog = CatalogPage(driver).open(search=book["title"]).borrow(book["id"])
    assert catalog.messages.alert(it2["blockedAlert"]) == it2["blockedAlert"]

    loans = LoansPage(driver).open().pay_fines()
    assert loans.fines_total(it2["owedAfterPaying"]) == it2["owedAfterPaying"]

    CatalogPage(driver).open(search=book["title"]).borrow(book["id"])
    assert book["title"] in LoansPage(driver).open().titles()
