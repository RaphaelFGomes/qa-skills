# Selenium + Java — default architecture

Use this layout **only when the repo has no Java UI tests yet**, or when the user asks to
restructure. When tests exist, mirror them and use this file and [selenium.md](selenium.md) for
idioms only. Every package, path, endpoint, env variable and test id below is a placeholder.

## Stack

| Piece | Choice | Version when this file was written (2026-12) |
|---|---|---|
| JDK | The newest LTS the team's CI has; JUnit 6 needs 17+ | 25 (LTS) |
| Build | Maven, or Gradle when the repo already uses it | Maven 3.10 · Gradle 9.9 |
| Browser automation | `selenium-java` | 4.54.0 |
| Test runner | JUnit Jupiter, through the BOM | 6.1.3 |
| Assertions | AssertJ | 3.27.7 |
| Data files | Jackson (`tools.jackson.core`) | 3.3.0 |
| API setup | The JDK's `java.net.http.HttpClient`; RestAssured only if the repo already has it | built in |

Use newer patch releases when they exist. If the repo already uses TestNG, JUnit 5, Jackson 2
(`asText()` instead of `asString()`), RestAssured or another assertion library, mirror it.

## Layout

```
pom.xml
src/test/java/com/example/e2e/
├── checkout/CouponsTest.java          the test class
└── support/
    ├── BrowserExtension.java          one fresh browser per test; screenshot on failure; quit
    ├── Env.java                       required and optional environment variables
    ├── TestData.java                  loads JSON data files
    ├── Waits.java                     explicit-wait helpers
    ├── api/ApiClient.java             JSON over the JDK HttpClient
    ├── api/CouponsApi.java            API helpers for one domain
    ├── api/Sessions.java              API login once per role; adds the session cookie
    └── pages/CartPage.java            page objects
src/test/resources/
├── e2e/checkout/coupons.json          the test's data (same stem as the test class)
└── junit-platform.properties
```

## Build

```xml
<!-- pom.xml (the parts this setup needs) -->
<properties>
  <maven.compiler.release>25</maven.compiler.release>
  <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>

<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.junit</groupId>
      <artifactId>junit-bom</artifactId>
      <version>6.1.3</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>org.seleniumhq.selenium</groupId>
    <artifactId>selenium-java</artifactId>
    <version>4.54.0</version>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.assertj</groupId>
    <artifactId>assertj-core</artifactId>
    <version>3.27.7</version>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>tools.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
    <version>3.3.0</version>
    <scope>test</scope>
  </dependency>
</dependencies>

<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-surefire-plugin</artifactId>
      <version>3.6.1</version>
    </plugin>
  </plugins>
</build>
```

Gradle (Kotlin DSL) equivalent:

```kotlin
java { toolchain { languageVersion = JavaLanguageVersion.of(25) } }

dependencies {
    testImplementation(platform("org.junit:junit-bom:6.1.3"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
    testImplementation("org.seleniumhq.selenium:selenium-java:4.54.0")
    testImplementation("org.assertj:assertj-core:3.27.7")
    testImplementation("tools.jackson.core:jackson-databind:3.3.0")
}

tasks.test { useJUnitPlatform() }
```

No driver manager: Selenium Manager finds or downloads the driver and the browser.

```properties
# src/test/resources/junit-platform.properties
# Test classes run in parallel; the tests inside one class run one after another, so a class's
# seeded records are never changed by two of its own tests at once.
junit.jupiter.execution.parallel.enabled=true
junit.jupiter.execution.parallel.mode.default=same_thread
junit.jupiter.execution.parallel.mode.classes.default=concurrent
```

## Support layer

Imports are left out of the snippets; every type comes from the JDK, Selenium
(`org.openqa.selenium…`), JUnit (`org.junit.jupiter…`) or Jackson (`tools.jackson.databind…`).

```java
// support/Env.java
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
}
```

