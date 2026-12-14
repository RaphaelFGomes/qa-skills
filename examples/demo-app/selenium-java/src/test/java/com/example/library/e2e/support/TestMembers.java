package com.example.library.e2e.support;

import com.example.library.e2e.support.api.ApiClient;
import com.example.library.e2e.support.api.LoansApi;
import com.example.library.e2e.support.api.MembersApi;
import com.example.library.e2e.support.api.Sessions;
import com.example.library.e2e.support.api.Sessions.Session;
import java.util.ArrayList;
import java.util.List;
import tools.jackson.databind.JsonNode;

/**
 * The members a test creates for itself. Test classes run in parallel, so no test borrows as one
 * of the shared seeded members. Every member gets the password in DEMO_MEMBER_PASSWORD.
 */
public final class TestMembers {
    private static final String PASSWORD = "DEMO_MEMBER_PASSWORD";
    private static final MembersApi MEMBERS = new MembersApi();

    private final List<TestMember> created = new ArrayList<>();

    /**
     * Creates the member a data file describes ({ "name", "email" }) and signs it in through the
     * API. A member with the same email left over by an aborted run is deleted first: the API has
     * no search by email, so signing in is how a leftover is found.
     */
    public TestMember create(JsonNode member) {
        String email = member.required("email").asString();
        String password = Env.required(PASSWORD);
        Sessions.postLoginIfExists(email, password).ifPresent(TestMembers::delete);
        String id = MEMBERS.postMember(member, password);
        Session session;
        try {
            session = Sessions.postLogin(email, password);
        } catch (RuntimeException e) {
            MEMBERS.deleteMember(id);
            throw e;
        }
        TestMember testMember = new TestMember(email, session);
        created.add(testMember);
        return testMember;
    }

    /** Returns every member's books (a member with books on loan can't be deleted), then deletes it. */
    public void deleteAll() {
        created.forEach(member -> delete(member.session()));
        created.clear();
    }

    private static void delete(Session session) {
        LoansApi loans = new LoansApi(ApiClient.withToken(session.token()));
        loans.getLoanIds().forEach(loans::postReturn);
        MEMBERS.deleteMember(session.memberId());
    }
}
