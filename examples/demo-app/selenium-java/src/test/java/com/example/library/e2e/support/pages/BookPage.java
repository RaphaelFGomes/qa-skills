package com.example.library.e2e.support.pages;

import com.example.library.e2e.support.Env;
import com.example.library.e2e.support.Keyboard;
import com.example.library.e2e.support.Waits;
import org.openqa.selenium.By;
import org.openqa.selenium.Keys;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.support.ui.ExpectedConditions;

/** A book's page: its details, its availability and its Borrow button. */
public final class BookPage {
    private static final By DETAIL = By.cssSelector("[data-testid='book-detail']");
    private static final By AVAILABILITY = By.cssSelector("[data-testid='book-detail'] [data-testid='availability']");
    private static final By BORROW = By.cssSelector("[data-testid='book-detail'] [data-testid='borrow-button']");

    private final WebDriver driver;

    public BookPage(WebDriver driver) {
        this.driver = driver;
    }

    public BookPage open(String bookId) {
        driver.get(Env.baseUrl() + "/books/" + bookId);
        Waits.on(driver).until(ExpectedConditions.visibilityOfElementLocated(DETAIL));
        return this;
    }

    /** The availability, for example "2 of 3 available". */
    public String availability() {
        return Waits.textOf(driver, AVAILABILITY);
    }

    /** Waits for the availability to become {@code expected}; returns the actual text. */
    public String waitForAvailability(String expected) {
        return Waits.textOf(driver, AVAILABILITY, expected);
    }

    public BookPage borrow() {
        Waits.on(driver).until(ExpectedConditions.elementToBeClickable(BORROW)).click();
        return this;
    }

    /** Tabs to the Borrow button and presses {@code key}, without the mouse. */
    public BookPage borrowWithKey(Keys key) {
        Keyboard keyboard = new Keyboard(driver);
        keyboard.tabTo(BORROW);
        keyboard.press(key);
        return this;
    }
}
