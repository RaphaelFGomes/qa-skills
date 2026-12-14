package com.example.library.e2e.support.pages;

import com.example.library.e2e.support.Env;
import com.example.library.e2e.support.Waits;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.openqa.selenium.By;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.WebElement;
import org.openqa.selenium.support.ui.ExpectedConditions;

/** The catalog: book cards with their availability and Borrow button, 20 to a page. */
public final class CatalogPage {
    private static final By RESULTS_COUNT = By.cssSelector("[data-testid='results-count']");
    private static final By BOOK_CARDS = By.cssSelector("[data-testid='book-card']");
    private static final By AVAILABILITY = By.cssSelector("[data-testid='availability']");
    private static final By NEXT_PAGE_LINK = By.cssSelector("a[data-testid='pagination-next']");
    private static final By PAGE_INDICATOR = By.cssSelector("[data-testid='page-indicator']");
    private static final String CARD = "[data-testid='book-card'][data-book-id='%s']";

    private final WebDriver driver;

    public CatalogPage(WebDriver driver) {
        this.driver = driver;
    }

    /** The first page of the whole catalog. */
    public CatalogPage open() {
        return openAt("/");
    }

    /** The catalog searched by title or author, as the search box does it. */
    public CatalogPage search(String query) {
        return openAt("/?q=" + URLEncoder.encode(query, StandardCharsets.UTF_8));
    }

    /** One book's availability, for example "2 of 3 available". */
    public String availabilityOf(String bookId) {
        return Waits.textOf(driver, inCard(bookId, "availability"));
    }

    /** Waits for one book's availability to become {@code expected}; returns the actual text. */
    public String waitForAvailabilityOf(String bookId, String expected) {
        return Waits.textOf(driver, inCard(bookId, "availability"), expected);
    }

    public CatalogPage borrow(String bookId) {
        Waits.on(driver).until(ExpectedConditions.elementToBeClickable(inCard(bookId, "borrow-button"))).click();
        return this;
    }

    /**
     * The availability of every book, by book id, read page by page with Next until the last
     * page (or until a page shows no book that was not seen on an earlier one).
     */
    public Map<String, String> availabilityOfEveryBook() {
        Map<String, String> shown = new LinkedHashMap<>();
        boolean newBooks = true;
        while (newBooks) {
            int seen = shown.size();
            for (WebElement card : driver.findElements(BOOK_CARDS)) {
                shown.put(card.getDomAttribute("data-book-id"), card.findElement(AVAILABILITY).getText());
            }
            List<WebElement> next = driver.findElements(NEXT_PAGE_LINK);
            newBooks = shown.size() > seen && !next.isEmpty();
            if (newBooks) {
                WebElement indicator = driver.findElement(PAGE_INDICATOR);
                next.get(0).click();
                Waits.on(driver).until(ExpectedConditions.stalenessOf(indicator));
                Waits.on(driver).until(ExpectedConditions.visibilityOfElementLocated(RESULTS_COUNT));
            }
        }
        return shown;
    }

    private CatalogPage openAt(String path) {
        driver.get(Env.baseUrl() + path);
        Waits.on(driver).until(ExpectedConditions.visibilityOfElementLocated(RESULTS_COUNT));
        return this;
    }

    private static By inCard(String bookId, String testId) {
        return By.cssSelector(CARD.formatted(bookId) + " [data-testid='" + testId + "']");
    }
}
