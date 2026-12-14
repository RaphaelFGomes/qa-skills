package com.example.library.e2e.accessibility;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.library.e2e.support.BrowserExtension;
import com.example.library.e2e.support.Keyboard;
import com.example.library.e2e.support.Keyboard.FocusWalk;
import com.example.library.e2e.support.TestData;
import com.example.library.e2e.support.TestMember;
import com.example.library.e2e.support.TestMembers;
import com.example.library.e2e.support.api.LoansApi;
import com.example.library.e2e.support.api.Sessions;
import com.example.library.e2e.support.pages.BookPage;
import com.example.library.e2e.support.pages.MyLoansPage;
import com.example.library.e2e.support.pages.MyLoansPage.LoanRow;
import java.time.LocalDate;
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
import org.openqa.selenium.Keys;
import org.openqa.selenium.WebDriver;
import tools.jackson.databind.JsonNode;

@Tag("e2e")
@ExtendWith(BrowserExtension.class)
@DisplayName("Accessibility - Keyboard")
class KeyboardTest {
    private static final JsonNode DATA = TestData.load("accessibility/keyboard.json");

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

    @ParameterizedTest(name = "1 - reaches every link and button on {0} with Tab and Shift+Tab, and never traps the focus")
    @MethodSource("pages")
    void reachesEveryLinkAndButtonWithTheKeyboard(String page, String path) {
        JsonNode seed = DATA.at("/scenarios/it1/seed");
        TestMember member = members.create(seed.required("member"));
        LoansApi loans = member.loans();
        loans.postLoan(seed.required("loan"));
        String lateLoanId = loans.postLoan(seed.required("lateLoan")).required("id").asString();
        loans.postLoanAge(lateLoanId, seed.required("lateLoanAge"));
        loans.postReturn(lateLoanId); // a fine to pay, so My loans shows "Pay fines" too
        Sessions.signIn(driver, member.session());
        Keyboard keyboard = new Keyboard(driver);

        FocusWalk tab = keyboard.tabThroughPage(path);
        FocusWalk shiftTab = keyboard.shiftTabThroughPage(path);

        assertThat(tab.unreached()).as("links and buttons Tab never reached on %s", page).isEmpty();
        assertThat(shiftTab.unreached()).as("links and buttons Shift+Tab never reached on %s", page).isEmpty();
        assertThat(tab.stuck()).as("where Tab got stuck on %s", page).isEmpty();
        assertThat(shiftTab.stuck()).as("where Shift+Tab got stuck on %s", page).isEmpty();
    }

    static Stream<Arguments> pages() {
        return DATA.at("/scenarios/it1/pages").values().stream()
                .map(row -> Arguments.of(row.required("page").asString(), row.required("path").asString()));
    }

    @Test
    @DisplayName("2 - borrows a book from its page with the Enter key")
    void borrowsWithTheEnterKey() {
        JsonNode it2 = DATA.at("/scenarios/it2");
        TestMember member = members.create(it2.at("/seed/member"));
        Sessions.signIn(driver, member.session());

        BookPage book = new BookPage(driver).open(it2.at("/book/id").asString()).borrowWithKey(Keys.ENTER);

        String availableAfter = it2.required("availableAfter").asString();
        assertThat(book.waitForAvailability(availableAfter)).isEqualTo(availableAfter);
        assertThat(new MyLoansPage(driver).open().rows())
                .extracting(LoanRow::title)
                .containsExactly(it2.at("/book/title").asString());
    }

    @Test
    @DisplayName("3 - renews a loan from My loans with the Space key")
    void renewsWithTheSpaceKey() {
        JsonNode it3 = DATA.at("/scenarios/it3");
        TestMember member = members.create(it3.at("/seed/member"));
        String loanId = member.loans().postLoan(it3.at("/seed/loan")).required("id").asString();
        Sessions.signIn(driver, member.session());
        MyLoansPage myLoans = new MyLoansPage(driver).open();
        String dueOn = myLoans.row(loanId).dueOn();

        myLoans.renewWithKey(loanId, Keys.SPACE);

        String newDueOn = LocalDate.parse(dueOn).plusDays(DATA.at("/scope/renewalDays").asInt()).toString();
        assertThat(myLoans.waitForDueDate(loanId, newDueOn)).isEqualTo(newDueOn);
    }

    @Test
    @DisplayName("4 - returns a book from My loans with the Enter key")
    void returnsWithTheEnterKey() {
        JsonNode it4 = DATA.at("/scenarios/it4");
        TestMember member = members.create(it4.at("/seed/member"));
        String loanId = member.loans().postLoan(it4.at("/seed/loan")).required("id").asString();
        Sessions.signIn(driver, member.session());

        MyLoansPage myLoans = new MyLoansPage(driver).open().returnWithKey(loanId, Keys.ENTER);

        assertThat(myLoans.waitForRowToGo(loanId))
                .extracting(LoanRow::title)
                .doesNotContain(it4.at("/book/title").asString());
    }

    @Test
    @DisplayName("5 - pays the fines from My loans with the Space key")
    void paysTheFinesWithTheSpaceKey() {
        JsonNode it5 = DATA.at("/scenarios/it5");
        TestMember member = members.create(it5.at("/seed/member"));
        LoansApi loans = member.loans();
        String lateLoanId = loans.postLoan(it5.at("/seed/lateLoan")).required("id").asString();
        loans.postLoanAge(lateLoanId, it5.at("/seed/lateLoanAge"));
        loans.postReturn(lateLoanId); // returned 1 day late: a fine of 0.50
        Sessions.signIn(driver, member.session());
        MyLoansPage myLoans = new MyLoansPage(driver).open();
        assertThat(myLoans.finesTotal()).isEqualTo(it5.required("finesBefore").asString());

        myLoans.payFinesWithKey(Keys.SPACE);

        String finesAfter = it5.required("finesAfter").asString();
        assertThat(myLoans.waitForFinesTotal(finesAfter)).isEqualTo(finesAfter);
    }
}
