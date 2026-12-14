"""REQ-001 rule 8: My loans lists the books on loan, earliest due date first, and marks overdue ones."""

from datetime import timedelta

import pytest
from selenium.webdriver.remote.webdriver import WebDriver

from support.data import load
from support.pages.loans_page import LoansPage
from support.seed import Member, Seed

DATA = load("loans/my_loans.json")

pytestmark = pytest.mark.e2e


def test_1_lists_the_books_on_loan_earliest_due_date_first(
    seed: Seed, member: Member, driver: WebDriver
) -> None:
    it1 = DATA["scenarios"]["it1"]
    for loan in it1["loans"]:
        seed.loan(member, seed.book(loan["book"]), renewals=loan["renewals"], age_days=loan["ageDays"])

    loans = LoansPage(driver).open()

    today = loans.today()
    expected = [
        {
            "title": row["title"],
            "dueOn": (today + timedelta(days=row["dueInDays"])).isoformat(),
            "renewalsLeft": row["renewalsLeft"],
        }
        for row in it1["expectedRows"]
    ]
    assert loans.rows() == expected


def test_2_marks_an_overdue_loan_with_its_days_late_and_a_loan_due_today_as_on_time(
    seed: Seed, member: Member, driver: WebDriver
) -> None:
    it2 = DATA["scenarios"]["it2"]
    for loan in it2["loans"]:
        seed.loan(member, seed.book(loan["book"]), renewals=loan["renewals"], age_days=loan["ageDays"])

    loans = LoansPage(driver).open()

    for loan in it2["loans"]:
        assert loans.row(loan["book"]["title"]).status() == loan["status"]
