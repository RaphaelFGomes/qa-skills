package com.example.library.e2e.support.api;

import com.example.library.e2e.support.Env;
import java.net.HttpCookie;
import java.net.http.HttpResponse;
import java.util.Map;
import java.util.Optional;
import org.openqa.selenium.Cookie;
import org.openqa.selenium.WebDriver;
import tools.jackson.databind.JsonNode;

/** Signs in through the API (POST /api/auth/login) and hands the session cookie to the browser. */
public final class Sessions {
    private static final String COOKIE = "sid";

    private Sessions() {}

    /** A signed-in account: its id, its bearer token for the API, and the cookie the pages use. */
    public record Session(String memberId, String token, Cookie cookie) {}

    /** Signs in. Anything but 200 fails loudly. */
    public static Session postLogin(String email, String password) {
        HttpResponse<String> res = login(email, password);
        return read(res, ApiClient.expect(res, 200, "postLogin(" + email + ")"));
    }

    /** Signs in, or returns empty when no account has this email and password (401). */
    public static Optional<Session> postLoginIfExists(String email, String password) {
        HttpResponse<String> res = login(email, password);
        if (res.statusCode() == 401) {
            return Optional.empty();
        }
        return Optional.of(read(res, ApiClient.expect(res, 200, "postLogin(" + email + ")")));
    }

    /** Adds the session cookie to this browser. A cookie can only be set on its own domain, so open the app first. */
    public static void signIn(WebDriver driver, Session session) {
        driver.get(Env.baseUrl() + "/");
        driver.manage().addCookie(session.cookie());
    }

    private static HttpResponse<String> login(String email, String password) {
        return ApiClient.anonymous().send("POST", "/api/auth/login", Map.of("email", email, "password", password));
    }

    private static Session read(HttpResponse<String> res, JsonNode body) {
        HttpCookie sid = res.headers().allValues("set-cookie").stream()
                .flatMap(header -> HttpCookie.parse(header).stream())
                .filter(cookie -> cookie.getName().equals(COOKIE))
                .findFirst()
                .orElseThrow(() -> new IllegalStateException("No " + COOKIE + " cookie in the login response"));
        Cookie cookie = new Cookie.Builder(sid.getName(), sid.getValue())
                .path("/")
                .isSecure(sid.getSecure())
                .isHttpOnly(sid.isHttpOnly())
                .build();
        return new Session(body.at("/member/id").asString(), body.required("token").asString(), cookie);
    }
}
