import assert from "node:assert/strict";
import { createServer } from "node:http";
import { mkdir, readFile, stat } from "node:fs/promises";
import { homedir } from "node:os";
import { resolve, extname, sep } from "node:path";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const bundled = resolve(homedir(), ".cache", "codex-runtimes", "codex-primary-runtime", "dependencies", "node", "node_modules", "playwright");
const { chromium } = require(process.env.MAGAZINE_PLAYWRIGHT_PATH || bundled);
const publicRoot = resolve(process.argv[2] || "dist");
const screenshots = process.argv[3] && resolve(process.argv[3]);
const mimes = { ".html": "text/html; charset=utf-8", ".css": "text/css", ".js": "text/javascript", ".png": "image/png", ".jpg": "image/jpeg", ".xml": "application/xml" };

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
let browser;
try {
    browser = await chromium.launch({ channel: "chrome", headless: true });
    const desktop = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
    const externals = [];
    const errors = [];
    desktop.on("request", (request) => {
        const url = request.url();
        if (!url.startsWith(`${origin}/`)) externals.push(url);
    });
    const page = await desktop.newPage();
    page.on("pageerror", (error) => errors.push(error.message));
    page.on("response", (response) => {
        if (response.status() >= 400) errors.push(`${response.status()} ${response.url()}`);
    });
    assert((await page.goto(origin)).ok());
    await page.locator("#search").waitFor();
    assert.equal(await page.locator("html").getAttribute("lang"), "de");
    assert.match(await page.locator("main h1").innerText(), /Industrie/);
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
    await page.locator('[data-filter=category]').selectOption("winding");
    assert.equal(await gfcCard.isVisible(), false);
    assert.equal(await page.locator('[data-article]:visible:not([data-category="winding"])').count(), 0);
    await page.locator("#reset").click();
    await page.locator("#date-from").fill("2099-01-01");
    assert.equal(await visibleCards.count(), 0);
    await page.locator("#reset").click();
    if (screenshots) {
        await mkdir(screenshots, { recursive: true });
        await page.screenshot({ path: resolve(screenshots, "desktop-de.png"), fullPage: true });
    }
    await gfcCard.locator(`a[href="${article}"]`).click();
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
    await page.locator("header .lang").click();
    assert.equal(new URL(page.url()).pathname, `/en${article}`);
    assert.equal(await page.locator("html").getAttribute("lang"), "en");
    assert.match(await page.locator("article").innerText(), /Research and curation: Amir Mobasheraghdam/);
    await page.getByRole("navigation", { name: "Main navigation" }).getByRole("link", { name: "Archive" }).click();
    assert.equal(new URL(page.url()).pathname, "/en/archive/");
    const organization = "Rosenberger Hochfrequenztechnik";
    const archiveGfc = cards.filter({ has: page.locator(`a[href="/en${article}"]`) });
    const archiveExact = page.locator(`[data-article][data-organization="${organization}"]`);
    await page.locator('[data-filter=organization]').selectOption({ label: organization });
    assert(await archiveGfc.isVisible());
    assert.equal(await visibleCards.count(), await archiveExact.count());
    assert.deepEqual(await page.evaluate(() => [localStorage.length, sessionStorage.length, document.cookie]), [0, 0, ""]);
    assert.deepEqual(await desktop.cookies(), []);
    assert.deepEqual(externals, []);
    assert.deepEqual(errors, []);

    const mobile = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, deviceScaleFactor: 1, hasTouch: true });
    const small = await mobile.newPage();
    for (const route of ["/en/", `/en${article}`, "/en/archive/"]) {
        assert((await small.goto(origin + route)).ok());
        const dimensions = await small.evaluate(() => [document.documentElement.scrollWidth, innerWidth]);
        assert.equal(dimensions[0], dimensions[1], route);
        if (screenshots && route === "/en/") await small.screenshot({ path: resolve(screenshots, "mobile-en.png"), fullPage: true });
    }
    const plainContext = await browser.newContext({ javaScriptEnabled: false });
    const plain = await plainContext.newPage();
    assert((await plain.goto(origin + "/en/archive/")).ok());
    assert.equal(await plain.locator("#search-controls").isVisible(), false);
    assert(await plain.locator("[data-article]:visible").count() >= 5);
    await plain.locator(`[data-article] a[href="/en${article}"]`).click();
    assert.equal(new URL(plain.url()).pathname, `/en${article}`);
    console.log("Chromium checked German and English home, search, archive, article artwork, language switching, first-party requests and mobile layout.");
} finally {
    await browser?.close();
    server.close();
}
