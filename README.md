# MultiAgentBay

MultiAgentBay is a site of multi-agent model cards for frontier models. Each card shows results that others measured, with a source link. The catalogues list multi-agent evals, environments and other entries. The site is a demo: <https://multiagentbay.org/>. Spec: [docs/SPEC.md](docs/SPEC.md).

## Build and test

You need Python 3 (standard library only). Some tests also use Node.js; they are skipped without it.

```sh
python3 scripts/build.py
python3 -m unittest discover -s tests
python3 -m http.server --bind 127.0.0.1 --directory _site 8000
```

The build writes the site to `_site/`. The last command serves it on http://127.0.0.1:8000/.

Search engines: every page has `noindex` unless the build runs with `SITE_INDEX=1`. Only the deploy job sets it. A redirect page, a card page without a sourced or run value and every page that shows a placeholder value keep `noindex` and stay out of the sitemap.

A push to `main` builds, tests and deploys the site to GitHub Pages. A pull request builds and tests only.

The tooling is a small copy of [GlassBay](https://github.com/one-2/glassbay).

| Path | Content |
| --- | --- |
| `catalogs/spec.json` | Fields and kinds of the 7 catalogues: evals, environments, modelorgs (Model organisms), control, training, incidents (Datasets), taxonomies. |
| `catalogs/<catalog>/<id>.json` | One entry per file. |
| `suite/v1.json` | Eval suite v1: the rows of a model card. Each row has a sentence that says what the eval does (`test`) and, if there is one, its entry page (`entry`). |
| `cards/<id>.json` | One model card per file. Each value has a status, source URL, location, n, spread and date read. |
| `catalogs/_results/<catalog>/<id>.json` | Per-model result rows of one entry, copied from GlassBay `staging` at `b1f20beb`. Three corrections in Collaborative Intelligence: 54 locators name Table 4 of arXiv 2611.02633v2, not Table 2 (the v1 number); 252 rows have a `spread_note`, because the paper prints half of each 95% interval and not its ends; 18 baseline rows have a new note, because takeover tasks have another baseline (Section 2.3). |
| `catalogs/_verified/results.json` | The records of the verified rows: the GlassBay records of the entries above, without edits. The two labellers were AI agents. No person checked the rows. |
| `scripts/results.py` | Checks the result rows, adds the verified marks and matches rows to model cards. The build writes `data/results.json`. |
| `scripts/build.py` | Validates every entry, the suite and the cards, and builds `_site/`. |
| `scripts/home.py`, `search.js`, `fuzzy.js` | Build the home page: hero, Catalogs list and search over model cards and all catalogues. `node tests/fuzzy_check.js` checks the match. |
| `catalog.html`, `catalog.js`, `params-slider.js` | The catalogue pages and their sidebar filter panels, from GlassBay. `catalogs/spec.json` lists the filters of each catalogue. A panel with fewer than 2 values is hidden. |
| `scripts/export.py` | Writes `card-values.csv` and `card-values.json`: the sourced and run values, without placeholders. |
| `about.html`, `scripts/about.py` | The About page. The build counts its numbers from the data. |
| `changes.html`, `scripts/changes.py` | The change-log page `changes.html` and the Atom feed `changes.atom`: the changes of the card values, from the git history of `cards/`. The build needs the full history. |
| `scripts/card_pages.py`, `cards.css` | Build the grid page `grid.html` and one card page `card-<id>.html` per model. |
| `scripts/size_charts.py`, `sizes.css` | Build one page `sizes-<row id>.html` for each eval with values at 2 or more swarm or team sizes: static SVG charts and a table of the same numbers. |
| `scripts/platform_sizes.py` | Build `platforms-by-size.html`: one static SVG bar for each environments entry with `max_system_size`, on a log axis from 1 agent, largest first, with labelled gaps for empty decades. |
| `grid.js` | Grid page: searches evals by name, filters by area, swaps evals for categories, swaps models and evals, collapses the models to one picked model, opens team sizes and fills the screen. Says which columns are on screen, scrolls to the others and keeps a keyboard-focused control clear of the fixed row and column. `node tests/grid_check.js` runs it, called by the tests. |
| `scripts/metrics.py`, `scripts/fetch_metrics.py`, `catalogs/_metrics/counts.json` | Stars, citations and related entries (SPEC 4g). `fetch_metrics.py` refreshes the committed counts file from GitHub and Semantic Scholar; the build reads only the file. `tests/test_metrics.py` checks it. |
| `scripts/local_server.py` | Read-only JSON server on 127.0.0.1. |
| `scripts/mcp_server.py` | Read-only MCP server over stdio: catalogue entries and model card values. |

## Logo

3 original marks are in `brand/`: `bay` (live), `link` and `sails`. `brand/options.png` shows all 3.
To change the logo, set `CHOICE` in `scripts/brand.py`, run `python3 scripts/brand.py` (needs Chromium) and commit `brand/`.

## Selection rule

The initial entries came from GlassBay `staging` at `3775ae3e` (`control/`: see below); later entries were added from the sources linked in each entry. Issue 47 rewords text in 33 entry files and adds the Hugging Face visibility to `incidents/pybot-msgboard`. An entry is multi-agent if one of these structured fields says so. Free text does not count.

- `type` is `Swarm`.
- An eval `kind` is in the group "Multi-agent risks" (MIT 7.6).
- A tag contains `multi-agent`, `agent swarm` or `collusion`.
- A `details` field has the value `multi-agent` or `collusion`.

`tests/test_entries.py` checks each entry against this rule.

MiroFish is out of scope. It is built on OASIS and has no experimental controls.

11 eval entries and 8 environment entries come from sources that the owner vetted (issue 76): a survey of multi-agent LLM evaluations, research platforms and a table of size frameworks. Claude read each paper and compared each entry with it. A local AI model also screened the survey list (9 of 18 verdicts agreed with Claude; its output was not used). No person reviewed the entries.

64 eval entries come from GlassBay eval candidates, not from GlassBay entries. The source is the 130 candidates on `main` at `b1f20beb` that match this rule (issue 65). A local AI model screened all 130. An AI agent then compared each entry that the model accepted with its source. No person reviewed them.

| Catalogue | Entries here | Entries in GlassBay |
| --- | --- | --- |
| evals | 99 (16 moved, 64 from candidates, 11 from vetted sources, 8 added on 24 December 2026) | 126 |
| environments | 58 (37 moved, 8 from vetted sources, 2 from issue 83, 11 added on 24 December 2026) | 40 |
| modelorgs | 36 | 2475 |
| control | 29 | 95 (50 guardrails, 45 mitigations) |
| training | 14 | (part of the 45 mitigations) |
| incidents | 15 | 46 |
| taxonomies | 19 | 45 |

Control and Training follow [GlassBay PR 348](https://github.com/one-2/glassbay/pull/348). `details.stage` decides: `training` goes to Training, `runtime` and `post-hoc` go to Control. A guardrail has no stage and goes to Control. PR 348 is closed without a merge, so GlassBay `staging` has `guardrails` and `mitigations`. Two original Control entries came from the PR 348 files; later entries were sourced separately. The newer dataset, taxonomy and training additions were checked by AI agents against the cited primary-source descriptions; no person reviewed them. Gated datasets were not opened.

## Other commands

```sh
python3 scripts/local_server.py --port 8765
```

The news pages are a copy of the editions of [Multi-Agent News](https://www.stelliott.online/multiagent-news/): `news.html` is the latest edition and `news-<date>.html` is each earlier edition. `python3 scripts/news.py sync` updates them; see `scripts/news.py`.

MCP client setup, run from the repository root after a build:

```json
{"mcpServers": {"multiagentbay": {"command": "python3", "args": ["scripts/mcp_server.py"]}}}
```

| MCP tool | Arguments | Returns |
| --- | --- | --- |
| `search` | `q`, `catalog`, `kind`, `tag`, `limit` (all optional) | Catalogue entries, best match first. |
| `get_entry` | `catalog`, `id` | One entry, with its optional platform fields. |
| `list_tags` | `catalog` (optional) | Tags with counts. |
| `validate_entry` | `catalog`, `entry` | Whether a draft entry is valid. |
| `list_cards` | none | Models with a card, and the evals of the card. |
| `get_model_values` | `model`: card id or model name | All card values of one model. |
| `get_eval_values` | `eval`: eval id or eval name | The card values of all models for one eval. |

Each card value has its unit, direction, n, spread, status, source link, read date and notes. n or spread is "not reported" when the source gives none, or the `spread_note` of the card when the source shows an interval and prints no numbers. A missing value is `null` with its reason in `missing`. The card tools read `cards/` and `suite/` of the checkout; `--source` does not change them.
