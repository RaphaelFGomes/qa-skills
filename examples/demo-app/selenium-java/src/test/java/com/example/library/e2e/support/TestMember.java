package com.example.library.e2e.support;

import com.example.library.e2e.support.api.ApiClient;
import com.example.library.e2e.support.api.LoansApi;
import com.example.library.e2e.support.api.Sessions.Session;

/** A member one test created for itself, signed in through the API. */
public record TestMember(String email, Session session) {

    public String id() {
        return session.memberId();
    }

    /** The loan endpoints, called as this member. */
    public LoansApi loans() {
        return new LoansApi(ApiClient.withToken(session.token()));
    }
}
