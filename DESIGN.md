# musterteil.de design

The magazine reports on cables, connectors and the machines that process them. Readers are production and design engineers who want the evidence quickly: what is new, who makes it, what is documented and where the limits are.

## Idea

The homepage opens with a cable. Its jacket enters at the page edge and the orange cores fan out to the technologies covered. Each core is as thick as the number of articles behind it, so the drawing is both navigation and an honest picture of the catalogue. `wiring()` in `scripts/layout.py` draws it from the data. Everything else stays quiet.

## Tokens

| Role | Value |
| --- | --- |
| Page | `#ffffff` |
| Ink, cable jacket | `#1b2328` |
| Secondary text | `#586269` |
| Image tile, panels | `#f3f5f5` |
| Conductor orange (graphics) | `#f36c18` |
| Link and button orange (text contrast 4.5:1 or better) | `#a83d00` |

Headings use Sofia Sans Semi Condensed, which holds long German compounds. Running text uses Sofia Sans. Persian uses Vazirmatn. Chinese, Japanese and Korean use the reader's system fonts. All font files are local and under the SIL Open Font License.

## Rules

- Orange marks things that conduct: cores, links, controls, the current section. It is not decoration.
- No boxed cards, shadows, rounded corners or uppercase labels. Space and hairlines separate items.
- Photographs sit on one grey tile with the credit directly beneath. The approved original is always linked.
- One page shell and one article component serve all twelve editions. Fix a layout once, in `scripts/layout.py`.
- Interface text lives in `content/interface.json`. A missing language stops the build.
- Every page works without JavaScript. Scripts only add the archive filter and the consent-gated video player.
- Touch targets measure at least 24 px, controls 44 px. Layout shift stays at zero: images carry dimensions and fonts are preloaded.

- Avoid template patterns. The homepage mixes story sizes, and an article runs as text with headings only for specifications, limits and assessment. Research bookkeeping such as discovery dates and priority scores stays in the catalogue and off the page.
- The note on AI-assisted writing stays on every article and the about page until each article has documented human review and editorial responsibility (EU AI Act, Article 50(4)).

## Public guidance consulted

No code was copied. The rules above were checked against [Web Interface Guidelines](https://github.com/vercel-labs/web-interface-guidelines), [Web Quality Skills](https://github.com/addyosmani/web-quality-skills), [Taste Skill](https://github.com/Leonxlnx/taste-skill) and [Frontend Design](https://github.com/anthropics/skills/tree/main/skills/frontend-design).