```java
// support/BrowserExtension.java
public final class BrowserExtension implements BeforeEachCallback, AfterEachCallback, ParameterResolver {
    private static final ExtensionContext.Namespace NS = ExtensionContext.Namespace.create(BrowserExtension.class);

    @Override
    public void beforeEach(ExtensionContext context) throws Exception {
        context.getStore(NS).put(WebDriver.class, start());
    }

    @Override
    public void afterEach(ExtensionContext context) throws Exception {
        WebDriver driver = context.getStore(NS).remove(WebDriver.class, WebDriver.class);
        if (driver == null) return;
        try {
            if (context.getExecutionException().isPresent()) {
                Path dir = Files.createDirectories(Path.of("target", "screenshots"));
                String name = context.getRequiredTestClass().getSimpleName() + "-"
                        + context.getDisplayName().replaceAll("[^A-Za-z0-9-]+", "_") + ".png";
                Path shot = ((TakesScreenshot) driver).getScreenshotAs(OutputType.FILE).toPath();
                Files.copy(shot, dir.resolve(name), StandardCopyOption.REPLACE_EXISTING);
            }
        } finally {
            driver.quit();
        }
    }

    @Override
    public boolean supportsParameter(ParameterContext parameter, ExtensionContext context) {
        return parameter.getParameter().getType() == WebDriver.class;
    }

    @Override
    public Object resolveParameter(ParameterContext parameter, ExtensionContext context) {
        return context.getStore(NS).get(WebDriver.class, WebDriver.class);
    }

    private static WebDriver start() throws MalformedURLException {
        ChromeOptions options = new ChromeOptions();
        if (!"false".equals(System.getenv("HEADLESS"))) {
            options.addArguments("--headless=new");
        }
        Optional<String> grid = Env.optional("SELENIUM_REMOTE_URL");
        return grid.isPresent()
                ? new RemoteWebDriver(URI.create(grid.get()).toURL(), options)
                : new ChromeDriver(options);
    }
}
```

Chrome is the default. Add `FirefoxOptions` / `EdgeOptions` behind a `BROWSER` variable only when
the user asks for more browsers.

```java
// support/Waits.java
public final class Waits {
    private static final Duration TIMEOUT = Duration.ofSeconds(10);

    private Waits() {}

    public static WebDriverWait on(WebDriver driver) {
        WebDriverWait wait = new WebDriverWait(driver, TIMEOUT);
        wait.ignoring(StaleElementReferenceException.class);
        return wait;
    }

    /** The element's text once it is visible. */
    public static String textOf(WebDriver driver, By locator) {
        return on(driver).until(ExpectedConditions.visibilityOfElementLocated(locator)).getText();
    }

    /**
     * Waits until the element's text equals {@code expected}, then returns the actual text, so the
     * assertion in the test reports the real value when it never got there.
     */
    public static String textOf(WebDriver driver, By locator, String expected) {
        try {
            on(driver).until(ExpectedConditions.textToBe(locator, expected));
        } catch (TimeoutException e) {
            // the test's assertion reports the actual text
        }
        return driver.findElement(locator).getText();
    }
}
```

```java
// support/TestData.java
public final class TestData {
    private TestData() {}

    /** The "data" node of src/test/resources/e2e/{path}. */
    public static JsonNode load(String path) {
        try (InputStream in = TestData.class.getResourceAsStream("/e2e/" + path)) {
            if (in == null) throw new IllegalArgumentException("No data file e2e/" + path);
            return JsonMapper.shared().readTree(in).required("data");
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }
}
```

```java
// support/api/ApiClient.java
public final class ApiClient {
    private static final HttpClient HTTP = HttpClient.newHttpClient();

    public HttpResponse<String> send(String method, String path, Object body) {
        HttpRequest.Builder request = HttpRequest.newBuilder(URI.create(Env.required("API_URL") + path))
                .header("Content-Type", "application/json")
                .method(method, body == null
                        ? HttpRequest.BodyPublishers.noBody()
                        : HttpRequest.BodyPublishers.ofString(JsonMapper.shared().writeValueAsString(body)));
        Env.optional("API_TOKEN").ifPresent(token -> request.header("Authorization", "Bearer " + token));
        try {
            return HTTP.send(request.build(), HttpResponse.BodyHandlers.ofString());
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(e);
        }
    }
}
```

