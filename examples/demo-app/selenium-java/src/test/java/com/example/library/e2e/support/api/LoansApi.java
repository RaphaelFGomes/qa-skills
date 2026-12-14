package com.example.library.e2e.support.api;

import java.util.List;
import tools.jackson.databind.JsonNode;

/** The loan endpoints, called as one member, and the test hook that moves a loan into the past. */
public final class LoansApi {
    private final ApiClient api;

    public LoansApi(ApiClient api) {
        this.api = api;
    }

    /** POST /api/loans with a payload from a data file, for example { "bookId": "bk-0020" }. Returns the loan. */
    public JsonNode postLoan(JsonNode payload) {
        return ApiClient.expect(api.send("POST", "/api/loans", payload), 201, "postLoan(" + payload + ")");
    }

    /** POST /api/loans/{id}/renew. Returns the renewed loan. */
    public JsonNode postRenewal(String loanId) {
        return ApiClient.expect(api.send("POST", "/api/loans/" + loanId + "/renew", null), 200,
                "postRenewal(" + loanId + ")");
    }

    /** POST /api/loans/{id}/return. Returns the returned loan, with its fine. */
    public JsonNode postReturn(String loanId) {
        return ApiClient.expect(api.send("POST", "/api/loans/" + loanId + "/return", null), 200,
                "postReturn(" + loanId + ")");
    }

    /** The ids of the member's books on loan: GET /api/loans lists the active loans by default. */
    public List<String> getLoanIds() {
        JsonNode page = ApiClient.expect(api.send("GET", "/api/loans?pageSize=100", null), 200, "getLoans");
        return page.required("data").values().stream().map(loan -> loan.required("id").asString()).toList();
    }

    /**
     * POST /api/test/loans/{id}/age, a test hook (the app runs with DEMO_TEST_MODE=1): moves the
     * loan's dates into the past. { "days": 17 } makes a new loan 3 days late. Returns the loan.
     */
    public JsonNode postLoanAge(String loanId, JsonNode payload) {
        return ApiClient.expect(ApiClient.anonymous().send("POST", "/api/test/loans/" + loanId + "/age", payload), 200,
                "postLoanAge(" + loanId + ", " + payload + ")");
    }
}
