// Browser checks: layout, search, redirects, image decoding, privacy and video consent.
import assert from "node:assert/strict";
import { createServer } from "node:http";
import { readFile, stat } from "node:fs/promises";
import { extname, resolve, sep } from "node:path";
import { createRequire } from "node:module";

const { chromium } = createRequire(import.meta.url)(process.env.MAGAZINE_PLAYWRIGHT_PATH || "playwright");
const root = resolve(process.argv[2] || "dist");
const types = { ".html": "text/html; charset=utf-8", ".css": "text/css", ".js": "text/javascript", ".png": "image/png", ".jpg": "image/jpeg", ".webp": "image/webp", ".svg": "image/svg+xml", ".xml": "application/xml", ".woff2": "font/woff2" };
const server = createServer(async (req, res) => {
    try {
        let target = resolve(root, `.${decodeURIComponent(new URL(req.url, "http://127.0.0.1").pathname)}`);
        assert(target === root || target.startsWith(root + sep));
        if ((await stat(target)).isDirectory()) target = resolve(target, "index.html");
        res.writeHead(200, { "Content-Type": types[extname(target)] || "application/octet-stream" });
        res.end(await readFile(target));
    } catch {
        res.writeHead(404);
        res.end();
    }
});
await new Promise((done) => server.listen(0, "127.0.0.1", done));
const origin = `http://127.0.0.1:${server.address().port}`;
const read = async (name) => JSON.parse(await readFile(new URL(`../content/${name}`, import.meta.url), "utf-8"));
const articles = (await read("articles.json")).filter((item) => item.published_at);
const awaiting = await read("awaiting_review.json");
const registry = await read("article_videos.json");
const sitemap = await readFile(resolve(root, "sitemap.xml"), "utf-8");
const routes = [...sitemap.matchAll(/<loc>https:\/\/musterteil\.de([^<]*)/g)].map((match) => match[1]);
const viewports = [{ width: 1440, height: 1000 }, { width: 768, height: 1024 }, { width: 320, height: 800 }];
const gfc = "/articles/rosenberger-gfc-expanded-beam-automotive/";
const external = [];
const errors = [];

async function context(browser, options = {}) {
    const created = await browser.newContext({ ...options, serviceWorkers: "block" });
    await created.route("**/*", (route) => {
        const url = route.request().url();
        if (new URL(url).origin === origin) return route.continue();
        external.push(url);
        return route.abort();
    });
    created.on("response", (response) => { if (response.status() >= 400) errors.push(`${response.status()} ${response.url()}`); });
    created.on("page", (page) => page.on("pageerror", (error) => errors.push(error.message)));
    return created;
}

async function checkPage(page, route) {
    assert((await page.goto(origin + route)).ok(), route);
    const state = await page.evaluate(() => ({
        lang: document.documentElement.lang, headings: document.querySelectorAll("main h1").length,
        width: document.documentElement.scrollWidth, viewport: innerWidth, background: getComputedStyle(document.body).backgroundColor,
        stored: [localStorage.length, sessionStorage.length, document.cookie],
    }));
    assert.equal(state.lang, "en", route);
    assert.equal(state.headings, 1, route);
    assert.equal(state.width, state.viewport, `${route} overflows at ${state.viewport}px`);
    assert.equal(state.background, "rgb(255, 255, 255)", route);
    assert.deepEqual(state.stored, [0, 0, ""], route);
}

