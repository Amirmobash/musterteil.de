import assert from "node:assert/strict";
import { createServer } from "node:http";
import { mkdir, readFile, readdir, stat } from "node:fs/promises";
import { homedir } from "node:os";
import { resolve, extname, sep } from "node:path";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const bundled = resolve(homedir(), ".cache", "codex-runtimes", "codex-primary-runtime", "dependencies", "node", "node_modules", "playwright");
const { chromium } = require(process.env.MAGAZINE_PLAYWRIGHT_PATH || bundled);
const publicRoot = resolve(process.argv[2] || "dist");
const screenshots = process.argv[3] && resolve(process.argv[3]);
const mimes = { ".html": "text/html; charset=utf-8", ".css": "text/css", ".js": "text/javascript", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".xml": "application/xml" };

const server = createServer(async (req, res) => {
    try {
        const path = new URL(req.url, "http://127.0.0.1").pathname;
        let target = resolve(publicRoot, `.${decodeURIComponent(path)}`);
        assert(target === publicRoot || target.startsWith(`${publicRoot}${sep}`));
        if ((await stat(target)).isDirectory()) target = resolve(target, "index.html");
        res.writeHead(200, { "Content-Type": mimes[extname(target)] || "application/octet-stream" });
        res.end(await readFile(target));
    } catch {
        res.writeHead(404);
        res.end();
    }
});

await new Promise((done) => server.listen(0, "127.0.0.1", done));
const origin = `http://127.0.0.1:${server.address().port}`;
const article = "/articles/rosenberger-gfc-expanded-beam-automotive/";
const languages = ["de", "en", "zh-Hans", "ja", "ko", "fr", "it", "es", "ru", "pt", "tr", "fa"];
const rightToLeft = new Set(["fa"]);
const layouts = [
    { name: "desktop", viewport: { width: 1440, height: 1000 } },
    { name: "tablet", viewport: { width: 768, height: 1024 }, hasTouch: true },
    { name: "mobile", viewport: { width: 320, height: 800 }, isMobile: true, hasTouch: true },
];
const externalRequests = [];
const browserErrors = [];

async function newCheckedContext(browser, options = {}) {
    const context = await browser.newContext({ ...options, serviceWorkers: "block" });
    await context.route("**/*", (route) => {
        const url = route.request().url();
        if (new URL(url).origin === origin) return route.continue();
        externalRequests.push(url);
        return route.abort();
    });
    context.on("response", (response) => {
        if (response.status() >= 400) browserErrors.push(`${response.status()} ${response.url()}`);
    });
    context.on("page", (tab) => tab.on("pageerror", (error) => browserErrors.push(error.message)));
    return context;
}

function homePath(language) {
    return language === "de" ? "/" : `/${language}/`;
}

async function checkPage(page, route, language) {
    const result = await page.goto(origin + route);
    assert(result?.ok(), `Could not load ${route}`);
    const html = page.locator("html");
    assert.equal(await html.getAttribute("lang"), language, route);
    assert.equal(await page.locator("main h1").count(), 1, route);
    const state = await page.evaluate(async () => ({
        width: document.documentElement.scrollWidth,
        viewport: window.innerWidth,
        background: getComputedStyle(document.body).backgroundColor,
        direction: getComputedStyle(document.documentElement).direction,
        local: localStorage.length,
        session: sessionStorage.length,
        cookies: document.cookie,
        databases: (await indexedDB.databases()).length,
        cache: "caches" in window ? (await caches.keys()).length : 0,
    }));
    assert.equal(state.viewport, page.viewportSize().width, `${route} expanded the visible viewport`);
    assert.equal(state.width, state.viewport, `${route} overflows at ${state.viewport}px`);
    assert.equal(state.background, "rgb(255, 255, 255)", route);
    assert.equal(state.direction, rightToLeft.has(language) ? "rtl" : "ltr", route);
    assert.deepEqual([state.local, state.session, state.cookies, state.databases, state.cache], [0, 0, "", 0, 0], route);
}

