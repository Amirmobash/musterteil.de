# Editorial routine

This file describes how a new article is researched, written and published. The scheduled editorial run follows it step by step.

## One run each morning, up to four articles

The editorial run starts every morning and publishes up to four articles:

1. One current article. Search the last 24 hours, then 7, 30 and 90 days, then the current year.
2. Up to three archive articles. Fill the years 2014 to 2025 so that every year, and later every month, has articles. Always take the year with the fewest articles in the archive first.

There is almost always a documented development for an empty year, so a run should normally end with several articles. If a candidate cannot be proven from its original source, leave it out and say why. An invented or doubtful article is worse than a missing one.

## Subjects

Cables, wires, connectors, terminals, crimping, stripping, cutting, soldering, extrusion, harness assembly, energy chains, marking, printing, reels, coiling, packaging, robotics, machine vision, testing, recycling, intralogistics. Include small manufacturers, universities, patents, open-source projects and independent engineers.

Search in English, German, Chinese, Japanese, Korean, French, Italian, Spanish, Russian, Portuguese and Turkish. Change the subject and language from run to run.

Wire processing machines. Search each class regularly, from every maker and from research. One maker is not enough, so prefer a manufacturer or study that the archive does not have yet for this class:

1. Cutting and stripping machines (0.1 to 400 mm²)
2. Cutting and crimping machines
3. Coiling and tying machines
4. Taping machines
5. Heat-shrink machines
6. Wire labelers
7. Wire prefeeders (15 to 2,000 kg)
8. Test equipment
9. Shield and braid machines
10. Tube cutters
11. Tape cutters

Tools for cable installation also belong to the subject: cable pulling equipment, spool and reel stands, payoff and material handling for heavy spools, conduit bending, holemaking, and hand and hydraulic crimping tools. Include makers such as iTOOLco (Clinton, Tennessee) and Kabelmat Wickeltechnik (cable reel holders, unwinders and storage racks, also offered by HELUKABEL) next to the large brands. A product page without a date can still become an article. Do not guess a date: leave `source_date` and `original_source_publication_date` empty (null), set `freshness` to `historical`, and the article is filed under "Undated" at the end of the archive, among the older articles. If a dated source turns up later, the date can be added.

Always keep these on the watch list:

- Zumbach SIMAC, inline surface defect detection for cables, pipes and hoses
- Surface accuracy and defect detection for wire
- Cersa MCI, wire, cable and optical fiber measuring instruments
- Optimierung der Datenkabelinspektion (inspection of data cables)
- SIKORA, Nordson BETA LaserMike, Micro-Epsilon, KEYENCE, Cognex, Pixargus, VisioCablePro
- Komax, Schleuniger, Schunk Sonosystems, Rittal, Phoenix Contact, Weidmüller, WAGO, Lapp, Nexans, Prysmian, LEONI, TE Connectivity, Molex, Amphenol, Rosenberger, KEL, JST, Hirose

Good sources with reusable figures: MDPI, Frontiers, arXiv and PubMed Central articles under CC BY, Wikimedia Commons, patent drawings, and press areas that allow editorial use.

## Rules of each source

Always follow the publication rules of this file and of every source. Before using a source, look at its terms of use, legal notice, copyright line and press or media terms where they exist.

- If a site says that its content must not be published, reproduced, used or embedded, do not use it: not the text, not the images, not the data, not the videos. Leave the candidate out and name the reason in the report.
- Use an image only with a documented right to publish. Embed a video only when the provider allows embedding.
- If the rules are unclear, do not use the content and report the question to the editor.
- Never work around a block, paywall, login or a refusal by the network settings.

## Text

- English, plain and concrete. Short sentences with one thought each. Vary how articles begin.
- State who claims a value. Keep manufacturer claims, measurements and our own assessment apart.
- Name what is missing: test conditions, defect size, line speed, price, delivery date.
- The assessment gives one practical step a workshop can try.
- No advertising language, no filler, no quotations longer than a few words, no copied passages.
- Do not claim that musterteil.de tested anything.

## Dates

`source_date` is the date of the original publication, and the archive sorts by it. A development from 2014 therefore appears under 2014. The day the article went online is recorded separately and never set back. When the original source has no date, leave it empty instead of guessing; such articles appear under "Undated" in the archive.

## Image and video

Use the original image of the article itself: a photo or figure of exactly this subject from the source, with a documented right to publish. Store it unchanged in `assets/media`, record credit, licence and evidence page. Run `python scripts/make_previews.py` for files above 150 KB.

Do not draw orange comparison figures with `scripts/make_figure.py` in place of an original image. If no original image with a documented right to publish exists or can be downloaded, publish the article without an image (leave out `image` in the draft) and name the reason in the report. Existing drawings stay until their original image is added.

Never use generated pictures, stock photos, screenshots of other sites or images without permission.

Look for an official video of exactly this subject on the channel of the manufacturer, university or author. If the provider allows embedding, add it with `"mode": "embed"` so readers can play it on the page after a click. Otherwise link it with `"mode": "external"` and a reason. The fields are shown in `content/article_videos.json` and checked by `scripts/article_videos.py`.

## Publish

1. `git pull`, then read the titles in `content/articles.json` to avoid repeats.
2. Write a draft and add it with `python scripts/add_article.py draft.json`. The script describes the fields. It puts the article on the list in `content/awaiting_review.json`.
3. Run `python scripts/stage_site.py`, `python scripts/stage_site.py --check` and `node tests/check_browser.mjs dist`. Look at a screenshot of the new page.
4. Commit and push `main` only when all checks pass. Never weaken a check to publish.

## Review by the editor

An article on the list in `content/awaiting_review.json` carries a short note that it was written with AI support and awaits review. After Amir Mobasheraghdam has read and approved an article, remove its slug from the list. Only he can give this approval.

Do not change the legal pages, the design, existing articles or approvals during an editorial run. Do not publish personal data, employer information or unpublished inventions.
