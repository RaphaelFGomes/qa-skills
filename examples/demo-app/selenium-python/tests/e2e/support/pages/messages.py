from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.support import expected_conditions as EC

from support.waits import text_of, wait


class Messages:
    """The status line and the alert every page shows above its content."""

    TOAST = (By.CSS_SELECTOR, "[data-testid='toast']")
    ALERT = (By.CSS_SELECTOR, "[data-testid='alert']")

    def __init__(self, driver: WebDriver) -> None:
        self.driver = driver

    def wait_for_answer(self) -> None:
        """Waits for the page to answer an action: a status once it has reloaded, or an alert in place.

        Every action hides both messages when it starts, so neither can be left over from before.
        """
        wait(self.driver).until(
            EC.any_of(EC.visibility_of_element_located(self.TOAST), EC.visibility_of_element_located(self.ALERT))
        )

    def alert(self, expected: str | None = None) -> str:
        """The alert's text; with `expected`, waits for it to read that first."""
        return text_of(self.driver, self.ALERT, expected)
