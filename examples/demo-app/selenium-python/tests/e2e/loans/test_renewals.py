"""REQ-001 rule 5: renewing a loan once from My loans, and why a renewal is refused."""

from datetime import date, timedelta
from typing import Any

import pytest
from selenium.webdriver.remote.webdriver import WebDriver

from support.data import load
from support.pages.loans_page import LoansPage
from support.seed import Member, Seed

DATA = load("loans/renewals.json")

pytestmark = pytest.mark.e2e


def test_1_renews_a_loan_to_14_days_after_its_due_date(seed: Seed, member: Member, driver: WebDriver) -> None:
    it1 = DATA["scenarios"]["it1"]
    book = seed.book(it1["book"])
    seed.loan(member, book)
    row = LoansPage(driver).open().row(book["title"])
    due_before = date.fromisoformat(row.due_date())
    assert row.renewals_left() == it1["renewalsLeftBefore"]

    row.renew()

    due_after = (due_before + timedelta(days=DATA["scope"]["renewalDays"])).isoformat()
    assert row.due_date(due_after) == due_after
    assert row.renewals_left(it1["renewalsLeftAfter"]) == it1["renewalsLeftAfter"]


@pytest.mark.parametrize("row", DATA["scenarios"]["it2"], ids=lambda row: row["case"])
def test_2_shows_why_a_renewal_is_refused_and_keeps_the_loan_unchanged(
    seed: Seed, member: Member, driver: WebDriver, row: dict[str, Any]
) -> None:
    book = seed.book(row["book"])
    seed.loan(member, book, renewals=row["loan"]["renewals"], age_days=row["loan"]["ageDays"])
    loans = LoansPage(driver).open()
    loan = loans.row(book["title"])
    due_before, renewals_left_before = loan.due_date(), loan.renewals_left()

    loan.renew()

    assert loans.messages.alert(row["expectedAlert"]) == row["expectedAlert"]
    loans.open()  # the server's state, not the page's
    assert loan.due_date() == due_before
    assert loan.renewals_left() == renewals_left_before