async function sampleArticle(language) {
    if (language === "de" || language === "en") return `/${language === "en" ? "en/" : ""}${article.slice(1)}`;
    const directory = resolve(publicRoot, language, "articles");
    let entries;
    try { entries = await readdir(directory, { withFileTypes: true }); }
    catch (error) {
        if (error.code === "ENOENT") return undefined;
        throw error;
    }
    const slugs = entries.filter((entry) => entry.isDirectory()).map((entry) => entry.name).sort();
    const slug = slugs.find((name) => article.endsWith(`/${name}/`)) ?? slugs[0];
    return slug && `/${language}/articles/${slug}/`;
}

let browser;
try {
    browser = await chromium.launch({ channel: "chrome", headless: true });
    const desktop = await newCheckedContext(browser, { viewport: layouts[0].viewport });
    const page = await desktop.newPage();
    assert((await page.goto(origin)).ok());
    assert.equal(await page.locator("html").getAttribute("lang"), "de");
    assert.match(await page.locator("main h1").innerText(), /Industrie/);
    await page.keyboard.press("Tab");
    assert(await page.locator("a.skip:focus-visible").isVisible());
    await page.keyboard.press("Enter");
    assert.equal(new URL(page.url()).hash, "#main");
    const wires = page.locator(".wiring--wide path");
    assert.equal(await wires.count(), await page.locator(".harness li").count());
    await page.locator(".search-link").click();
    assert.equal(new URL(page.url()).pathname, "/archive/");
    await page.locator("#search").waitFor();
    await page.waitForFunction(() => document.activeElement?.id === "search", null, { timeout: 5000 });
    const cards = page.locator("[data-article]");
    const visibleCards = page.locator("[data-article]:visible");
    const gfcCard = cards.filter({ has: page.locator(`a[href="${article}"]`) });
    const totalCards = await cards.count();
    assert(totalCards >= 5);
    await page.locator("#search").fill("Rosenberger");
    assert(await gfcCard.isVisible());
    const matches = await visibleCards.allTextContents();
    assert(matches.length > 0 && matches.length < totalCards);
    assert(matches.every((text) => /Rosenberger/i.test(text)));
    const anotherCategory = await page.locator('[data-filter=category] option').evaluateAll((options) =>
        options.map((option) => option.value).find((value) => value && value !== "all" && value !== "optical" && value !== "connector"));
    assert(anotherCategory);
    await page.locator('[data-filter=category]').selectOption(anotherCategory);
    assert.equal(await gfcCard.isVisible(), false);
    assert.equal(await page.locator(`[data-article]:visible:not([data-category="${anotherCategory}"])`).count(), 0);
    assert.equal(new URL(page.url()).searchParams.get("category"), anotherCategory);
    await page.reload();
    assert.equal(await page.locator("#search").inputValue(), "Rosenberger");
    assert.equal(await page.locator('[data-filter=category]').inputValue(), anotherCategory);
    await page.locator("#reset").click();
    assert.equal(new URL(page.url()).search, "");
    await page.locator("#date-from").fill("2099-01-01");
    assert.equal(await visibleCards.count(), 0);
    assert(await page.locator("#no-results").isVisible());
    await page.locator("#reset").click();
    assert.equal(await page.locator("#no-results").isVisible(), false);
    if (screenshots) {
        await mkdir(screenshots, { recursive: true });
        await page.goto(origin);
        await page.evaluate(() => window.scrollTo(0, 0));
        await page.screenshot({ path: resolve(screenshots, "desktop-de.png") });
        await page.goto(`${origin}/archive/`);
    }
    await gfcCard.locator(`h2 a[href="${article}"]`).click();
    assert.equal(new URL(page.url()).pathname, article);
    const figures = page.locator("article figure");
    assert.equal(await figures.count(), 2);
    for (const figure of await figures.all()) {
        const image = figure.locator("img");
        await image.scrollIntoViewIfNeeded();
        await image.evaluate((img) => img.decode());
        assert(await image.evaluate((img) => img.naturalWidth > 100));
        assert.match(await figure.getByRole("link", { name: "Image: Rosenberger" }).getAttribute("href"), /^https:\/\/www\.rosenberger\.com\//);
        assert(await figure.getByRole("link", { name: "Nutzungsrechte" }).isVisible());
    }
    await page.locator(".languages summary").click();
    await page.locator('.article-languages a[lang="en"]').click();
    assert.equal(new URL(page.url()).pathname, `/en${article}`);
    assert.equal(await page.locator("html").getAttribute("lang"), "en");
    assert.match(await page.locator("article").innerText(), /Research and curation: Amir Mobasheraghdam/);
    await page.getByRole("navigation", { name: "Main navigation" }).getByRole("link", { name: "Archive" }).click();
    assert.equal(new URL(page.url()).pathname, "/en/archive/");
    const organization = "Rosenberger Hochfrequenztechnik GmbH & Co. KG";
    const archiveGfc = cards.filter({ has: page.locator(`a[href="/en${article}"]`) });
    const archiveExact = page.locator(`[data-article][data-organization="${organization}"]`);
    await page.locator('[data-filter=organization]').selectOption({ label: organization });
    assert.equal(await page.locator('[data-filter=organization] option').filter({ hasText: /^Rosenberger/ }).count(), 1);
    assert(await archiveGfc.isVisible());
    assert.equal(await visibleCards.count(), await archiveExact.count());
    assert.deepEqual(await page.evaluate(() => [localStorage.length, sessionStorage.length, document.cookie]), [0, 0, ""]);
    assert.deepEqual(await desktop.cookies(), []);
    const catalogue = JSON.parse(await readFile(new URL("../content/articles.json", import.meta.url), "utf-8"));
    const approved = catalogue.filter((item) => item.published_at);
    for (const language of languages) {
        for (const item of approved) {
            const route = `${homePath(language)}articles/${item.slug}/`;
            await checkPage(page, route, language);
            assert.equal(await page.locator(".article-languages a").count(), languages.length, route);
            assert(await page.locator("article .source-highlight a[href^='https://']").count(), route);
            const media = page.locator("article figure.evidence-image");
            assert.equal(await media.count(), 1 + (item.figures?.length ?? 0), route);
            for (const figure of await media.all()) {
                const image = figure.locator("img");
                await image.scrollIntoViewIfNeeded();
                assert(await image.evaluate(async (element) => {
                    await element.decode();
                    return element.naturalWidth > 100 && Boolean(element.alt);
                }), route);
                assert.equal(await figure.locator("figcaption a[href^='https://']").count(), 2, route);
            }
        }
    }
    const articleRoutes = new Map(await Promise.all(languages.map(async (language) => [language, await sampleArticle(language)])));
    let responsivePages = 0;
    for (const { name, ...options } of layouts) {
        const context = await newCheckedContext(browser, options);
        const tab = await context.newPage();
        for (const language of languages) {
            const route = homePath(language);
            await checkPage(tab, route, language);
            responsivePages += 1;
            await tab.locator(".languages summary").click();
            const editionLinks = tab.locator("nav.edition-languages a");
            const panel = await tab.locator("nav.edition-languages").boundingBox();
            assert(panel.x >= 0 && panel.x + panel.width <= tab.viewportSize().width, `${route} language menu leaves the screen`);
            const targets = await editionLinks.evaluateAll((links) => links.map((link) => ({
                language: link.lang, path: new URL(link.href).pathname, width: link.offsetWidth, height: link.offsetHeight,
            })));
            assert.equal(targets.length, languages.length, route);
            assert.deepEqual(new Set(targets.map((target) => target.language)), new Set(languages), route);
            for (const target of targets) {
                assert.equal(target.path, homePath(target.language), route);
                assert(target.width >= 24 && target.height >= 24, `${route} has a small ${target.language} language target`);
            }
            if (screenshots && ((name === "mobile" && language === "fa") || (name === "tablet" && language === "en"))) {
                await tab.screenshot({ path: resolve(screenshots, `${name}-${language}.png`) });
            }
            const translatedArticle = articleRoutes.get(language);
            if (translatedArticle) {
                await checkPage(tab, translatedArticle, language);
                responsivePages += 1;
                assert(await tab.locator("main article h2").count() >= 3, translatedArticle);
                assert(await tab.locator("article .source-highlight a[href^='https://']").count() >= 1, translatedArticle);
                const switchTargets = await tab.locator(".article-languages a").evaluateAll((links) => links.map((link) => ({
                    language: link.lang,
                    path: new URL(link.href).pathname,
                })));
                const slug = translatedArticle.split("/").at(-2);
                for (const target of switchTargets) {
                    assert.equal(target.path, `${homePath(target.language)}articles/${slug}/`, translatedArticle);
                }
            }
            for (const section of ["manufacturers", "countries", "topics", "archive", "daily"]) {
                await checkPage(tab, `${route}${section}/`, language);
                responsivePages += 1;
                assert.equal(await tab.locator("nav.edition-languages a").count(), languages.length);
            }
        }
        for (const route of ["/en/archive/", "/en/manufacturers/"]) {
            await checkPage(tab, route, "en");
            responsivePages += 1;
        }
        assert.deepEqual(await context.cookies(), [], name);
        await context.close();
    }
    const plainContext = await newCheckedContext(browser, { javaScriptEnabled: false });
    const plain = await plainContext.newPage();
    assert((await plain.goto(origin + "/en/archive/")).ok());
    assert.equal(await plain.locator("#search-controls").isVisible(), false);
    assert(await plain.locator("[data-article]:visible").count() >= 5);
    await plain.locator(`[data-article] h2 a[href="/en${article}"]`).click();
    assert.equal(new URL(plain.url()).pathname, `/en${article}`);
    assert.deepEqual(externalRequests, []);
    assert.deepEqual(browserErrors, []);
    const registry = JSON.parse(await readFile(new URL("../content/article_videos.json", import.meta.url), "utf-8"));
    const videoArticles = approved.filter(item => registry[item.slug]?.videos.some(video => video.mode === "embed"));
    let consentChecks = 0;
    for (const { name, ...options } of layouts) {
        const context = await browser.newContext({ ...options, serviceWorkers: "block" });
        let allowedPlayer = null;
        const requests = [];
        await context.route("**/*", async intercepted => {
            const url = intercepted.request().url();
            if (new URL(url).origin === origin) return intercepted.continue();
            requests.push(url);
            assert.equal(url, allowedPlayer, "Unexpected third-party request before consent");
            return intercepted.fulfill({ contentType: "text/html", body: "<!doctype html><title>Player fixture</title><p>Player loaded</p>" });
        });
        const tab = await context.newPage();
        for (const language of ["de", "fa"]) {
            for (const item of videoArticles) {
                allowedPlayer = null;
                requests.length = 0;
                const path = `${homePath(language)}articles/${item.slug}/`;
                await checkPage(tab, path, language);
                assert.equal(await tab.locator("iframe").count(), 0, path);
                assert.deepEqual(requests, [], path);
                const consent = tab.locator(".video-toggle").first();
                assert(await consent.isVisible(), path);
                allowedPlayer = await consent.getAttribute("data-player");
                const expectedOrigin = new URL(allowedPlayer).origin;
                assert(["https://www.youtube-nocookie.com", "https://player.vimeo.com", "https://www.linkedin.com"].includes(expectedOrigin));
                await consent.click();
                const frame = tab.locator(".video-player iframe");
                assert.equal(await frame.getAttribute("src"), allowedPlayer, path);
                assert.match(await frame.getAttribute("allow"), /autoplay 'none'/, path);
                await tab.frameLocator(".video-player iframe").getByText("Player loaded").waitFor();
                assert.deepEqual(requests, [allowedPlayer], path);
                const viewport = tab.viewportSize();
                const bounds = await frame.boundingBox();
                assert(bounds.width <= viewport.width && bounds.height >= 200, `${name} ${path}: ${JSON.stringify(bounds)}`);
                await consent.click();
                assert.equal(await tab.locator("iframe").count(), 0, path);
                assert.equal(await consent.getAttribute("aria-expanded"), "false", path);
                consentChecks++;
            }
        }
        assert.deepEqual(await context.cookies(), [], name);
        await context.close();
    }
    console.log(`Consent-gated player fixtures passed ${consentChecks} responsive cases. No provider request before activation.`);
    const testedArticles = [...articleRoutes].filter(([, route]) => route).map(([code]) => code);
    console.log(`Chromium checked ${responsivePages} responsive page loads and ${approved.length * languages.length} full article loads with decoded original images. Sampled responsive editions: ${testedArticles.join(", ")}. Search, figure credits, first-party requests and zero browser storage passed.`);
} finally {
    await browser?.close();
    server.close();
}
