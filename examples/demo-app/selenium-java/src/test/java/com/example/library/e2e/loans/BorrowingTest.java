package com.example.library.e2e.loans;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.tuple;

import com.example.library.e2e.support.BrowserExtension;
import com.example.library.e2e.support.TestData;
import com.example.library.e2e.support.TestMember;
import com.example.library.e2e.support.TestMembers;
import com.example.library.e2e.support.api.Sessions;
import com.example.library.e2e.support.pages.BookPage;
import com.example.library.e2e.support.pages.CatalogPage;
import com.example.library.e2e.support.pages.Messages;
import com.example.library.e2e.support.pages.MyLoansPage;
import com.example.library.e2e.support.pages.MyLoansPage.LoanRow;
import java.util.stream.Stream;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import org.openqa.selenium.WebDriver;
import tools.jackson.databind.JsonNode;

@Tag("e2e")
@ExtendWith(BrowserExtension.class)
@DisplayName("Loans - Borrowing")
class BorrowingTest {
    private static final JsonNode DATA = TestData.load("loans/borrowing.json");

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
    @DisplayName("1 - borrows a book from the catalog: it appears in My loans and the catalog shows one copy fewer")
    void borrowsABookFromTheCatalog() {
        JsonNode it1 = DATA.at("/scenarios/it1");
        String bookId = it1.at("/book/id").asString();
        String title = it1.at("/book/title").asString();
        TestMember member = members.create(it1.at("/seed/member"));
        Sessions.signIn(driver, member.session());

        CatalogPage catalog = new CatalogPage(driver).search(title);
        assertThat(catalog.availabilityOf(bookId)).isEqualTo(it1.required("availableBefore").asString());
        catalog.borrow(bookId);

        String availableAfter = it1.required("availableAfter").asString();
        assertThat(catalog.waitForAvailabilityOf(bookId, availableAfter)).isEqualTo(availableAfter);
        MyLoansPage myLoans = new MyLoansPage(driver).open();
        String dueOn = myLoans.today().plusDays(DATA.at("/scope/loanDays").asInt()).toString();
        assertThat(myLoans.rows())
                .extracting(LoanRow::title, LoanRow::dueOn, LoanRow::renewalsLeft)
                .containsExactly(tuple(title, dueOn, DATA.at("/scope/renewalsLeftOnANewLoan").asString()));
    }

    @Test
    @DisplayName("2 - borrows a book from its page: it appears in My loans and the page shows one copy fewer")
    void borrowsABookFromItsPage() {
        JsonNode it2 = DATA.at("/scenarios/it2");
        String bookId = it2.at("/book/id").asString();
        TestMember member = members.create(it2.at("/seed/member"));
        Sessions.signIn(driver, member.session());

        BookPage book = new BookPage(driver).open(bookId);
        assertThat(book.availability()).isEqualTo(it2.required("availableBefore").asString());
        book.borrow();

        String availableAfter = it2.required("availableAfter").asString();
        assertThat(book.waitForAvailability(availableAfter)).isEqualTo(availableAfter);
        MyLoansPage myLoans = new MyLoansPage(driver).open();
        String dueOn = myLoans.today().plusDays(DATA.at("/scope/loanDays").asInt()).toString();
        assertThat(myLoans.rows())
                .extracting(LoanRow::title, LoanRow::dueOn)
                .containsExactly(tuple(it2.at("/book/title").asString(), dueOn));
    }

    @ParameterizedTest(name = "3 - refuses {0} with the reason, and adds no loan")
    @MethodSource("refusals")
    void refusesABorrowWithTheReason(String label, JsonNode row) {
        TestMember member = members.create(row.at("/seed/member"));
        row.at("/seed/loans").values().forEach(member.loans()::postLoan);
        Sessions.signIn(driver, member.session());

        new CatalogPage(driver).search(row.at("/book/title").asString()).borrow(row.at("/book/id").asString());

        String expectedMessage = row.required("expectedMessage").asString();
        assertThat(new Messages(driver).waitForAlert(expectedMessage)).isEqualTo(expectedMessage);
        assertThat(new MyLoansPage(driver).open().rows())
                .extracting(LoanRow::title)
                .containsExactlyInAnyOrderElementsOf(TestData.texts(row.required("titlesOnLoan")));
    }

    static Stream<Arguments> refusals() {
        return DATA.at("/scenarios/it3").values().stream()
                .map(row -> Arguments.of(row.required("case").asString(), row));
    }

    @Test
    @DisplayName("4 - refuses the last copy once another member has taken it, with the reason, and adds no loan")
    void refusesTheLastCopyTakenByAnotherMember() {
        JsonNode it4 = DATA.at("/scenarios/it4");
        String bookId = it4.at("/book/id").asString();
        TestMember member = members.create(it4.at("/seed/member"));
        TestMember otherMember = members.create(it4.at("/seed/otherMember"));
        Sessions.signIn(driver, member.session());
        CatalogPage catalog = new CatalogPage(driver).search(it4.at("/book/title").asString());
        assertThat(catalog.availabilityOf(bookId)).isEqualTo(it4.required("availableBefore").asString());

        otherMember.loans().postLoan(it4.at("/seed/otherMemberLoan")); // the last copy goes while the page is open
        catalog.borrow(bookId);

        String expectedMessage = it4.required("expectedMessage").asString();
        assertThat(new Messages(driver).waitForAlert(expectedMessage)).isEqualTo(expectedMessage);
        assertThat(new MyLoansPage(driver).open().rows()).isEmpty();
    }
}
