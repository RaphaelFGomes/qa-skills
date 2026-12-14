package com.example.library.e2e.support;

import java.net.MalformedURLException;
import java.net.URI;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.Optional;
import org.junit.jupiter.api.extension.AfterEachCallback;
import org.junit.jupiter.api.extension.BeforeEachCallback;
import org.junit.jupiter.api.extension.ExtensionContext;
import org.junit.jupiter.api.extension.ParameterContext;
import org.junit.jupiter.api.extension.ParameterResolver;
import org.openqa.selenium.OutputType;
import org.openqa.selenium.TakesScreenshot;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.chrome.ChromeDriver;
import org.openqa.selenium.chrome.ChromeOptions;
import org.openqa.selenium.remote.RemoteWebDriver;

/**
 * One fresh browser per test, injected as a {@link WebDriver} parameter. Takes a screenshot into
 * target/screenshots when the test fails, and always quits the browser.
 */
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