const browser = await chromium.launch({ channel: "chrome", headless: true });
try {
    for (const viewport of viewports) {
        const session = await context(browser, { viewport });
        const page = await session.newPage();
        for (const route of routes) await checkPage(page, route);
        assert.deepEqual(await session.cookies(), []);
        await session.close();
    }

    const session = await context(browser, { viewport: viewports[0] });
    const page = await session.newPage();
    await page.goto(origin);
    await page.keyboard.press("Tab");
    assert(await page.locator("a.skip:focus-visible").isVisible());
    assert.equal(await page.locator(".wiring--wide path").count(), await page.locator(".harness li").count());
    assert.equal(await page.locator(".scale").count(), (await read("comparisons.json")).length);
    await page.locator(".search-link").click();
    assert.equal(new URL(page.url()).pathname, "/archive/");
    await page.waitForFunction(() => document.activeElement?.id === "search", null, { timeout: 5000 });
    const visible = page.locator("[data-article]:visible");
    assert.equal(await visible.count(), articles.length);
    await page.locator("#search").fill("Rosenberger");
    const found = await visible.allTextContents();
    assert(found.length > 0 && found.length < articles.length && found.every((text) => /Rosenberger/i.test(text)));
    await page.locator("[data-filter=category]").selectOption("quality");
    assert.equal(await visible.count(), 0);
    assert(await page.locator("#no-results").isVisible());
    await page.reload();
    assert.equal(await page.locator("#search").inputValue(), "Rosenberger");
    assert.equal(await page.locator("[data-filter=category]").inputValue(), "quality");
    await page.locator("#reset").click();
    assert.equal(new URL(page.url()).search, "");
    assert.equal(await visible.count(), articles.length);

    for (const item of articles) {
        await page.goto(`${origin}/articles/${item.slug}/`);
        assert(await page.locator("article .source-highlight a[href^='https://']").count(), item.slug);
        const figures = page.locator("article figure.evidence-image");
        assert.equal(await figures.count(), (item.image ? 1 : 0) + (item.figures?.length ?? 0), item.slug);
        for (const figure of await figures.all()) {
            const image = figure.locator("img");
            await image.scrollIntoViewIfNeeded();
            assert(await image.evaluate(async (element) => { await element.decode(); return element.naturalWidth > 100 && Boolean(element.alt); }), item.slug);
            assert.equal(await figure.locator("figcaption a[href^='https://']").count(), 2, item.slug);
        }
        assert.match(await page.locator(".byline").innerText(), /Amir Mobasheraghdam/, item.slug);
        assert.equal(/AI-assisted/.test(await page.locator(".byline").innerText()), awaiting.includes(item.slug), item.slug);
    }

    for (const code of ["en", "fa", "zh-Hans"]) {
        await page.goto(`${origin}/${code}${gfc}`);
        await page.waitForURL(origin + gfc);
    }
    for (const route of ["/en/impressum/", "/en/privacy/", "/impressum/", "/privacy/"]) {
        assert((await page.goto(origin + route)).ok());
        assert.equal(await page.locator("address").count(), 1, route);
    }
    await session.close();

    const plain = await context(browser, { javaScriptEnabled: false });
    const still = await plain.newPage();
    await still.goto(`${origin}/archive/`);
    assert.equal(await still.locator("#search-controls").isVisible(), false);
    assert.equal(await still.locator("[data-article]:visible").count(), articles.length);
    await plain.close();
    assert.deepEqual(external, []);
    assert.deepEqual(errors, []);

    let consentChecks = 0;
    for (const viewport of viewports) {
        const guarded = await browser.newContext({ viewport, serviceWorkers: "block" });
        let allowed = null;
        const requests = [];
        await guarded.route("**/*", (route) => {
            const url = route.request().url();
            if (new URL(url).origin === origin) return route.continue();
            requests.push(url);
            assert.equal(url, allowed, "Third-party request before consent");
            return route.fulfill({ contentType: "text/html", body: "<!doctype html><title>Player</title><p>Player loaded</p>" });
        });
        const tab = await guarded.newPage();
        for (const item of articles.filter(({ slug }) => registry[slug]?.videos.some(({ mode }) => mode === "embed"))) {
            allowed = null;
            requests.length = 0;
            await checkPage(tab, `/articles/${item.slug}/`);
            assert.equal(await tab.locator("iframe").count(), 0);
            const consent = tab.locator(".video-toggle").first();
            allowed = await consent.getAttribute("data-player");
            await consent.click();
            await tab.frameLocator(".video-player iframe").getByText("Player loaded").waitFor();
            assert.deepEqual(requests, [allowed]);
            assert((await tab.locator(".video-player iframe").boundingBox()).width <= viewport.width);
            await consent.click();
            assert.equal(await tab.locator("iframe").count(), 0);
            consentChecks++;
        }
        assert.deepEqual(await guarded.cookies(), []);
        await guarded.close();
    }
    console.log(`Passed: ${routes.length} pages at ${viewports.length} sizes, ${articles.length} articles with decoded images, search, redirects, ${consentChecks} video consent checks, no third-party requests or storage.`);
} finally {
    await browser.close();
    server.close();
}
