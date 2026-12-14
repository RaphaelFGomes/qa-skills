package com.example.library.e2e.support;

import java.time.Duration;
import org.openqa.selenium.By;
import org.openqa.selenium.StaleElementReferenceException;
import org.openqa.selenium.TimeoutException;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.support.ui.ExpectedConditions;
import org.openqa.selenium.support.ui.WebDriverWait;

/** Explicit waits, the only way these tests wait: no sleeps, and no implicit wait is ever set. */
public final class Waits {
    private static final Duration TIMEOUT = Duration.ofSeconds(10);

    private Waits() {}

    public static WebDriverWait on(WebDriver driver) {
        WebDriverWait wait = new WebDriverWait(driver, TIMEOUT);
        wait.ignoring(StaleElementReferenceException.class);
        return wait;
    }

    /** The element's text once it is visible. */
    public static String textOf(WebDriver driver, By locator) {
        return on(driver).until(ExpectedConditions.visibilityOfElementLocated(locator)).getText();
    }

    /**
     * Waits until the element's text equals {@code expected}, then returns the actual text, so the
     * assertion in the test reports the real value when it never got there.
     */
    public static String textOf(WebDriver driver, By locator, String expected) {
        try {
            on(driver).until(ExpectedConditions.textToBe(locator, expected));
        } catch (TimeoutException e) {
            // the test's assertion reports the actual text
        }
        return driver.findElement(locator).getText();
    }
}
