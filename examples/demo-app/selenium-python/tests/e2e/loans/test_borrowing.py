"""REQ-001 rules 1 to 3: borrowing from the catalog or a book's page, and why a borrow is refused."""

from datetime import timedelta
from typing import Any

import pytest
from selenium.webdriver.remote.webdriver import WebDriver

from support.data import load
from support.pages.book_page import BookPage
from support.pages.catalog_page import CatalogPage
from support.pages.loans_page import LoansPage
from support.seed import Member, Seed

DATA = load("loans/borrowing.json")

pytestmark = pytest.mark.e2e


def test_1_borrows_a_book_from_the_catalog_and_lists_it_in_my_loans(
    seed: Seed, member: Member, driver: WebDriver
) -> None:
    it1 = DATA["scenarios"]["it1"]
    book = seed.book(it1["book"])
    catalog = CatalogPage(driver).open(search=book["title"])
    assert catalog.availability(book["id"]) == it1["availableBefore"]

    catalog.borrow(book["id"])

    assert catalog.availability(book["id"], it1["availableAfter"]) == it1["availableAfter"]
    loans = LoansPage(driver).open()
    due_on = loans.today() + timedelta(days=DATA["scope"]["loanDays"])
    assert loans.row(book["title"]).due_date() == due_on.isoformat()
    assert loans.row(book["title"]).renewals_left() == it1["renewalsLeft"]


def test_2_borrows_a_book_from_its_page_and_lists_it_in_my_loans(
    seed: Seed, member: Member, driver: WebDriver
) -> None:
    it2 = DATA["scenarios"]["it2"]
    book = seed.book(it2["book"])
    page = BookPage(driver).open(book["id"])
    assert page.availability() == it2["availableBefore"]

    page.borrow()

    assert page.availability(it2["availableAfter"]) == it2["availableAfter"]
    loans = LoansPage(driver).open()
    due_on = loans.today() + timedelta(days=DATA["scope"]["loanDays"])
    assert loans.row(book["title"]).due_date() == due_on.isoformat()


@pytest.mark.parametrize("row", DATA["scenarios"]["it3"], ids=lambda row: row["case"])
def test_3_shows_why_the_catalog_refuses_a_borrow_and_adds_no_loan(
    seed: Seed, member: Member, driver: WebDriver, row: dict[str, Any]
) -> None:
    books = {key: seed.book(book) for key, book in row["books"].items()}
    for key in row["onLoan"]:
        seed.loan(member, books[key])
    wanted = books[row["borrow"]]

    catalog = CatalogPage(driver).open(search=wanted["title"]).borrow(wanted["id"])

    assert catalog.messages.alert(row["expectedAlert"]) == row["expectedAlert"]
    loans = LoansPage(driver).open()
    assert loans.loan_count() == row["expectedLoanCount"]
    assert sorted(loans.titles()) == sorted(books[key]["title"] for key in row["onLoan"])


def test_4_disables_borrow_when_no_copy_is_on_the_shelf(
    seed: Seed, member: Member, driver: WebDriver
) -> None:
    it4 = DATA["scenarios"]["it4"]
    book = seed.book(it4["book"])
    seed.loan(seed.member(it4["otherMember"]), book)  # the only copy goes to another member

    catalog = CatalogPage(driver).open(search=book["title"])

    assert catalog.availability(book["id"]) == it4["availability"]
    assert not catalog.can_borrow(book["id"])
