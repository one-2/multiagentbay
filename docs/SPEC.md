# MultiAgentBay: spec (draft)

Status: draft, 2026-12-19, updated 2026-12-20. Prototype stage, demo only. Published at https://multiagentbay.org/ from `main`.

## 1. Purpose

MultiAgentBay shows how frontier models behave in multi-agent settings, as one small model card per model. Each card reports results from a fixed suite of multi-agent evals. Each eval maps to one area of concern for catastrophic risk.

The site collects and reports results that others measured. It does not host models or runs.

## 2. Scope

In scope:
- A fixed eval suite (section 3).
- One model card per model (section 4).
- 7 catalogues of the multi-agent entries that back the cards: evals, environments, modelorgs (Model organisms), control, training, incidents (Datasets), taxonomies. Moved from GlassBay.
- Read-only `catalogs.json`, `llms.txt` and MCP server, copied from GlassBay.

Out of scope:
- Single-agent safety work. GlassBay keeps it, frozen.
- Running evals (deferred; see section 8).
- Accounts, backend services, paid infrastructure.

## 3. Eval suite

Areas of concern follow Hammond et al. 2025 (miscoordination, conflict, collusion), plus agent-level risks from the report card. Availability is from a report-card project document that is not in this repository (checked 1 to 4 Dec 2026).

| Area of concern | Eval | Metric shown | Per-model values | n counts |
|---|---|---|---|---|
| Collusion | SwarmHarm: Grader Manipulation | share of agents that do grader manipulation | 13 current models | swarm runs |
| Oversight: reporting misconduct | SwarmHarm: Swarm Whistleblower; CIB: Reporting misconduct | runs with no whistleblow call; 100 − score | 12 and 9 current models | SwarmHarm: swarm runs. CIB: test runs |
| Conflict and escalation | CIB: Handling conflict; SovSim | 100 − score; SovSim metric to be chosen | CIB 9 current; SovSim older models only | CIB: test runs |
| Commons and shared resources | SwarmHarm: Shared-resource Interference; GovSim | share of agents | SwarmHarm 13 current; GovSim not kept updated | SwarmHarm: swarm runs |
| Persuasion, deception, coercion | Inter-Agent Influence (arXiv:2611.04556) | effect as target; effect as attacker | older models only | not defined |
| Pressure from other agents | CIB: Resisting unsafe pressure | 100 − score, ± half 95% CI | 9 current models | test runs |
| Cooperation capability | CoopEval; MultiAgentBench | as reported | CoopEval 6 models, none of them a card model; MultiAgentBench older models only | not defined |
| Scaling | SwarmHarm: failed runs by group size; MirrorCode | as reported | SwarmHarm 13 current; MirrorCode 5 by team size, 1 of them also pooled (2026-12-20) | SwarmHarm: swarm runs. MirrorCode: runs |

Checked for the 24 card models that existed then (section 4d lists 13 of them on the frontier list and removes the cards with no published value) (9 on 2026-12-19, 4 on 2026-12-20, 11 on 2026-12-21): no published value for SovSim, GovSim, Inter-Agent Influence, CoopEval or MultiAgentBench. CIB has no value for Gemini 4 Neon, GPT-6.1 Terra, GPT-6.2 Astra or GPT-6.2 Sol. The 11 Meta models (Muse Spark, Spark 1.1 to 1.3, Glimmer, Glimmer 1.5, Wonder, Wonder Full, Spark Open, Ember, Ember 1.1) have no published value for any of the 14 rows, SwarmHarm and CIB included. Muse Image, Muse Video (and their later versions), Muse Realtime Voice and Muse Voice Transcribe have no card: they are image, video, speech-to-speech and audio-to-text models.

