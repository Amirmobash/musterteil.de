import assert from "node:assert/strict";
import { createServer } from "node:http";
import { readFile, stat } from "node:fs/promises";
import { homedir } from "node:os";
import { extname, resolve, sep } from "node:path";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const bundled = resolve(homedir(), ".cache", "codex-runtimes", "codex-primary-runtime", "dependencies", "node", "node_modules", "playwright");
const { chromium } = require(process.env.MAGAZINE_PLAYWRIGHT_PATH || bundled);
const registry = JSON.parse(await readFile(new URL("../content/article_videos.json", import.meta.url), "utf-8"));
const rootArgument = process.argv.indexOf("--root");
const directory = resolve(rootArgument < 0 ? "dist" : process.argv[rootArgument + 1]);
const live = process.argv.includes("--live");
const articleArgument = process.argv.indexOf("--article");
const selected = articleArgument < 0 ? null : process.argv[articleArgument + 1];
const types = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".jpg": "image/jpeg", ".png": "image/png", ".webp": "image/webp" };
const server = createServer(async (req, res) => {
    try {
        const path = resolve(directory, "." + new URL(req.url, "http://127.0.0.1").pathname);
        assert(path === directory || path.startsWith(directory + sep));
        const file = (await stat(path)).isDirectory() ? resolve(path, "index.html") : path;
        res.writeHead(200, { "Content-Type": types[extname(file)] || "application/octet-stream" });
        res.end(await readFile(file));
    } catch { res.writeHead(404); res.end(); }
});

if (!live) await new Promise(done => server.listen(0, "127.0.0.1", done));
const origin = live ? "https://musterteil.de" : `http://127.0.0.1:${server.address().port}`;
const browser = await chromium.launch({ channel: "chrome", headless: true });
let failures = 0;
try {
    for (const [slug, review] of Object.entries(registry)) {
        if (selected && !slug.startsWith(selected)) continue;
        const videos = review.videos.filter(video => video.mode === "embed");
        if (videos.length === 0) continue;
        const context = await browser.newContext({ viewport: { width: 1100, height: 900 }, serviceWorkers: "block" });
        const page = await context.newPage();
        let externalCount = 0;
        page.on("request", request => { if (new URL(request.url()).origin !== origin) externalCount++; });
        try {
            await page.goto(`${origin}/en/articles/${slug}/`);
            assert.equal(await page.locator("iframe").count(), 0);
            assert.equal(externalCount, 0);
            assert.deepEqual(await context.cookies(), []);
            for (const [index, video] of videos.entries()) {
                const button = page.locator(".video-toggle").nth(index);
                await button.click();
                const frameElement = page.locator(".video-player iframe");
                await frameElement.waitFor();
                const handle = await frameElement.elementHandle();
                const frame = await handle.contentFrame();
                if (!frame) throw Error("No provider frame");
                const reject = frame.getByRole("button", { name: /reject non-essential|reject all|nur notwendige|ablehnen|nicht zustimmen/i }).first();
                const play = frame.locator(".ytp-large-play-button:visible, .vjs-big-play-button:visible, .player button[aria-label='Play']:visible, button[aria-label='Play video']:visible, button[aria-label='Play']:visible, button[aria-label='Video abspielen']:visible").first();
                const media = frame.locator("video").first();
                await media.waitFor({ state: "attached", timeout: 18000 });
                if (video.provider === "linkedin") {
                    await reject.waitFor({ state: "visible", timeout: 5000 }).catch(() => {});
                }
                if (await reject.isVisible()) await reject.click({ timeout: 5000 });
                const before = await media.evaluate(element => ({ paused: element.paused, time: element.currentTime }));
                assert(before.paused && before.time < 1, "Player autoplayed");
                try { await play.waitFor({ state: "visible", timeout: 8000 }); }
                catch { /* The provider may use native video controls. */ }
                if (await play.isVisible()) await play.click({ timeout: 12000 });
                else await media.click({ timeout: 12000 });
                await frame.waitForFunction(() => {
                    const video = document.querySelector("video");
                    return video && !video.paused && video.currentTime > 0.25 && video.readyState >= 2;
                }, undefined, { timeout: 18000 });
                const elapsed = await media.evaluate(element => element.currentTime);
                await button.click();
                assert.equal(await page.locator("iframe").count(), 0);
                console.log(JSON.stringify({ slug, provider: video.provider, player: video.source_url, status: "played", elapsed, postConsentRequests: externalCount }));
            }
        } catch (error) {
            failures++;
            const frame = page.frames().find(item => item !== page.mainFrame());
            const diagnostic = frame ? await frame.locator("body").innerText({ timeout: 2000 }).catch(() => "") : "";
            const buttons = frame ? await frame.getByRole("button").evaluateAll(items => items.filter(element => element.getBoundingClientRect().width > 0).map(element => element.getAttribute("aria-label") || element.textContent.trim()).slice(0, 12)).catch(() => []) : [];
            console.log(JSON.stringify({ slug, status: "playback_unverified", reason: String(error.message).split("\n").slice(0, 12).join("\n"), providerMessage: diagnostic.slice(0, 500), buttons }));
        } finally { await context.close(); }
    }
} finally {
    await browser.close();
    if (!live) server.close();
}
if (failures) process.exitCode = 1;
