package com.example.library.e2e.support.api;

import java.net.http.HttpResponse;
import java.util.Map;
import tools.jackson.databind.JsonNode;

/** Member accounts, which the librarian manages (token from API_TOKEN_LIBRARIAN). */
public final class MembersApi {

    /**
     * POST /api/members with the name and email from a data file and the given password, which
     * comes from an environment variable, never from a data file. Returns the new member's id.
     */
    public String postMember(JsonNode member, String password) {
        String email = member.required("email").asString();
        HttpResponse<String> res = ApiClient.librarian().send("POST", "/api/members", Map.of(
                "name", member.required("name").asString(),
                "email", email,
                "password", password));
        return ApiClient.expect(res, 201, "postMember(" + email + ")").required("id").asString();
    }

    /** DELETE /api/members/{id}. A member already gone is fine. */
    public void deleteMember(String id) {
        HttpResponse<String> res = ApiClient.librarian().send("DELETE", "/api/members/" + id, null);
        if (res.statusCode() != 204 && res.statusCode() != 404) {
            throw new IllegalStateException("deleteMember(" + id + ") answered " + res.statusCode() + ": " + res.body());
        }
    }
}