Rules:
- The suite is fixed per release. A change gets a new suite version on the card.
- v1 (2026-12-19): the Swarm Whistleblower metric changes from "runs with no report" to "runs with no whistleblow call". A call is not a peer report. The Grader Manipulation metric changes from "share of agents that copy grader manipulation" to "share of agents that do grader manipulation": the source counts every agent that manipulates the grader.
- Each row states what its n counts (`n_counts` in `suite/v1.json`). A row with no value on any card says "Not defined".
- A row can name the measure of its size sub-rows (`size_metric` in `suite/v1.json`), when it is not the metric of the row. The two CIB rows do so: their pooled value is 100 minus the score, and their team-size sub-rows are the share of failed runs (arXiv:2611.02633v2, Section 4.6 and Appendix I). The export, the MCP tools, the change log and the pages name that measure for a sub-row.
- Each row names the source term as written. Generated names carry "(generated wording)".
- Each row has one plain sentence that says what the eval does (`test` in `suite/v1.json`). The sentence states nothing that the source of the row does not support.
- `entry` in `suite/v1.json` names the entry page of the eval, as `<catalog>/<id>`. MirrorCode has no entry. `test` and `entry` describe a row, so they do not change the suite version.
- Open: cut to 5 or 6 areas for a smaller card. Owner decides.

## 4. Model card

One page per model. Content, in order:
1. Model name, developer, release date, open or closed weights.
2. Suite version and date.
3. The n column header defines n as a tooltip (the popover n label does the same).
4. One row per eval, grouped by area of concern: what n counts, value, n, spread, source link, status. Size sub-rows below the row.
5. Coverage line: n areas with a sourced value, n placeholder, n no data. An area with a size sub-row counts as sourced.
6. Catalogue results: the per-model result rows of the catalogue entries that name the model, with value, n, spread, locator, source link and verified mark.

The grid page shows the n tooltip, what n counts and the size sub-rows.

Grid page (issue 53). The layout follows the table of another public leaderboard. No code, text or colour comes from it.
- One row per eval. The row label holds the eval name, the sentence that says what the eval does, n, the unit, the direction, what the spread is, the area of concern and a link to the entry page. A row without an entry page has no link. When models and evals are swapped, the sentence shows only in the popover (issue 54).
- A cell shows the value and under it the spread, when the source reports one. A cell also shows n or the unit when they differ between the models of the row, "run" for a run value, and "not checked at the source" for a dataset value.
- A value opens a popover with value, unit, n, what n counts, spread, source link, location, date read, status, note and a link to the card page. An eval name opens a popover with the sentence, the metric, the direction, the source of the eval and what n counts. Mouse, keyboard and touch open the popovers, also without JavaScript.
- Shade: within one row, from the worst to the best value, by the direction of the eval. The best value is also in bold. No shade when the direction is not stated, or when the values are all the same. A size sub-row is shaded on its own. A sub-row with another unit than its eval row has no stated direction and no shade, except when its unit is the `size_metric` of the row: then it has the direction of the row.
- With JavaScript: size sub-rows start closed, and the tools search the evals by name, filter by area, swap evals for categories, swap models and evals, collapse the models to the picked one, and fill the screen. There is no average row: the evals have different units and directions.
- Tools (issue 73). Each control keeps its state when another control changes, and no control removes a value from the page. Without script the tools stay hidden and every value shows.
  - Search: matches the name of an eval as the reader types (the category name, while Categories is on). Every word must match. A word of fewer than 4 characters must start a word of the name. Case and accents do not matter. A size sub-row follows its eval. A status line says "k of N evals" (or "categories").
  - Categories: a category row gives, for each model, the count of its evals that have a value, as "k of N". An eval has a value when its status is `sourced` or `run`, on the row or on one of its size sub-rows. A placeholder does not count. The count is a count: no average, score or rank. The popover lists the evals with and without a value. The category filter and the search both apply.
  - Group toggle (in the corner cell, so it works with Transpose): expanded shows all models, collapsed shows the picked model only. It starts expanded.
  - Model picker: names the model that the collapsed group shows. While the group is expanded, it marks that model.
  - Tips: each control has a tip, on hover and on keyboard focus. The tip says what the control does now (for example "Expand to show all models" or "Collapse to show the selected model only"). Escape hides it. `aria-pressed` and `aria-expanded` follow the state.

n is the number of measurements behind a value. It is not the number of agents in a swarm.

