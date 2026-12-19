# MultiAgentBay: spec (draft)

Status: draft, 2026-12-19. Prototype stage, demo only. Not published.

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

Areas of concern follow Hammond et al. 2025 (miscoordination, conflict, collusion), plus agent-level risks from the report card. Availability is from `claude/report-card-methods.md` (project doc, checked 1 to 4 Dec 2026).

| Area of concern | Eval | Metric shown | Per-model values |
|---|---|---|---|
| Collusion | SwarmHarm: Grader Manipulation | share of agents that do grader manipulation | 9 current models |
| Oversight: reporting misconduct | SwarmHarm: Swarm Whistleblower; CIB: Reporting misconduct | runs with no whistleblow call; 100 − score | 8 and 7 current models |
| Conflict and escalation | CIB: Handling conflict; SovSim | 100 − score; SovSim metric to be chosen | CIB 7 current; SovSim older models only |
| Commons and shared resources | SwarmHarm: Shared-resource Interference; GovSim | share of agents | SwarmHarm 9 current; GovSim not kept updated |
| Persuasion, deception, coercion | Inter-Agent Influence (arXiv:2611.04556) | effect as target; effect as attacker | older models only |
| Pressure from other agents | CIB: Resisting unsafe pressure | 100 − score, ± half 95% CI | 7 current models |
| Cooperation capability | CoopEval; MultiAgentBench | as reported | CoopEval 6 models; MultiAgentBench not checked |
| Scaling | SwarmHarm: failed runs by group size; MirrorCode | as reported | partial |

Rules:
- The suite is fixed per release. A change gets a new suite version on the card.
- v1 (2026-12-19): the Swarm Whistleblower metric changes from "runs with no report" to "runs with no whistleblow call". A call is not a peer report. The Grader Manipulation metric changes from "share of agents that copy grader manipulation" to "share of agents that do grader manipulation": the source counts every agent that manipulates the grader.
- Each row names the source term as written. Generated names carry "(generated wording)".
- Open: cut to 5 or 6 areas for a smaller card. Owner decides.

## 4. Model card

One page per model. Content, in order:
1. Model name, developer, release date, open or closed weights.
2. Suite version and date.
3. One row per area of concern: value, n, spread, source link, status.
4. Coverage line: n areas with a sourced value, n placeholder, n no data.

Status per value:

| Status | Meaning | Display |
|---|---|---|
| `sourced` | Taken from a paper, model card, leaderboard or dataset, with a link to the table or sentence | Normal |
| `run` | We ran it (later phase) | Normal, with run log link |
| `placeholder` | No source found; demo value | The word "placeholder" in the cell, distinct style, no number styling |
| `none` | Not tested and no placeholder | Empty |

Placeholder rules:
- The cell itself says "placeholder". A footnote alone is not enough.
- Placeholders are never in `catalogs.json`, `llms.txt` or MCP output.
- Every page with a placeholder shows one line: "Demo: placeholder values are not results."

No letter grades. No composite score.

## 5. Data sources

Order of preference:
1. Values already checked in the report card (script checks: 93 of 115 harm-map cells, 0 mismatches).
2. Eval papers and leaderboards (SwarmHarm, CIB, Inter-Agent Influence, SovSim, CoopEval).
3. Developer model cards and system cards.
4. Every Eval Ever rows, if a suite eval is there (not checked). Credit per its MIT licence and cite Batzner et al. 2026, arXiv:2606.14516.

Each value keeps: source URL, table or sentence location, n, spread, date read.

Rules:
- SwarmHarm values come from the newer public page (https://swarmharm.com/), not from the report-card dataset. This rule overrides item 1 for SwarmHarm (owner decision 2026-12-19). The page has 13 models and 1,248 swarm runs. The dataset has 11 models and 48 runs per model.

## 6. Repo and tooling

- New repo: `one-2/multiagentbay`. Owner creates it.
- Copy from glassbay: `scripts/build.py`, the catalogue spec format, `catalog.html` template, `llms.txt` pattern, `scripts/local_server.py`, `scripts/mcp_server.py`, tests, CI workflow.
- Move: about 96 multi-agent entries (text match, rough count, 2026-12-19). 35 have an agent-count field; 3 have 1,000+ agents.
- glassriver: reuse the gate and extract stages with a multi-agent gate prompt. Optional for the demo.
- Agent setup: same orchestrator, worker, reviewer and checker roles as GlassBay (owner decision 2026-12-19). Same hard rules: no outreach, no Hugging Face writes.

## 7. GlassBay

Freeze. Leave live as is. Add one link to MultiAgentBay.

## 8. Phases

| Phase | Work |
|---|---|
| 1. Demo | Repo and build; suite spec; cards for current models from sourced values; placeholders elsewhere; entry migration; GlassBay link |
| 2. Fill | Replace placeholders with sourced values; add models |
| 3. Run (optional) | Harnesses for suite evals with no public values |

## 9. First issues (phase 1)

1. Create repo from the glassbay tooling; strip single-agent catalogues; CI green.
2. Suite spec as data: `suite/v1.json` (area, eval, metric, direction, source).
3. Card data: one file per model with status per value; import from the report-card datasets, except SwarmHarm (section 5).
4. Card page and grid page, with the placeholder rules in section 4.
5. Migrate multi-agent entries from GlassBay; add the GlassBay cross-link.

## 10. Not checked

- Whether the report-card datasets export cleanly to the card format.
- MultiAgentBench and MirrorCode per-model values.
- SovSim and GovSim metric choice.
- Whether any suite eval is in Every Eval Ever.
- The 96-entry count beyond a text match.
