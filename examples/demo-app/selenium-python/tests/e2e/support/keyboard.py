"""A page driven with the keyboard alone: Tab and Shift+Tab walks, and Enter or Space on a control."""

from dataclasses import dataclass

from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support import expected_conditions as EC

from support.pages.messages import Messages
from support.waits import Locator, wait

KEYS = {"Enter": Keys.ENTER, "Space": Keys.SPACE}
BODY = (By.TAG_NAME, "body")
CONTROLS = (By.CSS_SELECTOR, "a[href], button:not([disabled])")
FOCUSABLE = (By.CSS_SELECTOR, "a[href], button, input, select, textarea, [tabindex]")


@dataclass
class FocusWalk:
    """The elements the focus moved to, in order, until it left the page."""

    focused: list[WebElement]
    trapped: bool  # a key press left the focus where it was, or the focus never left the page

    def missed(self, controls: list[WebElement]) -> list[str]:
        """The controls the walk never reached, described for the failure message."""
        return [describe(control) for control in controls if control not in self.focused]


def controls(driver: WebDriver) -> list[WebElement]:
    """Every link and every enabled button on the page. Browsers never focus a disabled button."""
    return driver.find_elements(*CONTROLS)


def walk(driver: WebDriver, backwards: bool = False) -> FocusWalk:
    """Presses Tab, or Shift+Tab, until the focus leaves the page or comes back round to where it began."""
    body = driver.find_element(*BODY)
    focused: list[WebElement] = []
    for _ in range(_presses_to_go_round(driver)):
        _tab(driver, backwards)
        active = driver.switch_to.active_element
        if active == body:  # nothing on the page has the focus: it left the page, or has not entered it yet
            if focused:
                return FocusWalk(focused, trapped=False)
            continue
        if focused and active == focused[-1]:
            return FocusWalk(focused, trapped=True)
        if focused and active == focused[0]:
            return FocusWalk(focused, trapped=False)
        focused.append(active)
    return FocusWalk(focused, trapped=True)


def operate(driver: WebDriver, locator: Locator, key: str) -> None:
    """Tabs to the control and presses `key` ("Enter" or "Space") on it, then waits for the page's answer.

    Raises TimeoutException when Tab goes round the whole page without reaching the control.
    """
    target = wait(driver).until(EC.visibility_of_element_located(locator))
    for _ in range(_presses_to_go_round(driver)):
        _tab(driver)
        if driver.switch_to.active_element == target:
            ActionChains(driver).send_keys(KEYS[key]).perform()
            Messages(driver).wait_for_answer()
            return
    raise TimeoutException(f"Tab never reached {describe(target)}")


def describe(element: WebElement) -> str:
    return f"<{element.tag_name}> {element.accessible_name!r}"


def _tab(driver: WebDriver, backwards: bool = False) -> None:
    keys = ActionChains(driver)
    if backwards:
        keys.key_down(Keys.SHIFT).send_keys(Keys.TAB).key_up(Keys.SHIFT)
    else:
        keys.send_keys(Keys.TAB)
    keys.perform()


def _presses_to_go_round(driver: WebDriver) -> int:
    """One press per element that could take the focus, plus a few to leave the page and come back."""
    return len(driver.find_elements(*FOCUSABLE)) + 5
