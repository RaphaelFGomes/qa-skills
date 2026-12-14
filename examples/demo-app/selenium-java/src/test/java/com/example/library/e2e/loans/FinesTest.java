package com.example.library.e2e.loans;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.library.e2e.support.BrowserExtension;
import com.example.library.e2e.support.TestData;
import com.example.library.e2e.support.TestMember;
import com.example.library.e2e.support.TestMembers;
import com.example.library.e2e.support.api.LoansApi;
import com.example.library.e2e.support.api.Sessions;
import com.example.library.e2e.support.pages.BookPage;
import com.example.library.e2e.support.pages.Messages;
import com.example.library.e2e.support.pages.MyLoansPage;
import com.example.library.e2e.support.pages.MyLoansPage.LoanRow;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.openqa.selenium.WebDriver;
import tools.jackson.databind.JsonNode;

@Tag("e2e")
@ExtendWith(BrowserExtension.class)
@DisplayName("Loans - Fines block")
class FinesTest {
    private static final JsonNode DATA = TestData.load("loans/fines.json");

    private final TestMembers members = new TestMembers();
    private WebDriver driver;

    @BeforeEach
    void useTheBrowser(WebDriver driver) {
        this.driver = driver;
    }

    @AfterEach
    void deleteTheMembers() {
        members.deleteAll();
    }

    @Test
    @DisplayName("1 - lets a member who owes 5.00 borrow again as soon as the fines are paid")
    void paysTheFinesAndBorrowsAgain() {
        JsonNode it1 = DATA.at("/scenarios/it1");
        String bookId = it1.at("/book/id").asString();
        TestMember member = members.create(it1.at("/seed/member"));
        LoansApi loans = member.loans();
        String lateLoanId = loans.postLoan(it1.at("/seed/lateLoan")).required("id").asString();
        loans.postLoanAge(lateLoanId, it1.at("/seed/lateLoanAge"));
        loans.postReturn(lateLoanId); // returned 10 days late: a fine of 5.00
        Sessions.signIn(driver, member.session());

        BookPage book = new BookPage(driver).open(bookId).borrow();
        String blockedMessage = it1.required("blockedMessage").asString();
        assertThat(new Messages(driver).waitForAlert(blockedMessage)).isEqualTo(blockedMessage);

        MyLoansPage myLoans = new MyLoansPage(driver).open();
        assertThat(myLoans.finesTotal()).isEqualTo(it1.required("finesBefore").asString());
        myLoans.payFines();
        String finesAfter = it1.required("finesAfter").asString();
        assertThat(myLoans.waitForFinesTotal(finesAfter)).isEqualTo(finesAfter);

        book.open(bookId).borrow();
        String availableAfterBorrowing = it1.required("availableAfterBorrowing").asString();
        assertThat(book.waitForAvailability(availableAfterBorrowing)).isEqualTo(availableAfterBorrowing);
        assertThat(myLoans.open().rows())
                .extracting(LoanRow::title)
                .containsExactly(it1.at("/book/title").asString());
    }
}
