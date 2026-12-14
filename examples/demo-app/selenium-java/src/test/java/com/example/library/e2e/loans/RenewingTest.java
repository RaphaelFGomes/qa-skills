package com.example.library.e2e.loans;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.library.e2e.support.BrowserExtension;
import com.example.library.e2e.support.TestData;
import com.example.library.e2e.support.TestMember;
import com.example.library.e2e.support.TestMembers;
import com.example.library.e2e.support.api.LoansApi;
import com.example.library.e2e.support.api.Sessions;
import com.example.library.e2e.support.pages.Messages;
import com.example.library.e2e.support.pages.MyLoansPage;
import com.example.library.e2e.support.pages.MyLoansPage.LoanRow;
import java.time.LocalDate;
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
@DisplayName("Loans - Renewing")
class RenewingTest {
    private static final JsonNode DATA = TestData.load("loans/renewing.json");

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
    @DisplayName("1 - renews a loan from My loans: due 14 days after the previous due date, with no renewal left")
    void renewsALoanFromMyLoans() {
        JsonNode it1 = DATA.at("/scenarios/it1");
        TestMember member = members.create(it1.at("/seed/member"));
        String loanId = member.loans().postLoan(it1.at("/seed/loan")).required("id").asString();
        Sessions.signIn(driver, member.session());

        MyLoansPage myLoans = new MyLoansPage(driver).open();
        LoanRow before = myLoans.row(loanId);
        assertThat(before.renewalsLeft()).isEqualTo(it1.required("renewalsLeftBefore").asString());
        myLoans.renew(loanId);

        String newDueOn = LocalDate.parse(before.dueOn()).plusDays(DATA.at("/scope/renewalDays").asInt()).toString();
        assertThat(myLoans.waitForDueDate(loanId, newDueOn)).isEqualTo(newDueOn);
        assertThat(myLoans.row(loanId).renewalsLeft()).isEqualTo(it1.required("renewalsLeftAfter").asString());
    }

    @Test
    @DisplayName("2 - refuses a second renewal with the reason, and keeps the due date and renewals left")
    void refusesASecondRenewal() {
        JsonNode it2 = DATA.at("/scenarios/it2");
        TestMember member = members.create(it2.at("/seed/member"));
        LoansApi loans = member.loans();
        String loanId = loans.postLoan(it2.at("/seed/loan")).required("id").asString();
        loans.postRenewal(loanId);
        Sessions.signIn(driver, member.session());

        MyLoansPage myLoans = new MyLoansPage(driver).open();
        LoanRow before = myLoans.row(loanId);
        assertThat(before.renewalsLeft()).isEqualTo(it2.required("renewalsLeftBefore").asString());
        myLoans.renew(loanId);

        String expectedMessage = it2.required("expectedMessage").asString();
        assertThat(new Messages(driver).waitForAlert(expectedMessage)).isEqualTo(expectedMessage);
        assertThat(myLoans.open().row(loanId)).isEqualTo(before);
    }

    @Test
    @DisplayName("3 - refuses to renew a loan 1 day past its due date with the reason, and keeps the due date and renewals left")
    void refusesToRenewAnOverdueLoan() {
        JsonNode it3 = DATA.at("/scenarios/it3");
        TestMember member = members.create(it3.at("/seed/member"));
        LoansApi loans = member.loans();
        String loanId = loans.postLoan(it3.at("/seed/loan")).required("id").asString();
        loans.postLoanAge(loanId, it3.at("/seed/age"));
        Sessions.signIn(driver, member.session());

        MyLoansPage myLoans = new MyLoansPage(driver).open();
        LoanRow before = myLoans.row(loanId);
        assertThat(before.status()).isEqualTo(it3.required("statusBefore").asString());
        myLoans.renew(loanId);

        String expectedMessage = it3.required("expectedMessage").asString();
        assertThat(new Messages(driver).waitForAlert(expectedMessage)).isEqualTo(expectedMessage);
        assertThat(myLoans.open().row(loanId)).isEqualTo(before);
    }
}
