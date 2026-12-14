package com.example.library.e2e.support.api;

import com.example.library.e2e.support.Env;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** JSON over the JDK HttpClient, against BASE_URL: the API lives under /api on the app's address. */
public final class ApiClient {
    private static final HttpClient HTTP = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_1_1) // the app serves HTTP/1.1: no HTTP/2 upgrade attempt
            .connectTimeout(Duration.ofSeconds(5))
            .build();
    private static final JsonMapper JSON = JsonMapper.builder().build();
    private static final Duration TIMEOUT = Duration.ofSeconds(10);

    private final String token;

    private ApiClient(String token) {
        this.token = token;
    }

    /** No token: the catalog and the test hooks need none. */
    public static ApiClient anonymous() {
        return new ApiClient(null);
    }

    /** The librarian's fixed token, from API_TOKEN_LIBRARIAN. */
    public static ApiClient librarian() {
        return new ApiClient(Env.required("API_TOKEN_LIBRARIAN"));
    }

    /** A token from POST /api/auth/login. */
    public static ApiClient withToken(String token) {
        return new ApiClient(token);
    }

    public HttpResponse<String> send(String method, String path, Object body) {
        HttpRequest.Builder request = HttpRequest.newBuilder(URI.create(Env.baseUrl() + path))
                .timeout(TIMEOUT)
                .header("Accept", "application/json")
                .method(method, body == null
                        ? HttpRequest.BodyPublishers.noBody()
                        : HttpRequest.BodyPublishers.ofString(JSON.writeValueAsString(body)));
        if (body != null) {
            request.header("Content-Type", "application/json");
        }
        if (token != null) {
            request.header("Authorization", "Bearer " + token);
        }
        try {
            return HTTP.send(request.build(), HttpResponse.BodyHandlers.ofString());
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(e);
        }
    }

    /** The JSON body of a response with the expected status. Any other status fails loudly. */
    public static JsonNode expect(HttpResponse<String> response, int status, String call) {
        if (response.statusCode() != status) {
            throw new IllegalStateException(call + " answered " + response.statusCode() + ": " + response.body());
        }
        return JSON.readTree(response.body());
    }
}
