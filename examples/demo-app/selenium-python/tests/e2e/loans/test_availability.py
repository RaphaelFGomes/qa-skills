"""REQ-001 rule 4: the catalog and a book's page show how many copies are on the shelf out of the total."""

import re

import pytest
from selenium.webdriver.remote.webdriver import WebDriver

from support.api.books import BooksApi
from support.data import load
from support.pages.book_page import BookPage
from support.pages.catalog_page import CatalogPage
from support.seed import Member, Seed

DATA = load("loans/availability.json")

pytestmark = pytest.mark.e2e


def test_1_shows_copies_on_the_shelf_out_of_the_total_on_every_card(
    driver: WebDriver, books_api: BooksApi
) -> None:
    it1 = DATA["scenarios"]["it1"]

    shown = CatalogPage(driver).open().availability_by_book()

    for book_id, text in shown.items():
        match = re.fullmatch(it1["availabilityPattern"], text)
        assert match, f"{book_id} shows {text!r}"
        on_shelf, total = int(match["onShelf"]), int(match["total"])
        assert total == books_api.get_book(book_id)["copies"], f"{book_id} shows {text!r}"
        assert on_shelf <= total, f"{book_id} shows {text!r}"


def test_2_shows_one_copy_fewer_after_a_borrow_and_one_more_after_the_return(
    seed: Seed, member: Member, driver: WebDriver
) -> None:
    it2 = DATA["scenarios"]["it2"]
    book = seed.book(it2["book"])
    catalog, page = CatalogPage(driver), BookPage(driver)
    assert catalog.open(search=book["title"]).availability(book["id"]) == it2["beforeBorrow"]
    assert page.open(book["id"]).availability() == it2["beforeBorrow"]

    loan = seed.loan(member, book)

    assert catalog.open(search=book["title"]).availability(book["id"]) == it2["afterBorrow"]
    assert page.open(book["id"]).availability() == it2["afterBorrow"]

    seed.return_loan(member, loan)

    assert catalog.open(search=book["title"]).availability(book["id"]) == it2["afterReturn"]
    assert page.open(book["id"]).availability() == it2["afterReturn"]
