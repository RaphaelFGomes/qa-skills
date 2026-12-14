from datetime import date
from typing import Self

from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.support import expected_conditions as EC

from support.env import base_url
from support.pages.messages import Messages
from support.waits import text_of, wait


class LoanRow:
    """One row of My loans, found by its book's title.

    The locators are looked up again on every use, so the row keeps working after an action reloads the page.
    """

    def __init__(self, driver: WebDriver, title: str) -> None:
        self.driver = driver
        self.messages = Messages(driver)
        row = f"//tr[@data-testid='loan-row'][td[@data-testid='loan-title'][normalize-space()='{title}']]"
        self.due_date_cell = (By.XPATH, f"{row}/td[@data-testid='loan-due-date']")
        self.renewals_left_cell = (By.XPATH, f"{row}/td[@data-testid='renewals-left']")
        self.status_badge = (By.XPATH, f"{row}//span[@data-testid='overdue-badge' or @data-testid='on-time-badge']")
        self.renew_button = (By.XPATH, f"{row}//button[@data-testid='renew-button']")
        self.return_button = (By.XPATH, f"{row}//button[@data-testid='return-button']")

    def due_date(self, expected: str | None = None) -> str:
        return text_of(self.driver, self.due_date_cell, expected)

    def renewals_left(self, expected: str | None = None) -> str:
        return text_of(self.driver, self.renewals_left_cell, expected)

    def status(self) -> str:
        """The status badge: 'Overdue by N days' or 'On time'."""
        return text_of(self.driver, self.status_badge)

    def renew(self) -> Self:
        """Clicks Renew, then waits for the page's answer."""
        wait(self.driver).until(EC.element_to_be_clickable(self.renew_button)).click()
        self.messages.wait_for_answer()
        return self

    def return_book(self) -> Self:
        """Clicks Return, then waits for the page's answer."""
        wait(self.driver).until(EC.element_to_be_clickable(self.return_button)).click()
        self.messages.wait_for_answer()
        return self


class LoansPage:
    """My loans: today's date, the member's fines, and one row per book on loan, earliest due date first."""

    TODAY = (By.CSS_SELECTOR, "[data-testid='today']")
    FINES_TOTAL = (By.CSS_SELECTOR, "[data-testid='fines-total']")
    PAY_FINES = (By.CSS_SELECTOR, "[data-testid='pay-fines-button']")
    LOAN_COUNT = (By.CSS_SELECTOR, "[data-testid='loan-count']")
    ROWS = (By.CSS_SELECTOR, "[data-testid='loan-row']")
    ROW_TITLE = (By.CSS_SELECTOR, "[data-testid='loan-title']")
    ROW_DUE_DATE = (By.CSS_SELECTOR, "[data-testid='loan-due-date']")
    ROW_RENEWALS_LEFT = (By.CSS_SELECTOR, "[data-testid='renewals-left']")

    def __init__(self, driver: WebDriver) -> None:
        self.driver = driver
        self.messages = Messages(driver)

    def open(self) -> Self:
        self.driver.get(f"{base_url()}/loans")
        wait(self.driver).until(EC.visibility_of_element_located(self.TODAY))
        return self

    def today(self) -> date:
        """The date the library counts as today, as the page states it ("Today is ...")."""
        stated = wait(self.driver).until(EC.visibility_of_element_located(self.TODAY))
        return date.fromisoformat(stated.get_dom_attribute("datetime"))

    def fines_total(self, expected: str | None = None) -> str:
        """The unpaid fines; with `expected`, waits for the amount to read that first."""
        return text_of(self.driver, self.FINES_TOTAL, expected)

    def pay_fines(self) -> Self:
        """Clicks Pay fines, then waits for the page's answer."""
        wait(self.driver).until(EC.element_to_be_clickable(self.PAY_FINES)).click()
        self.messages.wait_for_answer()
        return self

    def loan_count(self) -> str:
        """The '(N of 3)' count in the 'Books on loan' heading."""
        return text_of(self.driver, self.LOAN_COUNT)

    def titles(self) -> list[str]:
        """The titles of the books on loan, top to bottom."""
        return [row.find_element(*self.ROW_TITLE).text for row in self.driver.find_elements(*self.ROWS)]

    def rows(self) -> list[dict[str, str]]:
        """Each book on loan, top to bottom, with the due date and renewals left the table shows."""
        return [
            {
                "title": row.find_element(*self.ROW_TITLE).text,
                "dueOn": row.find_element(*self.ROW_DUE_DATE).text,
                "renewalsLeft": row.find_element(*self.ROW_RENEWALS_LEFT).text,
            }
            for row in self.driver.find_elements(*self.ROWS)
        ]

    def row(self, title: str) -> LoanRow:
        return LoanRow(self.driver, title)