```java
// support/api/CouponsApi.java
public final class CouponsApi {
    private final ApiClient api = new ApiClient();

    public void postCoupons(JsonNode coupons) {
        HttpResponse<String> res = api.send("POST", "/coupons/bulk", Map.of("coupons", coupons));
        if (res.statusCode() / 100 != 2) {
            throw new IllegalStateException("postCoupons failed: " + res.statusCode() + " " + res.body());
        }
    }

    public void deleteCoupon(String code) {
        HttpResponse<String> res = api.send("DELETE", "/coupons/" + URLEncoder.encode(code, StandardCharsets.UTF_8), null);
        if (res.statusCode() / 100 != 2 && res.statusCode() != 404) { // a missing record is fine
            throw new IllegalStateException("deleteCoupon(" + code + ") failed: " + res.statusCode());
        }
    }
}
```

API helper methods are named after the **HTTP verb + entity**: `postCoupons`, `getCoupon`,
`deleteCoupon`. Seeding fails loudly; only cleanup tolerates 404.

```java
// support/api/Sessions.java
public final class Sessions {
    private static final Map<String, Cookie> BY_ROLE = new ConcurrentHashMap<>();

    private Sessions() {}

    /** Logs in through the API once per role per run, then adds the session cookie to this browser. */
    public static void signIn(WebDriver driver, String role) {
        Cookie cookie = BY_ROLE.computeIfAbsent(role, Sessions::login);
        driver.get(Env.required("BASE_URL") + "/"); // the cookie can only be set on its own domain
        driver.manage().addCookie(cookie);
    }

    private static Cookie login(String role) {
        String prefix = "E2E_" + role.toUpperCase(Locale.ROOT);
        HttpResponse<String> res = new ApiClient().send("POST", "/auth/login", Map.of(
                "email", Env.required(prefix + "_EMAIL"),
                "password", Env.required(prefix + "_PASSWORD")));
        if (res.statusCode() != 200) {
            throw new IllegalStateException("Login as " + role + " failed: " + res.statusCode());
        }
        HttpCookie session = res.headers().allValues("set-cookie").stream()
                .flatMap(header -> HttpCookie.parse(header).stream())
                .filter(c -> c.getName().equals("session_id"))
                .findFirst()
                .orElseThrow(() -> new IllegalStateException("No session_id cookie in the login response"));
        return new Cookie.Builder(session.getName(), session.getValue())
                .path("/")
                .isSecure(session.getSecure())
                .isHttpOnly(session.isHttpOnly())
                .build();
    }
}
```

```java
// support/pages/CartPage.java
public final class CartPage {
    private static final By COUPON_INPUT = By.cssSelector("[data-testid='coupon-input']");
    private static final By APPLY = By.xpath("//button[normalize-space()='Apply']");
    private static final By COUPON_ERROR = By.cssSelector("[data-testid='coupon-error']");
    private static final By TOTAL = By.cssSelector("[data-testid='cart-total']");

    private final WebDriver driver;

    public CartPage(WebDriver driver) {
        this.driver = driver;
    }

    public CartPage open(String cartId) {
        driver.get(Env.required("BASE_URL") + "/cart/" + cartId);
        Waits.on(driver).until(ExpectedConditions.visibilityOfElementLocated(TOTAL));
        return this;
    }

    public CartPage applyCoupon(String code) {
        driver.findElement(COUPON_INPUT).sendKeys(code);
        Waits.on(driver).until(ExpectedConditions.elementToBeClickable(APPLY)).click();
        return this;
    }

    public String total() {
        return Waits.textOf(driver, TOTAL);
    }

    /** Waits for the total to become {@code expected}; returns the actual text. */
    public String waitForTotal(String expected) {
        return Waits.textOf(driver, TOTAL, expected);
    }

    public String couponError() {
        return Waits.textOf(driver, COUPON_ERROR);
    }
}
```

