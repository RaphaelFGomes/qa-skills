package com.example.library.e2e.support.pages;

import com.example.library.e2e.support.Waits;
import org.openqa.selenium.By;
import org.openqa.selenium.WebDriver;

/** The message area at the top of every page: a refused action shows its reason in the alert. */
public final class Messages {
    private static final By ALERT = By.cssSelector("[data-testid='alert']");

    private final WebDriver driver;

    public Messages(WebDriver driver) {
        this.driver = driver;
    }

    /** Waits for the alert to say {@code expected}; returns what it actually says. */
    public String waitForAlert(String expected) {
        return Waits.textOf(driver, ALERT, expected);
    }
}
