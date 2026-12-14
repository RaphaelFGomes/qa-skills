package com.example.library.e2e.support;

import java.util.Optional;

/** Settings and credentials come from environment variables only. */
public final class Env {
    private Env() {}

    public static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Set the environment variable " + name);
        }
        return value;
    }

    public static Optional<String> optional(String name) {
        return Optional.ofNullable(System.getenv(name)).filter(v -> !v.isBlank());
    }

    /** Where the app runs (BASE_URL, for example http://127.0.0.1:3000): its pages, and its API under /api. */
    public static String baseUrl() {
        return required("BASE_URL").replaceAll("/+$", "");
    }
}
