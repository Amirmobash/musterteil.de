# Editorial routine

This file describes how a new article is researched, written and published. The scheduled editorial run follows it step by step.

## One run, one article

Each run publishes one article, at most two. Work through these stages and stop at the first one that yields a story that meets the rules:

1. News from the last 24 hours, then 7, 30 and 90 days.
2. The current year.
3. Earlier years, starting with 2014 and moving forward. Choose the year with the fewest articles in the archive.

There is almost always a documented development in stage 3, so a run should normally end with an article. If no candidate can be proven from its original source, publish nothing and say why. An invented or doubtful article is worse than a missing one.

## Subjects

Cables, wires, connectors, terminals, crimping, stripping, cutting, soldering, extrusion, harness assembly, energy chains, marking, printing, reels, coiling, packaging, robotics, machine vision, testing, recycling, intralogistics. Include small manufacturers, universities, patents, open-source projects and independent engineers.

Search in English, German, Chinese, Japanese, Korean, French, Italian, Spanish, Russian, Portuguese and Turkish. Change the subject and language from run to run.

Always keep these on the watch list:

- Zumbach SIMAC, inline surface defect detection for cables, pipes and hoses
- Surface accuracy and defect detection for wire
- Cersa MCI, wire, cable and optical fiber measuring instruments
- Optimierung der Datenkabelinspektion (inspection of data cables)
- SIKORA, Nordson BETA LaserMike, Micro-Epsilon, KEYENCE, Cognex, Pixargus, VisioCablePro
- Komax, Schleuniger, Schunk Sonosystems, Rittal, Phoenix Contact, Weidmüller, WAGO, Lapp, Nexans, Prysmian, LEONI, TE Connectivity, Molex, Amphenol, Rosenberger, KEL, JST, Hirose

Good sources with reusable figures: MDPI, Frontiers, arXiv and PubMed Central articles under CC BY, Wikimedia Commons, patent drawings, and press areas that allow editorial use.

## Text

- English, plain and concrete. Short sentences with one thought each. Vary how articles begin.
- State who claims a value. Keep manufacturer claims, measurements and our own assessment apart.
- Name what is missing: test conditions, defect size, line speed, price, delivery date.
- The assessment gives one practical step a workshop can try.
- No advertising language, no filler, no quotations longer than a few words, no copied passages.
- Do not claim that musterteil.de tested anything.

## Dates

`source_date` is the date of the original publication, and the archive sorts by it. A development from 2014 therefore appears under 2014. The day the article went online is recorded separately and never set back.

## Image and video

Every article has an image.

1. Preferred: an original photo or figure of exactly this subject with a documented right to publish. Store it unchanged in `assets/media`, record credit, licence and evidence page. Run `python scripts/make_previews.py` for files above 150 KB.
2. Otherwise: a drawing made from documented values with `python scripts/make_figure.py`. It must show a real comparison from the article.

Never use generated pictures, stock photos, screenshots of other sites or images without permission. Never draw a product as if the drawing were a photo.

Look for an official video of exactly this subject on the channel of the manufacturer, university or author. If the provider allows embedding, add it with `"mode": "embed"` so readers can play it on the page after a click. Otherwise link it with `"mode": "external"` and a reason. The fields are shown in `content/article_videos.json` and checked by `scripts/article_videos.py`.

## Publish

1. `git pull`, then read the titles in `content/articles.json` to avoid repeats.
2. Write a draft and add it with `python scripts/add_article.py draft.json`. The script describes the fields. It puts the article on the list in `content/awaiting_review.json`.
3. Run `python scripts/stage_site.py`, `python scripts/stage_site.py --check` and `node tests/check_browser.mjs dist`. Look at a screenshot of the new page.
4. Commit and push `main` only when all checks pass. Never weaken a check to publish.

## Review by the editor

An article on the list in `content/awaiting_review.json` carries a short note that it was written with AI support and awaits review. After Amir Mobasheraghdam has read and approved an article, remove its slug from the list. Only he can give this approval.

Do not change the legal pages, the design, existing articles or approvals during an editorial run. Do not publish personal data, employer information or unpublished inventions.