Page objects hold locators and user-level actions, return page objects or values, and never
assert. A widget that appears on several pages becomes a page component scoped to its root
element.

## Data file

```json
{
  "data": {
    "scope": { "role": "shopper", "cartId": "E2E_COUPONS_03_CART", "originalTotal": "$100.00" },
    "seed": [
      { "code": "E2E_COUPONS_03_TEN", "type": "percent", "value": 10, "active": true },
      { "code": "E2E_COUPONS_03_OLD", "type": "percent", "value": 10, "active": false }
    ],
    "scenarios": {
      "it1": { "code": "E2E_COUPONS_03_TEN", "expectedTotal": "$90.00" },
      "it2": [
        { "case": "an expired coupon", "code": "E2E_COUPONS_03_OLD", "expectedError": "This coupon has expired" },
        { "case": "an unknown coupon", "code": "E2E_COUPONS_03_NOPE", "expectedError": "This coupon does not exist" }
      ]
    }
  }
}
```

`scope` holds shared values, `seed` the complete payloads sent as they are, `scenarios.itN` the
values for test `N` (an array makes it a parameterized test).

## Canonical test class

```java
@Tag("e2e")
@ExtendWith(BrowserExtension.class)
@DisplayName("Checkout - Coupons")
class CouponsTest {
    private static final JsonNode DATA = TestData.load("checkout/coupons.json");
    private static final CouponsApi COUPONS = new CouponsApi();

    private CartPage cart;

    @BeforeAll
    static void seed() {
        deleteSeed(); // leftovers from an aborted run
        COUPONS.postCoupons(DATA.required("seed"));
    }

    @AfterAll
    static void cleanUp() {
        deleteSeed();
    }

    private static void deleteSeed() {
        DATA.required("seed").values().forEach(c -> COUPONS.deleteCoupon(c.required("code").asString()));
    }

    @BeforeEach
    void openCart(WebDriver driver) {
        Sessions.signIn(driver, DATA.at("/scope/role").asString());
        cart = new CartPage(driver).open(DATA.at("/scope/cartId").asString());
    }

    @Test
    @DisplayName("1 - applies a valid coupon and shows the discounted total")
    void appliesAValidCoupon() {
        JsonNode it1 = DATA.at("/scenarios/it1");
        String expectedTotal = it1.required("expectedTotal").asString();

        cart.applyCoupon(it1.required("code").asString());

        assertThat(cart.waitForTotal(expectedTotal)).isEqualTo(expectedTotal);
    }

    @ParameterizedTest(name = "2 - rejects {0} and keeps the original total")
    @MethodSource("invalidCoupons")
    void rejectsAnInvalidCoupon(String label, String code, String expectedError) {
        cart.applyCoupon(code);

        assertThat(cart.couponError()).isEqualTo(expectedError);
        assertThat(cart.total()).isEqualTo(DATA.at("/scope/originalTotal").asString());
    }

    static Stream<Arguments> invalidCoupons() {
        return DATA.at("/scenarios/it2").values().stream().map(row -> Arguments.of(
                row.required("case").asString(),
                row.required("code").asString(),
                row.required("expectedError").asString()));
    }
}
```

- `@DisplayName("<N> - <behaviour>")`, numbered from 1, matching `scenarios.itN`. Method names
  say the behaviour in camelCase.
- `@Tag("e2e")` lets CI select UI tests: `mvn test -Dgroups=e2e`.
- `@BeforeAll` seeds once per class; the browser is still fresh for every test.

## Verify

- Compile: `mvn -q test-compile` (Gradle: `./gradlew compileTestJava`).
- Lint: the repo's command (Spotless, Checkstyle), if it has one.
- Run one class: `mvn test -Dtest=CouponsTest` (Gradle: `./gradlew test --tests '*CouponsTest'`),
  with `BASE_URL`, `API_URL`, `API_TOKEN` and the `E2E_<ROLE>_EMAIL` / `_PASSWORD` variables set,
  plus `SELENIUM_REMOTE_URL` for a Grid.
- On failure, read the exception and the screenshot in `target/screenshots/`.
