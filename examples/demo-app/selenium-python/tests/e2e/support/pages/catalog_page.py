from typing import Self
from urllib.parse import urlencode

from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.support import expected_conditions as EC

from support.env import base_url
from support.pages.messages import Messages
from support.waits import Locator, text_of, wait


class CatalogPage:
    """The catalog: the search form, then one card per book with its availability and Borrow button."""

    RESULTS_COUNT = (By.CSS_SELECTOR, "[data-testid='results-count']")
    CARDS = (By.CSS_SELECTOR, "[data-testid='book-card']")
    CARD_AVAILABILITY = (By.CSS_SELECTOR, "[data-testid='availability']")

    def __init__(self, driver: WebDriver) -> None:
        self.driver = driver
        self.messages = Messages(driver)

    def open(self, search: str | None = None) -> Self:
        """The catalog's first page; with `search`, the results the search box gives for it."""
        query = f"?{urlencode({'q': search})}" if search else ""
        self.driver.get(f"{base_url()}/{query}")
        wait(self.driver).until(EC.visibility_of_element_located(self.RESULTS_COUNT))
        return self

    def availability(self, book_id: str, expected: str | None = None) -> str:
        """The card's 'N of M available' line; with `expected`, waits for it to read that first."""
        return text_of(self.driver, _in_card(book_id, "availability"), expected)

    def availability_by_book(self) -> dict[str, str]:
        """Every card's 'N of M available' line, by book id."""
        cards = wait(self.driver).until(EC.visibility_of_all_elements_located(self.CARDS))
        return {
            card.get_dom_attribute("data-book-id"): card.find_element(*self.CARD_AVAILABILITY).text
            for card in cards
        }

    def borrow_button(self, book_id: str) -> Locator:
        return _in_card(book_id, "borrow-button")

    def can_borrow(self, book_id: str) -> bool:
        """Whether the card's Borrow button is enabled."""
        button = wait(self.driver).until(EC.visibility_of_element_located(self.borrow_button(book_id)))
        return button.is_enabled()

    def borrow(self, book_id: str) -> Self:
        """Clicks Borrow on the card, then waits for the page's answer."""
        wait(self.driver).until(EC.element_to_be_clickable(self.borrow_button(book_id))).click()
        self.messages.wait_for_answer()
        return self


def _in_card(book_id: str, test_id: str) -> Locator:
    return (By.CSS_SELECTOR, f"[data-testid='book-card'][data-book-id='{book_id}'] [data-testid='{test_id}']")