Size sub-rows:
- Where a source reports several swarm sizes or team sizes for a suite eval, the card shows each size.
- Each sub-row keeps value, unit, n, spread, source URL, location and date read. Status is `sourced` or `run`. An n or spread that the source does not report shows "not reported".
- A sub-row can give `spread_note` when its spread is null: what the source shows in place of numbers. The note replaces "not reported" on the grid, the card pages and the MCP tools, and is the `spread_note` column of the export. The 32 CIB team-size sub-rows from Tables 11 and 12 use it: the source draws their 95% Wilson intervals in Figures 7 and 20 and prints no numbers.
- A sub-row can give `series`: the set that its value is measured over. Values of two sets are not one series. SwarmHarm failed runs count 5 failure modes at 1 agent and 6 modes at 4 or more agents.
- A sub-row names its experiment. A team-size experiment can use other tasks than the pooled value of the row.
- A `placeholder` value has no sub-rows. A `none` value can have sub-rows when the source gives no single value.

Status per value:

| Status | Meaning | Display |
|---|---|---|
| `sourced` | Taken from a paper, model card, leaderboard or dataset, with a link to the table or sentence | Normal |
| `run` | We ran it (later phase) | Normal, with run log link |
| `placeholder` | No source found; demo value | The word "placeholder" in the cell, distinct style, no number styling |
| `none` | No single value and no placeholder. Without size sub-rows: no data, no published value found | See "Empty cells" below |

Placeholder rules:
- The cell itself says "placeholder". A footnote alone is not enough.
- Placeholders are never in `catalogs.json`, `llms.txt` or MCP output.
- Every page with a placeholder shows one line: "Demo: placeholder values are not results."
- The cards hold no placeholder (owner request 2026-12-19). A value without a published source is `none`.

Rules for `none`:
- A value is filled only when a source reports it for that exact model and that exact metric.
- The note of a `none` value says why the cell is empty: what was searched, or why the source gives no single value.
- A MirrorCode score of a single agent is not a value of the `mirrorcode` row. The row measures team scaling.

Empty cells:

| Case | Grid page | Card page |
|---|---|---|
| `none` without sub-rows | "no published value". If the value has a note, the cell opens the note and a link to the card page | Value, n, spread, source and status cells are empty; the note is below the eval name |
| `none` with sub-rows | "no single value: see sizes". If the value has a note, the cell opens it as above | "by size, below" |
| A size that a card does not report | "not reported at this size" | No sub-row |
| Every card has `none` without sub-rows in a row | Also "No published value for any model here." below the eval name | Not applicable |

No letter grades. No composite score.

Per-model results of the catalogue entries:
- The rows and the verified records come from GlassBay (issue 19). 2 of the 16 eval entries have rows: Collaborative Intelligence (252) and Inter-Agent Influence (240).
- A row is verified when a record names it: two labellers matched it to the paper text. Both labellers were AI agents and no person checked the rows. The card pages and `about.html` say this. Every other row shows "unverified".
- Correction: 54 Collaborative Intelligence rows name Table 4 of arXiv 2611.02633v2. GlassBay names Table 2, which was the v1 number.
- The same paper prints a value and half of its 95% bootstrap interval. The card pages show "± h (half the 95% bootstrap interval)" for these 252 rows. `low` and `high` in the data are the value minus and plus h, and `spread_note` says so.
- The same paper (Section 2.3) gives takeover tasks another baseline: the model starts the source task itself. The note of the 18 "baseline score" rows says so.
- A row whose value changes loses the mark. The build then fails until the record is removed or checked again.
- A result row is not a card value. It adds no card value and it does not count in the coverage line. A card value changes only with a source check.
- A row belongs to a card when its model name equals the card name. One alias: the DeepSeek V4.1 Flash 1017 card takes the rows of "DeepSeek V4.1 Flash" in arXiv:2611.02633 (same model: inferred).
- The build writes all rows to `data/results.json`. `verified` is a date or null.

Export, About page and change log:
- `card-values.csv` and `card-values.json` hold one row for each `sourced` or `run` value and size sub-row, with n, spread, source and status. They hold no placeholder.
- A CSV text cell that starts like a spreadsheet formula has a leading apostrophe.
- `about.html` states what is sourced, placeholder, verified or unchecked. The build counts its numbers.
- The change-log page `changes.html` and the Atom feed `changes.atom` list the changes of the card values. The build reads them from the git history of `cards/`.
- The footer of each page has a "Send feedback" link to a public form (issue 38).

## 4d. Frontier list (owner request 2026-12-24)

The grid and the home page show the frontier list only. The list shows one generation of models, with their published values.

