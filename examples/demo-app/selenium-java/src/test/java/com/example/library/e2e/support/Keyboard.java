package com.example.library.e2e.support;

import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import org.openqa.selenium.By;
import org.openqa.selenium.Keys;
import org.openqa.selenium.NoSuchElementException;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.WebElement;
import org.openqa.selenium.interactions.Actions;
import org.openqa.selenium.support.ui.ExpectedConditions;

/** Drives the app with the keyboard alone (Tab, Shift+Tab, Enter, Space), never the mouse. */
public final class Keyboard {
    /** What a member must be able to reach: every link, and every button that can be used. */
    private static final By LINKS_AND_BUTTONS = By.cssSelector("a[href], button:not([disabled])");
    /** Everything Tab can stop on. It bounds the number of presses, so a broken page can't loop forever. */
    private static final By FOCUSABLE = By.cssSelector("a[href], button, input, select, textarea, [tabindex]");
    private static final By BODY = By.tagName("body");

    private final WebDriver driver;

    public Keyboard(WebDriver driver) {
        this.driver = driver;
    }

    public void press(CharSequence key) {
        new Actions(driver).sendKeys(key).perform();
    }

    /** Presses Tab until {@code target} has the focus; fails when Tab never gets there. */
    public void tabTo(By target) {
        WebElement element = Waits.on(driver).until(ExpectedConditions.elementToBeClickable(target));
        int limit = driver.findElements(FOCUSABLE).size() + 1;
        for (int presses = 0; presses < limit; presses++) {
            press(Keys.TAB);
            if (element.equals(driver.switchTo().activeElement())) {
                return;
            }
        }
        throw new AssertionError("Tab never reached " + describe(element) + " in " + limit + " presses");
    }

    /** Opens the page at {@code path} and presses Tab until the focus moves on past its last control. */
    public FocusWalk tabThroughPage(String path) {
        return walk(path, false);
    }

    /** Opens the page at {@code path} and presses Shift+Tab until the focus moves on past its first control. */
    public FocusWalk shiftTabThroughPage(String path) {
        return walk(path, true);
    }

    private FocusWalk walk(String path, boolean backwards) {
        driver.get(Env.baseUrl() + path);
        List<WebElement> controls = driver.findElements(LINKS_AND_BUTTONS);
        WebElement body = driver.findElement(BODY);
        int limit = driver.findElements(FOCUSABLE).size() + 3;
        String keys = backwards ? "Shift+Tab" : "Tab";
        List<WebElement> reached = new ArrayList<>();
        List<String> stuck = new ArrayList<>();
        boolean movedOn = false;
        for (int presses = 0; presses < limit && !movedOn && stuck.isEmpty(); presses++) {
            if (backwards) {
                new Actions(driver).keyDown(Keys.SHIFT).sendKeys(Keys.TAB).keyUp(Keys.SHIFT).perform();
            } else {
                press(Keys.TAB);
            }
            Optional<WebElement> focused = focusedOnPage(body);
            if (focused.isEmpty()) {
                movedOn = !reached.isEmpty(); // the focus left the page (before the first control it may start outside)
            } else if (!reached.isEmpty() && focused.get().equals(reached.get(0))) {
                movedOn = true; // the focus came round to where it started
            } else if (reached.contains(focused.get())) {
                stuck.add(keys + " came back to " + describe(focused.get()) + " before the end of the page");
            } else {
                reached.add(focused.get());
            }
        }
        if (reached.isEmpty()) {
            stuck.add(keys + " never moved the focus onto the page");
        } else if (!movedOn && stuck.isEmpty()) {
            stuck.add(keys + " was still inside the page after " + limit + " presses");
        }
        List<String> unreached = controls.stream()
                .filter(control -> !reached.contains(control))
                .map(Keyboard::describe)
                .toList();
        return new FocusWalk(unreached, stuck);
    }

    /** The element that has the focus, or empty when the focus is outside the page. */
    private Optional<WebElement> focusedOnPage(WebElement body) {
        try {
            WebElement focused = driver.switchTo().activeElement();
            return focused.equals(body) ? Optional.empty() : Optional.of(focused);
        } catch (NoSuchElementException e) {
            return Optional.empty();
        }
    }

    private static String describe(WebElement element) {
        return element.getAriaRole() + " \"" + element.getAccessibleName() + "\"";
    }

    /**
     * What one walk through a page with Tab or Shift+Tab found: the links and buttons it never
     * reached, and where the focus got stuck instead of moving on.
     */
    public record FocusWalk(List<String> unreached, List<String> stuck) {}
}
