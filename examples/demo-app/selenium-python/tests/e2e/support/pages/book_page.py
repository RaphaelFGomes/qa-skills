from typing import Self
from urllib.parse import quote

from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.support import expected_conditions as EC

from support.env import base_url
from support.pages.messages import Messages
from support.waits import text_of, wait


class BookPage:
    """One book's page: its details, availability and Borrow button."""

    DETAIL = (By.CSS_SELECTOR, "[data-testid='book-detail']")
    AVAILABILITY = (By.CSS_SELECTOR, "[data-testid='book-detail'] [data-testid='availability']")
    BORROW = (By.CSS_SELECTOR, "[data-testid='book-detail'] [data-testid='borrow-button']")

    def __init__(self, driver: WebDriver) -> None:
        self.driver = driver
        self.messages = Messages(driver)

    def open(self, book_id: str) -> Self:
        self.driver.get(f"{base_url()}/books/{quote(book_id, safe='')}")
        wait(self.driver).until(EC.visibility_of_element_located(self.DETAIL))
        return self

    def availability(self, expected: str | None = None) -> str:
        """The 'N of M available' line; with `expected`, waits for it to read that first."""
        return text_of(self.driver, self.AVAILABILITY, expected)

    def borrow(self) -> Self:
        """Clicks Borrow, then waits for the page's answer."""
        wait(self.driver).until(EC.element_to_be_clickable(self.BORROW)).click()
        self.messages.wait_for_answer()
        return self
