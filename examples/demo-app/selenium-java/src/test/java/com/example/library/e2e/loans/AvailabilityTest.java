package com.example.library.e2e.loans;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.library.e2e.support.BrowserExtension;
import com.example.library.e2e.support.TestData;
import com.example.library.e2e.support.TestMember;
import com.example.library.e2e.support.TestMembers;
import com.example.library.e2e.support.api.BooksApi;
import com.example.library.e2e.support.api.LoansApi;
import com.example.library.e2e.support.pages.BookPage;
import com.example.library.e2e.support.pages.CatalogPage;
import java.util.Map;
import java.util.stream.IntStream;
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
@DisplayName("Loans - Availability")
class AvailabilityTest {
    private static final JsonNode DATA = TestData.load("loans/availability.json");
    private static final BooksApi BOOKS = new BooksApi();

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
    @DisplayName("1 - shows the copies on the shelf out of the total for every book in the catalog")
    void showsTheCopiesOnTheShelfForEveryBook() {
        JsonNode it1 = DATA.at("/scenarios/it1");
        String format = DATA.at("/scope/availabilityFormat").asString();
        Map<String, Integer> copies = BOOKS.getCopiesById();

        Map<String, String> shown = new CatalogPage(driver).open().availabilityOfEveryBook();

        // Other test classes borrow at the same time, so a book may have any number of its copies on the shelf.
        assertThat(shown.keySet()).as("books on the catalog's pages").containsExactlyInAnyOrderElementsOf(copies.keySet());
        assertThat(shown).allSatisfy((bookId, text) -> assertThat(text)
                .as("availability of %s, which has %s copies", bookId, copies.get(bookId))
                .isIn(IntStream.rangeClosed(0, copies.get(bookId))
                        .mapToObj(onTheShelf -> format.formatted(onTheShelf, copies.get(bookId)))
                        .toList()));
        assertThat(shown.get(it1.at("/untouchedBook/id").asString()))
                .isEqualTo(it1.required("untouchedBookAvailability").asString());
    }

    @Test
    @DisplayName("2 - shows one copy fewer while a copy is on loan, and the copy back once it is returned")
    void followsABorrowAndAReturn() {
        JsonNode it2 = DATA.at("/scenarios/it2");
        String bookId = it2.at("/book/id").asString();
        String title = it2.at("/book/title").asString();
        TestMember member = members.create(it2.at("/seed/member"));
        LoansApi loans = member.loans();

        String loanId = loans.postLoan(it2.at("/seed/loan")).required("id").asString();
        String whileOnLoan = it2.required("availableWhileOnLoan").asString();
        assertThat(new CatalogPage(driver).search(title).availabilityOf(bookId)).isEqualTo(whileOnLoan);
        assertThat(new BookPage(driver).open(bookId).availability()).isEqualTo(whileOnLoan);

        loans.postReturn(loanId);
        String afterReturn = it2.required("availableAfterReturn").asString();
        assertThat(new CatalogPage(driver).search(title).availabilityOf(bookId)).isEqualTo(afterReturn);
        assertThat(new BookPage(driver).open(bookId).availability()).isEqualTo(afterReturn);
    }
}
