package com.example.library.e2e.support.pages;

import com.example.library.e2e.support.Env;
import com.example.library.e2e.support.Keyboard;
import com.example.library.e2e.support.Waits;
import java.time.LocalDate;
import java.util.List;
import org.openqa.selenium.By;
import org.openqa.selenium.Keys;
import org.openqa.selenium.TimeoutException;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.WebElement;
import org.openqa.selenium.support.ui.ExpectedConditions;

/** My loans: today's date, the unpaid fines with "Pay fines", and the books on loan with Renew and Return. */
public final class MyLoansPage {
    private static final By TODAY = By.cssSelector("[data-testid='today']");
    private static final By FINES_TOTAL = By.cssSelector("[data-testid='fines-total']");
    private static final By PAY_FINES = By.cssSelector("[data-testid='pay-fines-button']");
    private static final By ROWS = By.cssSelector("[data-testid='loan-row']");
    private static final By TITLE = By.cssSelector("[data-testid='loan-title']");
    private static final By DUE_DATE = By.cssSelector("[data-testid='loan-due-date']");
    private static final By OVERDUE = By.cssSelector("[data-testid='overdue-badge']");
    private static final By ON_TIME = By.cssSelector("[data-testid='on-time-badge']");
    private static final By RENEWALS_LEFT = By.cssSelector("[data-testid='renewals-left']");
    private static final String ROW = "[data-testid='loan-row'][data-loan-id='%s']";

    private final WebDriver driver;

    public MyLoansPage(WebDriver driver) {
        this.driver = driver;
    }

    public MyLoansPage open() {
        driver.get(Env.baseUrl() + "/loans");
        Waits.on(driver).until(ExpectedConditions.visibilityOfElementLocated(TODAY));
        return this;
    }

    /** The date the app counts as today, as the page shows it ("Today is ..."). */
    public LocalDate today() {
        return LocalDate.parse(Waits.textOf(driver, TODAY));
    }

    /** The unpaid fines, for example "5.00". */
    public String finesTotal() {
        return Waits.textOf(driver, FINES_TOTAL);
    }

    /** Waits for the unpaid fines to become {@code expected}; returns the actual text. */
    public String waitForFinesTotal(String expected) {
        return Waits.textOf(driver, FINES_TOTAL, expected);
    }

    public MyLoansPage payFines() {
        click(PAY_FINES);
        return this;
    }

    public MyLoansPage payFinesWithKey(Keys key) {
        pressOn(PAY_FINES, key);
        return this;
    }

    /** Every row of the loans table, top to bottom; empty when no book is on loan. */
    public List<LoanRow> rows() {
        return driver.findElements(ROWS).stream().map(MyLoansPage::read).toList();
    }

    /** One loan's row. */
    public LoanRow row(String loanId) {
        return read(Waits.on(driver).until(ExpectedConditions.visibilityOfElementLocated(rowOf(loanId))));
    }

    public MyLoansPage renew(String loanId) {
        click(inRow(loanId, "renew-button"));
        return this;
    }

    public MyLoansPage renewWithKey(String loanId, Keys key) {
        pressOn(inRow(loanId, "renew-button"), key);
        return this;
    }

    public MyLoansPage returnBook(String loanId) {
        click(inRow(loanId, "return-button"));
        return this;
    }

    public MyLoansPage returnWithKey(String loanId, Keys key) {
        pressOn(inRow(loanId, "return-button"), key);
        return this;
    }

    /** Waits for a loan's due date to become {@code expected}; returns the actual text. */
    public String waitForDueDate(String loanId, String expected) {
        return Waits.textOf(driver, inRow(loanId, "loan-due-date"), expected);
    }

    /** Waits for a loan's row to leave the table, then returns the rows still listed. */
    public List<LoanRow> waitForRowToGo(String loanId) {
        try {
            Waits.on(driver).until(ExpectedConditions.invisibilityOfElementLocated(rowOf(loanId)));
        } catch (TimeoutException e) {
            // the test's assertion reports the rows still listed
        }
        return rows();
    }

    private void click(By button) {
        Waits.on(driver).until(ExpectedConditions.elementToBeClickable(button)).click();
    }

    /** Tabs to the button and presses {@code key}, without the mouse. */
    private void pressOn(By button, Keys key) {
        Keyboard keyboard = new Keyboard(driver);
        keyboard.tabTo(button);
        keyboard.press(key);
    }

    private static By rowOf(String loanId) {
        return By.cssSelector(ROW.formatted(loanId));
    }

    private static By inRow(String loanId, String testId) {
        return By.cssSelector(ROW.formatted(loanId) + " [data-testid='" + testId + "']");
    }

    private static LoanRow read(WebElement row) {
        List<WebElement> overdue = row.findElements(OVERDUE);
        String status = overdue.isEmpty() ? row.findElement(ON_TIME).getText() : overdue.get(0).getText();
        return new LoanRow(row.getDomAttribute("data-loan-id"), row.findElement(TITLE).getText(),
                row.findElement(DUE_DATE).getText(), status, row.findElement(RENEWALS_LEFT).getText());
    }

    /** One row of the loans table, as the member sees it. */
    public record LoanRow(String loanId, String title, String dueOn, String status, String renewalsLeft) {}
}
