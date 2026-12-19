"""Draw a comparison of documented values as an article image, in the style of "Drawn to scale".

Usage: python scripts/make_figure.py figure.json assets/media/name.png
The JSON holds `title`, `kind` (length, diameter or count), `unit`, `values` and `note`,
as in content/comparisons.json. Needs the Python Playwright package and Google Chrome.
"""

import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

from layout import esc, scale_drawing


ROOT = Path(__file__).resolve().parents[1]
STYLE = """
html, body { background: #f36c18 !important; } body { width: 1500px; height: 1000px; padding: 70px 90px; display: flex; flex-direction: column; }
h1 { font-size: 70px; font-weight: 800; margin-bottom: auto; }
.scale { display: block; } .scale dl { gap: 34px; margin: 40px 0 36px; } .scale dt { font-size: 34px; } .scale strong { font-size: 66px; }
.scale-length svg { height: 62px; } .scale-diameter { grid-template-columns: repeat(2, 420px) !important; } .scale-count svg { max-width: 760px; }
.scale figcaption { font-size: 32px; }
"""


def main():
    row = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    css = (ROOT / "assets/edition.css").read_text(encoding="utf-8")
    css = css.replace("font-display: optional", "font-display: block").replace('url("fonts/', 'url("assets/fonts/')
    page = ROOT / ".figure.html"
    page.write_text(f'<!doctype html><meta charset="utf-8"><style>{css}{STYLE}</style>'
                    f'<h1>{esc(row["title"])}</h1><figure class="scale">{scale_drawing(row)}<figcaption>{esc(row["note"])}</figcaption></figure>',
                    encoding="utf-8")
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel="chrome")
            tab = browser.new_page(viewport={"width": 1500, "height": 1000})
            tab.goto(page.as_uri())
            tab.evaluate("document.fonts.ready.then(() => true)")
            tab.wait_for_timeout(300)
            tab.screenshot(path=sys.argv[2])
            browser.close()
    finally:
        page.unlink()


if __name__ == "__main__":
    main()
