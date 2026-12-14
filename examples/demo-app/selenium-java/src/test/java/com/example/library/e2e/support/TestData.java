package com.example.library.e2e.support;

import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.util.List;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** The JSON data files in src/test/resources/e2e/, one per test class. */
public final class TestData {
    private static final JsonMapper JSON = JsonMapper.builder().build();

    private TestData() {}

    /** The "data" node of src/test/resources/e2e/{path}. */
    public static JsonNode load(String path) {
        try (InputStream in = TestData.class.getResourceAsStream("/e2e/" + path)) {
            if (in == null) {
                throw new IllegalArgumentException("No data file e2e/" + path);
            }
            return JSON.readTree(in).required("data");
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    /** The strings of a JSON array, in order. */
    public static List<String> texts(JsonNode array) {
        return array.values().stream().map(JsonNode::asString).toList();
    }
}
