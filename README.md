# musterteil.de

An engineering magazine on cables, connectors, wire processing machines and the research behind them. Compiled by Amir Mobasheraghdam. Non-commercial.

## Build and preview

Python 3.12 or newer, standard library only.

```sh
python scripts/build_magazine.py
python tests/check_site.py dist
python -m http.server 8000 --bind 127.0.0.1 --directory dist
```

The browser test needs Node.js, Playwright and Google Chrome:

```sh
node tests/check_browser.mjs dist
```

Set `MAGAZINE_PLAYWRIGHT_PATH` if Playwright is installed elsewhere.

## Structure

| Path | Purpose |
| --- | --- |
| `content/articles.json` | Articles with dates, sources and review record |
| `content/comparisons.json` | Values shown in "Drawn to scale" on the homepage |
| `content/interface.json` | Interface text |
| `content/image_rights.json` | Publication rights and SHA-256 of every image |
| `scripts/build_magazine.py` | Pages, feed, redirects and sitemap |
| `scripts/layout.py` | Page shell and components |
| `scripts/catalogue.py` | Loading and validation |
| `assets/edition.css` | The stylesheet, see [DESIGN.md](DESIGN.md) |

Edit these files, never the generated HTML.

## Publish

1. Add or change an article. Use only images with documented reuse rights. For images larger than 150 KB run `python scripts/make_previews.py` (needs Pillow).
2. Run `python scripts/stage_site.py`, then `python scripts/stage_site.py --check` and the browser test.
3. Commit the content together with the generated pages and push `main`. GitHub Pages serves the repository root.

## Rules

- New articles follow [EDITORIAL.md](EDITORIAL.md). Until the editor has read and approved one, it carries a note about AI support.
- Every article links its original sources, separates manufacturer claims from assessment and keeps event, source and publication dates apart.
- No tracking, cookies, forms, advertising or automatic third-party requests. Videos load only after a click.
- The four legal pages change only with the owner's approval. `publication.json` holds their fingerprints. Their address and email appear nowhere else.
- The site is in English. Former language addresses redirect. The earlier translations remain in `content/article_locales.d`. Add a language code to `PUBLIC_EDITIONS` in `scripts/localized_editions.py` to publish one again.
