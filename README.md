# musterteil.de | Industrial Innovation Radar

Reporting on cables, connectors, energy chains and industrial production in twelve languages. Research and curation by Amir Mobasheraghdam. The public catalogue contains AI-assisted editorial articles and their technical sources.

## Build and preview

Use Python 3.12 or newer. The build needs only the standard library. From this checkout run:

```sh
python scripts/build_magazine.py
python tests/check_site.py dist
python -m http.server 8000 --bind 127.0.0.1 --directory dist
```

Open [Deutsch](http://127.0.0.1:8000/) or [English](http://127.0.0.1:8000/en/). The archive contains text search and filters. Language switching stays on the equivalent page. The preview blocks indexing and emits empty RSS feeds. Only `dist` is served, which keeps the catalogue, scripts and private research material outside the site.

On Windows, if the existing preview directory cannot be replaced, build and serve a fresh snapshot using `--output dist-preview-YYYY-MM-DD` or `--output dist-preview-YYYY-MM-DD-HHMMSS`. Use that same directory for the tests and preview server.

For the browser smoke test, use Node.js and the Playwright package bundled with Codex, with Google Chrome installed. Set `MAGAZINE_PLAYWRIGHT_PATH` to an existing Playwright installation when running elsewhere.

```sh
node tests/check_browser.mjs dist
```

## Structure

| Path | Purpose |
| --- | --- |
| `scripts/build_magazine.py` | Pages, feeds and sitemap |
| `scripts/layout.py` | Page shell and shared components for every language |
| `scripts/catalogue.py` | Loading and validation of articles, translations and images |
| `scripts/localized_editions.py` | Languages, routes and content-security policy |
| `content/interface.json` | Interface text in twelve languages |
| `assets/edition.css` | The only stylesheet, see [DESIGN.md](DESIGN.md) |

Run `python scripts/make_previews.py` (needs Pillow) after adding an image larger than 150 KB. It creates smaller delivery copies and binds them to the SHA-256 of the approved original.

## Editorial catalogue

The paired German and English article texts live in `content/articles.json`. Keep dates distinct for the social post, original publication, product introduction, patent publication or grant, discovery and site publication. Leave unverified dates empty. Add manufacturer, official patent, paper, drawing, image and technical video links as applicable. Run the build and site checks after editing the catalogue.

Keep approved original images in `assets/media` with bilingual alt text, image credit, direct source URL and recorded republication permission. Put other visual material in the source list as an ordinary hyperlink. Search uses the loaded page and a local script. The site uses local styles and fonts and makes no automatic third-party requests.

## Production release

The `--release` build requires approved articles and matching legal-page fingerprints. GitHub Pages publishes the static snapshot from the root of `main`. Run `python scripts/stage_site.py` to build, test and prepare the snapshot before committing. The [release procedure](docs/RELEASE.md) covers verification and rollback.
