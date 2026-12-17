# Production release

GitHub Pages publishes the static snapshot from the root of `main`, using the existing CNAME and HTTPS. Codex maintains the research schedule outside this repository.

## Editorial checks

Confirm the exact model and distinct dates with first-party technical evidence. Deduplicate against the private archive. Each public article needs complete text, caption and source labels in all twelve public languages and an exact local original image. Record the original URLs, attribution, publication rights and the file SHA-256 with the publisher's rights evidence in `content/image_rights.json`. Keep pending records, private research and employer information outside the public repository.

The only copies of the operator address and email in the repository are the four HTML legal pages. The release configuration records their fingerprints and the approval reference. Preserve direct footer links, `noindex,follow` and sitemap exclusion. Update the fingerprints after an authorized change.

Use the first actual publication date. For each new or changed article under the approved daily policy, add the current policy version, matching `article_hash`, each successful review check and a private evidence ID. Preserve dates on unchanged articles.

## Publish and verify

1. Fetch `main` and verify the previous deployment SHA. The pre-cutover rollback baseline was `7cd166373979d3fe6956c129bf4ac519d8d75266`.
2. Run `python scripts/audit_publication.py`, `python scripts/audit_publication.py --enforce`, `python scripts/stage_site.py`, and `python scripts/stage_site.py --check`. Run `tests/check_browser.mjs` with Playwright and verify the original links directly. Record exact video eligibility in `content/article_videos.json`, test absence of provider requests before consent and removal on withdrawal, and test actual playback with `tests/check_videos_live.mjs`. Inspect the diff and commit approved public content with the matching generated snapshot.
3. Use a pull request or the authorized serialized fast-forward publisher `python scripts/publish_release.py --article <changed-slug>`. Verify actual live pages, captions and video playback with `tests/check_videos_live.mjs --live`. Check the twelve editions, same-article navigation, Persian RTL, source and image credits, search, archive, legal routes and absence of third-party requests before video consent. Preserve the active site if no article qualifies.
4. Recover a failed release with a targeted revert to the last working edition. Retain the CNAME and verify the recovery at the public domain.

[GitHub Pages publishing source](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site) · [Impressum requirements](https://www.die-medienanstalten.de/aufgaben/aufsicht/impressumspflicht/) · [GDPR](https://eur-lex.europa.eu/eli/reg/2016/679/oj)
