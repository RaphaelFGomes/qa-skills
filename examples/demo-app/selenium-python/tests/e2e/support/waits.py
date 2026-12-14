"""Explicit waits, the only kind this suite uses: the implicit wait stays at 0."""

from selenium.common.exceptions import StaleElementReferenceException, TimeoutException
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.wait import WebDriverWait

Locator = tuple[str, str]
TIMEOUT = 10.0


def wait(driver: WebDriver, timeout: float = TIMEOUT) -> WebDriverWait:
    return WebDriverWait(driver, timeout, ignored_exceptions=(StaleElementReferenceException,))


def text_of(driver: WebDriver, locator: Locator, expected: str | None = None) -> str:
    """The element's text once it is visible. With `expected`, first waits until the text equals it.

    Returns the actual text, so the test's assertion reports the real value when it never got there.
    """
    element = wait(driver).until(EC.visibility_of_element_located(locator))
    if expected is None:
        return element.text
    try:
        wait(driver).until(lambda d: d.find_element(*locator).text == expected)
    except TimeoutException:
        pass  # the assertion in the test reports the actual text
    return driver.find_element(*locator).text
