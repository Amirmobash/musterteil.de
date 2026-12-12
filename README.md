# musterteil.de | Industrial Innovation Radar

Deutsch and English reporting on cables, connectors, energy chains and industrial production. Research and curation by Amir Mobasheraghdam. The public catalogue contains AI-assisted editorial articles and links to their technical sources.

## Build and preview

Use Python 3.11 or newer. From this checkout run:

```sh
python scripts/build_magazine.py
python tests/check_site.py dist
python -m http.server 8000 --bind 127.0.0.1 --directory dist
```

Open [Deutsch](http://127.0.0.1:8000/) or [English](http://127.0.0.1:8000/en/). The homepage and archive contain text search and filters. Language switching stays on the equivalent page. The preview blocks indexing and emits empty RSS feeds. Only `dist` is served, which keeps the catalogue, scripts and private research material outside the site.

On Windows, if the existing preview directory cannot be replaced, build and serve a fresh snapshot using `--output dist-preview-YYYY-MM-DD` or `--output dist-preview-YYYY-MM-DD-HHMMSS`. Use that same directory for the tests and preview server.

For the browser smoke test, use Node.js and the Playwright package bundled with Codex, with Google Chrome installed. Set `MAGAZINE_PLAYWRIGHT_PATH` to an existing Playwright installation when running elsewhere.

```sh
node tests/check_browser.mjs dist
```

## Editorial catalogue

The paired German and English article texts live in `content/articles.json`. Keep dates distinct for the social post, original publication, product introduction, patent publication or grant, discovery and site publication. Leave unverified dates empty. Add manufacturer, official patent, paper, drawing, image and technical video links as applicable. Run the build and site checks after editing the catalogue.

Keep approved original images in `assets/media` with bilingual alt text, image credit, direct source URL and recorded republication permission. Put other visual material in the source list as an ordinary hyperlink. Search uses the loaded page and a local script. The site uses local styles and system fonts and makes no automatic third-party requests.

## Production release

The `--release` build requires an approved release configuration and approved article records. It serves only approved articles and uses their publication dates for daily editions, RSS and article metadata. To verify ownership by HTML tag, add the Search Console verification token to `search_console_verification` in `publication.json`. See [release and rollback](docs/RELEASE.md) for publication and GitHub Pages checks. Keep deployment blocked until the legal and editorial gate passes.
