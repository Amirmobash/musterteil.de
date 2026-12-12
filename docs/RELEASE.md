# Production release

GitHub Pages publishes the static snapshot from the root of `main`, using the existing CNAME and HTTPS. Codex maintains the research schedule outside this repository.

## Editorial checks

Confirm the exact model and distinct dates with first-party technical evidence. Review DE/EN parity, deduplicate against the archive and document image rights. Keep private research and employer information outside the repository. The 11 additional editions retain their native-language summaries and link the full catalogue.

The only copies of the operator address and email in the repository are the four HTML legal pages. The release configuration records their fingerprints and the approval reference. Preserve direct footer links, `noindex,follow` and sitemap exclusion. Update the fingerprints after an authorized change.

Use the first actual publication date. For each new or changed article under the approved daily policy, add the current policy version, matching `article_hash`, each successful review check and a private evidence ID. Preserve dates on unchanged articles.

## Publish and verify

1. Fetch `main` and verify the previous deployment SHA. The pre-cutover rollback baseline was `7cd166373979d3fe6956c129bf4ac519d8d75266`.
2. Run `python scripts/release_gate.py --automatic`, then `python scripts/stage_site.py`. The stage command builds, validates and synchronizes the Pages branch snapshot. Inspect the diff and commit only approved public content and matching generated artifacts.
3. Use a pull request or an authorized fast-forward update of `main`. Inspect GitHub Pages and verify the actual HTTPS site in a browser. Check both full editions, all 13 languages, source and image credits, search, archive, legal routes and browser requests and storage. Preserve the active site if no article qualifies.
4. Recover a failed release with a targeted revert to the last working edition. Retain the CNAME and verify the recovery at the public domain.

[GitHub Pages publishing source](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site) · [Impressum requirements](https://www.die-medienanstalten.de/aufgaben/aufsicht/impressumspflicht/) · [GDPR](https://eur-lex.europa.eu/eli/reg/2016/679/oj)
