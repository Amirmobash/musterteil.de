# Release and rollback

The public domain currently serves GitHub Pages from the existing repository. The development checkout builds a noindex local preview. The release builder requires confirmed legal text, recorded written approval and a dated, reviewed article set.

## V7 editorial policy

Apply the project research skill and its LinkedIn discovery step. Confirm the exact model and distinct dates with first-party technical evidence. Review the evidence and German/English parity independently, deduplicate against the existing catalogue and private archive, record every image's permission and credit, and keep employer and private research data out of the public tree. Correct errors through a recorded revision. The site discloses AI-assisted writing and credits the curator without claiming personal testing or human review.

Before approving release, the owner confirms the named provider, its service address and public contact email, the responsible editor and service address, and the controller, actual host, visitor-log handling, contact channel processing, retention and any applicable transfer safeguards. Complete both language versions of the legal notice and privacy and editorial policy. The privacy notice explains GitHub Pages hosting and contact processing, including visitor IP addresses, applicable purposes and legal bases, recipients, retention, rights and supervisory authority. Check the live configuration against the approved notices.

Record owner approval for this version in `publication.json`. Set `automatic_publication` only if the owner approved standing daily publication under these rules. Write actual first-publication dates at release time. For each eligible article, use its `article_hash` from `scripts/release_gate.py` as the owner approval hash or as the review hash under the approved standing workflow. The standing review must attach the matching policy version, successful checks and a private evidence identifier. Articles with no publication date remain drafts.

## GitHub Pages

1. Retain the current main SHA and confirm the draft PR merge and a clean browser test in both languages. The audited baseline for rollback on 2026-12-11 is `8eb2936c1ff03956a5b7079333a72c3bbd7698ca`.
2. Confirm `musterteil.de` remains bound to this repository in Settings → Pages. Enable HTTPS enforcement after valid TLS. Bind the domain to only this repository. Switch the Pages source to GitHub Actions only at approved cutover.
3. Generate and check the release locally with `python scripts/build_magazine.py --release` and `python tests/check_site.py dist --release`. Use the manual Pages Release workflow on main for the first approved deployment and on later changes authorized by the approved daily policy. Verify that only the built site is in the deployment artifact.
4. Visit the actual public German and English homepages, a technical article, archive, search, rights-cleared original image and legal pages in a browser. Verify HTTPS and navigation, requests, no unexpected tracking or storage, article language switching, first-publication dates, RSS and sitemap. If a day yields no reviewed article, retain the previous public edition.
5. If acceptance fails, revert the release commit without force-pushing and restore the previous Pages source and configuration as needed. Confirm the restored version on the custom domain. The former maintenance page and both pre-merge branch histories stay in Git.

Official references: [GitHub custom domains](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/managing-a-custom-domain-for-your-github-pages-site), [GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages), [MStV](https://www.die-medienanstalten.de/service/rechtsgrundlagen/medienstaatsvertrag/), [DDG § 5](https://www.gesetze-im-internet.de/ddg/__5.html), [GDPR](https://eur-lex.europa.eu/eli/reg/2016/679/oj).
