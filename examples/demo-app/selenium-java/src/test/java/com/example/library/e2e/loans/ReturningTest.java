package com.example.library.e2e.loans;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.library.e2e.support.BrowserExtension;
import com.example.library.e2e.support.TestData;
import com.example.library.e2e.support.TestMember;
import com.example.library.e2e.support.TestMembers;
import com.example.library.e2e.support.api.Sessions;
import com.example.library.e2e.support.pages.BookPage;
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
@DisplayName("Loans - Returning")
class ReturningTest {
    private static final JsonNode DATA = TestData.load("loans/returning.json");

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
    @DisplayName("1 - returns a book from My loans: it leaves the list and its copy is back on the shelf")
    void returnsABookFromMyLoans() {
        JsonNode it1 = DATA.at("/scenarios/it1");
        String bookId = it1.at("/book/id").asString();
        TestMember member = members.create(it1.at("/seed/member"));
        String loanId = member.loans().postLoan(it1.at("/seed/loan")).required("id").asString();
        Sessions.signIn(driver, member.session());
        BookPage book = new BookPage(driver).open(bookId);
        assertThat(book.availability()).isEqualTo(it1.required("availableWhileOnLoan").asString());

        MyLoansPage myLoans = new MyLoansPage(driver).open().returnBook(loanId);

        assertThat(myLoans.waitForRowToGo(loanId))
                .extracting(LoanRow::title)
                .doesNotContain(it1.at("/book/title").asString());
        assertThat(book.open(bookId).availability()).isEqualTo(it1.required("availableAfterReturn").asString());
    }
}
