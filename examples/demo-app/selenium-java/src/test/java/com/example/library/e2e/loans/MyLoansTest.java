package com.example.library.e2e.loans;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.tuple;

import com.example.library.e2e.support.BrowserExtension;
import com.example.library.e2e.support.TestData;
import com.example.library.e2e.support.TestMember;
import com.example.library.e2e.support.TestMembers;
import com.example.library.e2e.support.api.LoansApi;
import com.example.library.e2e.support.api.Sessions;
import com.example.library.e2e.support.pages.MyLoansPage;
import com.example.library.e2e.support.pages.MyLoansPage.LoanRow;
import java.time.LocalDate;
import java.util.List;
import org.assertj.core.groups.Tuple;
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
@DisplayName("Loans - My loans")
class MyLoansTest {
    private static final JsonNode DATA = TestData.load("loans/my-loans.json");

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
    @DisplayName("1 - lists the member's books on loan earliest due date first, with the due date and renewals left")
    void listsTheLoansEarliestDueDateFirst() {
        JsonNode it1 = DATA.at("/scenarios/it1");
        TestMember member = members.create(it1.at("/seed/member"));
        LoansApi loans = member.loans();
        String renewedLoanId = loans.postLoan(it1.at("/seed/renewedLoan")).required("id").asString();
        loans.postRenewal(renewedLoanId);
        String olderLoanId = loans.postLoan(it1.at("/seed/olderLoan")).required("id").asString();
        loans.postLoanAge(olderLoanId, it1.at("/seed/olderLoanAge"));
        loans.postLoan(it1.at("/seed/newLoan"));
        Sessions.signIn(driver, member.session());

        MyLoansPage myLoans = new MyLoansPage(driver).open();

        LocalDate today = myLoans.today();
        List<Tuple> expectedRows = it1.required("expectedRows").values().stream()
                .map(row -> tuple(row.required("title").asString(),
                        today.plusDays(row.required("dueInDays").asInt()).toString(),
                        row.required("renewalsLeft").asString()))
                .toList();
        assertThat(myLoans.rows())
                .extracting(LoanRow::title, LoanRow::dueOn, LoanRow::renewalsLeft)
                .containsExactlyElementsOf(expectedRows);
    }

    @Test
    @DisplayName("2 - marks a loan 3 days past its due date as overdue by 3 days, and not a loan due today")
    void marksAnOverdueLoanWithTheDaysLate() {
        JsonNode it2 = DATA.at("/scenarios/it2");
        TestMember member = members.create(it2.at("/seed/member"));
        LoansApi loans = member.loans();
        String lateLoanId = loans.postLoan(it2.at("/seed/lateLoan")).required("id").asString();
        loans.postLoanAge(lateLoanId, it2.at("/seed/lateLoanAge"));
        String dueTodayLoanId = loans.postLoan(it2.at("/seed/dueTodayLoan")).required("id").asString();
        loans.postLoanAge(dueTodayLoanId, it2.at("/seed/dueTodayLoanAge"));
        Sessions.signIn(driver, member.session());

        MyLoansPage myLoans = new MyLoansPage(driver).open();

        LocalDate today = myLoans.today();
        LoanRow late = myLoans.row(lateLoanId);
        assertThat(late.dueOn()).isEqualTo(today.plusDays(it2.at("/lateRow/dueInDays").asInt()).toString());
        assertThat(late.status()).isEqualTo(it2.at("/lateRow/status").asString());
        LoanRow dueToday = myLoans.row(dueTodayLoanId);
        assertThat(dueToday.dueOn()).isEqualTo(today.plusDays(it2.at("/dueTodayRow/dueInDays").asInt()).toString());
        assertThat(dueToday.status()).isEqualTo(it2.at("/dueTodayRow/status").asString());
    }
}