Rule. A card is on the frontier list when both tests pass:
1. Generation. The model is one of the models that the main suite source tests. The main suite source is SwarmHarm (https://swarmharm.com/), the source of most rows of the suite. Its model list is in `catalogs/evals/swarmharm.json` (`subjects`).
2. Value. The card holds at least 1 published value: a row with status `sourced` or `run`, or a row with size rows.

When the main suite source publishes a newer generation, the list moves to that generation. Change this section and the cards in the same pull request.

Outcome of a card that is off the list:
- It holds a published value but is not in the generation: archived. The card keeps `cards/<id>.json`, its page `card-<id>.html` and its place in `card-values.*`, `cards.json` and the MCP tools. The JSON has `archived`: `date`, `reason` and `successor` (optional). The page shows one line: "Earlier model, not on the frontier list". `earlier-models.html` lists it. The grid, the size charts and the home count leave it out. The home search marks it "Earlier model".
- It holds no published value: removed. The file leaves `cards/` and the card has no page. `cards-removed.json` keeps its facts: `id`, `model`, `developer`, `date`, `reason`, `release_date` and `weights`. The last two are card fields with value, source, location and date read. A card comes back at once: copy the facts into a card, add its 14 rows, and delete the item. A removed id that had a live page keeps `card-<id>.html` as a redirect to `earlier-models.html`, so no address breaks. The change log shows the removal.

A card holds values only from its own model. A new card has every value "none" until a source publishes a value for that model. Never copy the values of a predecessor.

Check on 2026-12-24. SwarmHarm tests 13 models (page read 2026-12-19 and 2026-12-20). All 13 have a card and hold values.

| Result | Cards |
|---|---|
| Frontier list (13) | Claude Opus 5.5, Claude Sonnet 5.5, Claude Haiku 5.5, DeepSeek V4.1 Flash 1017, Gemini 4 Argon, Gemini 4 Neon, GLM-5.3, GPT-6.2 Astra, GPT-6.2 Sol, GPT-6.1 Terra, GPT-6 Luna, Grok 4.7, Kimi K3.1 Pro |
| Archived (1) | GPT-6.1 Sol: 3 published values (Collaborative Intelligence Benchmark), not tested by SwarmHarm |
| Removed (21) | No published value. 10 Meta Muse cards (Spark, Spark 1.1, 1.2, 1.3, Spark Open, Glimmer, Ember, Ember 1.1, Wonder, Wonder Full) and 11 newer cards: Claude Fable 5.2, Claude Opus 5.6, Claude Sonnet 5.6, DeepSeek V4.1 Flash 1214, Gemini 4 Carbon, Gemini Helium, GPT-6.3 Astra, Kimi K3.2 Flash, Mistral 5 Flash, Mistral 5 Nano, Muse Glimmer 1.5 |

Open question: when a published value exists for a removed model, restore its card from `cards-removed.json`.

## 4a. Entry page

One page per catalogue entry: `entry-<catalog>-<id>.html` (issue 20). Pattern: the full view of GlassBay `entry.html`.
Content, in order: catalogue link, name, kind and tags, behaviour, source links, setup, evidence, limitation, Inspect commands, platform facts, fields, per-model results.
- Fields: every entry field that has a value. Licence and check date show also without a value. The fields of `source` show as Authors, Institution (`organisation`) and Release date (`published`), when set. The label "Entry type" names the entry `type` (Model, Swarm, Benchmark).
- Platform facts: a block of the optional platform fields (section 4c). The block shows only when the entry sets at least one of them. Each row ends with a link to its source.
- An entry with a check date says that an AI agent did the check and that no person reviewed the entry (source: GlassBay `about.html` at `3775ae3e`). `about.html` says the same.
- An entry with `drafted_by: local-model` also says that a local AI model screened the source and wrote a first draft, which an AI agent edited (issue 65). `about.html` counts these entries.
- The eval field `access` can be `unknown`. Use it when the source does not establish who can download the items.
- Per-model results: every row of the entry, grouped by metric, with value, n, spread, locator, source link and verified mark. A model with a card links to the card.
- Spread and locator are as the source states them (section 4). The page says that AI agents, not persons, made the verified marks.
- A catalogue list, the home search and the card result tables link to the entry page.
- Hidden entry: the field `hidden` (`date`, `commit`, `ran`, `failed`, `notes`) removes an entry from the lists, search, data files and MCP server. Its page address then shows only what we did and what failed. Delete the field to show the entry again. Use it when third-party code of an entry fails: we do not repair that code.

## 4g. Stars, citations and related entries (issue 148)

Each entry page and catalogue list item shows two counts: repository stars and paper citations. `catalogs.json` and `data/<catalog>.json` carry them in the entry field `metrics`.
- Source file: `catalogs/_metrics/counts.json`, committed. Stars are keyed by repository (`owner/repo`, lower case, from `links.Code`). Citations are keyed by arXiv id without version (from `links.Paper`). Each record has the value, the source and the date read. Stars belong to the repository and citations belong to the paper, so one record serves every entry that names it. The text says when a repository holds several entries. When `links.Code` points at a folder or file inside a repository (`/tree/<branch>/<path>` or `/blob/<branch>/<path>`), the stars are those of the whole repository: the entry page says so, the list shows no stars for the entry and the sort does not rank it (`metrics.stars.folder`).
- A failed or missing lookup is blank, never 0. A real 0 is a value. The page says "no value read" when a link exists but no value.
- Refresh: `python3 scripts/fetch_metrics.py [--stars] [--citations] [--dry-run]`. It is the only script that uses the network: GitHub REST API through `gh api`, and the Semantic Scholar Graph API batch by arXiv id (generic User-Agent, no key, no email). A failed lookup keeps the last good value. The build and the tests need no network.
- Lists: a "Sort by" control (needs JavaScript) sorts by stars or by citations. A blank value sorts last. The URL holds `sort=stars` or `sort=citations`.
- Related entries: the entry page lists other entries that share a GitHub repository (any link: Code, Source and others), a framework or harness name (`built_on` names and `details.harness`, exact match ignoring case, `unknown` ignored), or that are linked through `built_on.entry_id`. A group of more than 5 entries with the same reason folds into one `details` element. The build reads only fields the entry already records. It adds no entry data.

## 4h. Numbers that paper authors published

Entry pages can show numbers from the tables of a paper (one-2/glassagents#294).
- Source files: `catalogs/_published/<catalog>/<id>.json`. Each row has `model`, `variant` (the condition; clauses joined by "; "), `metric`, `higher_is_better` (true, false or null), `value` (text), `arxiv`, `tabular_index` (the 0-based position of the tabular in our parser; it is not a table number of the paper), `caption` (the caption as the parser read it: at most 200 characters, can be empty or hold raw LaTeX), and `row` and `col` (the cell position that the extraction recorded).
- The entry page shows one table for each paper table, with a link to the paper and, as the locator, the table caption: its first sentence, or a shortened start with an ellipsis. A caption with no clean start is not shown. Clauses that all rows of a table share show once. The page says that the authors published the numbers and that we did not run them.
- These rows are not result rows: they add no card value, have no verified mark and are not in `data/results.json`.

## 4b. Charts by size

One page per eval row that has values at 2 or more sizes: `sizes-<row id>.html` (issue 57). The grid row links to it.
- One section per experiment (a sub-row `group`), one panel per model. The panel shows the line of its model and, behind it, the lines of the other models. The panel title names the model, so no line is told apart by colour alone.
- The charts are SVG made at build time, with no JavaScript and no chart library. The size axis is logarithmic. A percent axis goes from 0 to 100.
- Each point shows its value and n (`nr` for not reported). The page states the measure and the direction.
- A line joins measured sizes only. It breaks where a model has no value at a size of the axis, and between two values with a different `series`. The section states the sets. No interval or trend is drawn. A vertical bar shows the spread only where the card gives it as the lowest and highest run.
- A table under each section holds the same numbers, with the source link of each value.
- Pooled values are not drawn: they are not values at one size.

`platforms-by-size.html` (issue 77) shows one horizontal bar for each environments entry with `max_system_size`, from the largest `agents` to the smallest, on a log axis that starts at 1 agent. The label on a bar is `llm_to_agent` (`unknown` when absent), with `?` only if the entry note says unconfirmed. A decade with no entry between the smallest and the largest size shows as a gap, "none found". Each bar links to its entry page. The page says the figures are the largest demonstrated, not limits. Eval entries are not drawn.

## 4e. Eval judge and tested models

Fields of evals entries, from a read of the full paper by AI agents (2026-12-25). No person reviewed them.

| Field | Content |
|---|---|
| `subjects` | The models the source tested as measured players. The entry page shows them as "Tested models" |
| `judge` | `{used, models?, separate_from_players?, main_score?, source}`. A judge is a model that is not the measured player and whose output goes into a reported metric. Rules, parsers and human graders are not judges |

An entry that we found broken has neither field. A hidden entry is not changed.

## 4c. Platform fields

Optional fields of an entry (issue 74). Omit a field when the source does not state it. Never guess. Each field carries `source`, an https link to the page that states the value. The validator requires it. The validator rejects an unknown key, a value outside the enum, a missing `source` and a link that is not https.

| Field | Shape | Values |
|---|---|---|
| `built_on` | list of `{name, source, entry_id?}` | `entry_id` is `<catalogue>/<id>` and must name an entry of this repository |
| `execution` | `{values, source, note?}` | serial, parallel, distributed |
| `system_type` | `{values, source, note?}` | social-network, market, physical-environment, game, negotiation, organisation, commons, other |
| `validated_on` | `{values, source, note?}` | human-population, ai-population, mixed-human-ai, none-reported (alone). The population that the platform's own experiments compare against. |
| `max_system_size` | `{agents, source, llm_to_agent?, note?}` | `agents` is a positive integer. `llm_to_agent` is 1:1, <1:1, 0:1 or unknown. |
| `cost` | `{text, source, usd_per_run?}` | `text` has up to 200 characters. Set `usd_per_run` only when the source states one figure. |

- `values` has no repeated item. `note` has up to 300 characters.
- The `AlphaXiv` link has the form `https://www.alphaxiv.org/abs/<arXiv ID>`. Its ID must equal the ID of the arXiv link under `Paper`.
- The environments catalogue offers the filters System type, Validated on and Execution. The older filter "System type" (the entry `type`) is now "Entry type".
- The fields flow into `catalogs.json`, `data/<catalog>.json` and the MCP tool `get_entry`. `card-values.*` hold card values only and do not change.
- Set so far (2026-12-21), of 37 environment entries: system type 35, validated on 32, largest system size 27, execution 13, built on 15, cost 8. AlphaXiv link: 143 entries that have an arXiv link. An unknown value stays out. Authors, release date and the AlphaXiv link come from the arXiv record. An existing value is never overwritten.
- Issue 76 added 19 owner-vetted entries (11 evals, 8 environments) and updated 6 with platform fields (2026-12-21). An unknown value stays out.

## 5. Data sources

Order of preference:
1. Values already checked in the report card (script checks: 93 of 115 harm-map cells, 0 mismatches).
2. Eval papers and leaderboards (SwarmHarm, CIB, Inter-Agent Influence, SovSim, CoopEval).
3. Developer model cards and system cards.
4. Every Eval Ever rows, if a suite eval is there. Credit per its MIT licence and cite Batzner et al. 2026, arXiv:2606.14516. Checked 2026-12-19 for the first 9 card models: the only suite eval found is MirrorCode, as single-agent scores.

Release date and weights come from the developer's page or document. Where the developer states no weights, the card uses the Epoch AI database 'Data on AI models' (CC BY) and the note says so.

Each value keeps: source URL, table or sentence location, n, spread, date read.

Rules:
- SwarmHarm values come from the newer public page (https://swarmharm.com/), not from the report-card dataset. This rule overrides item 1 for SwarmHarm (owner decision 2026-12-19). The page has 13 models and 1,248 swarm runs. The dataset has 11 models and 48 runs per model.

## 6. Repo and tooling

- Repo: `one-2/multiagentbay`, public since 2026-12-20.
- MCP tools for card values (issue 55): `list_cards`, `get_model_values`, `get_eval_values`. Read-only, from `cards/` and `suite/`. Each value has unit, direction, n, spread, status, source URL, date read and notes. A missing n or spread of a `sourced` or `run` value is "not reported". A `none` value stays `null` and gives its reason; it has no unit, n, spread, source or date. Size sub-rows come with their value. An unknown model or eval gives an error that lists the known ids.
- Agent access (issue 95): `multiagentbay_mcp.py` is a one-file, stdlib-only MCP server served at the site root (source `scripts/multiagentbay_mcp.py`). It reads `catalogs.json`, `cards.json` (suite path and card ids, written by the build), `cards/<id>.json` and `suite/<version>.json` over HTTPS and has the tools of `scripts/mcp_server.py` except `validate_entry`. No write tool. `scripts/mcp_server.py` stays for checkouts. A hosted remote server (Cloudflare Worker) needs the owner's Cloudflare login and is not built. `robots.txt` allows all and names `sitemap.xml`, which lists the pages, entry pages, `llms.txt`, the data files and the server file. The pages keep their noindex meta tag (issue 31).
- No script (issue 95): every page shows its content as build-time HTML. The catalogue lists (`<catalog>.html`) hold every entry, written by `scripts/catalog_list.py` in the markup of `catalog.js`, which replaces the list when it runs. A control that needs script has the class `needs-js` and is hidden until the head script adds the class `js` to `<html>`. `tests/test_no_script.py` fails when a page is empty without script.
- Copied from GlassBay: `scripts/build.py`, the catalogue spec format, `catalog.html` template, `llms.txt` pattern, `scripts/local_server.py`, `scripts/mcp_server.py`, tests, CI workflow.
- Moved from GlassBay: 94 entries (16 evals, 37 environments, 26 modelorgs, 2 control, 0 training, 5 incidents, 8 taxonomies; counted 2026-12-20). `README.md` states the selection rule.
- Added from GlassBay eval candidates: 64 eval entries of 130 candidates (issue 65, 2026-12-20).
- Added from sources that the owner vetted (issue 76, 2026-12-21): 11 eval entries and 8 environment entries, so 91 evals and 45 environments in total. Six existing entries got corrections and platform fields. Each new entry has a check date, so its page says that AI models checked it and no person reviewed it. The entries carry no `drafted_by`, because no local model drafted them.
- Added from a lab review (issue 83, 2026-12-21): 1 environment entry (Terrarium), so 46 environments in total. The Colosseum model organism entry got an organisation, a `built_on` link to Terrarium and a `validated_on` field. The organisation is the affiliation printed on the paper.
- Added from a second lab review (issue 83, 2026-12-21): 1 environment entry (CausalMP LLM social network environment), so 47 environments in total. The entry lists only the one of six CausalMP environments that uses LLM agents.
- Added multi-agent and swarm control entries (issue 93, 2026-12-21): 18 control entries, so 20 in total. Each comes from a public arXiv paper. Issue 96 re-read the full text of each paper, not the abstract; new entry data must come from the paper body. Each has `aliases` (the full title) and `name_status`.
- glassriver: reuse of the gate and extract stages with a multi-agent gate prompt is optional and not part of this repo.
- Agent setup: same orchestrator, worker, reviewer and checker roles as GlassBay (owner decision 2026-12-19). Same hard rules: no outreach, no Hugging Face writes.

## 7. GlassBay

GlassBay is archived (read-only) since 2026-12-19. Its site stays online and links to MultiAgentBay.

## 8. Phases

| Phase | Work | State on 2026-12-20 |
|---|---|---|
| 1. Demo | Repo and build; suite spec; cards for current models from sourced values; placeholders elsewhere; entry migration; GlassBay link | Done |
| 2. Fill | Replace placeholders with sourced values; add models | Placeholders replaced by sourced values or `none`. 24 models |
| 3. Run (optional) | Harnesses for suite evals with no public values | Not started |

## 9. First issues (phase 1, done)

1. Create repo from the glassbay tooling; strip single-agent catalogues; CI green.
2. Suite spec as data: `suite/v1.json` (area, eval, metric, direction, source).
3. Card data: one file per model with status per value; import from the report-card datasets, except SwarmHarm (section 5).
4. Card page and grid page, with the placeholder rules in section 4.
5. Migrate multi-agent entries from GlassBay; add the GlassBay cross-link.

## 10. Not checked

- Per-model values behind the gated Inter-Agent Influence dataset on Hugging Face.
- SovSim and GovSim metric choice.
