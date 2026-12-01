# Customer Newsletter Generator

Draft GitHub customer newsletters from verified public sources. This repository also preserves published editions, historical workflow documentation and offline scoring tools.

## Draft a newsletter with Codex

Use a current Codex CLI on PATH, signed in through your normal account, plus
Python 3, Git and Bash. The command selects no specific model.

Both live commands use a clean instruction context. If your default Codex home
contains `AGENTS.md` or `AGENTS.override.md`, sign into a separate private
directory with the standard Codex login command and set `CODEX_HOME` to it for
the drafting and review commands.

```bash
export CODEX_HOME="$HOME/.codex-newsletter"
mkdir -p -m 700 "$CODEX_HOME"
codex login
```

The request-only targets work without a Codex sign-in.

Use the [historical public-source example](reference/public-source-example.json)
for the February 1–13 example, or prepare a JSON array of your own. Each record has four
strings: `title`, `date` (YYYY-MM-DD), `url` (public HTTPS), and `evidence`
(the facts you verified on that public source). Use sources announced in the
requested window and review the file before submitting it to your Codex
account. The renderer validates the input shape, dates and URL syntax. You own
verification of each source's public access and factual claims.

```bash
make newsletter-gen START=2026-02-01 END=2026-02-13 \
  SOURCES=reference/public-source-example.json \
  OUTPUT="$HOME/newsletter-work/february-draft.md"
```

Create the destination directory first. Choose a new Markdown filename
outside this checkout. The command runs Codex on the supplied evidence,
validates the returned Markdown and creates the draft only on success. Use
plain inline links to admitted URLs. The
draft is a local editorial artifact. Commit, Pages and distribution are
separate decisions. An agent already working in Codex can use
`make newsletter-request` with the same arguments, then write the task's
draft and run `make validate-newsletter FILE=...`.

The example includes dated product sources and no dated events. Source discovery
and source verification happen before authoring. This command does not run the
historical pipeline or renew its benchmark scores. Use `make test-benchmark` for
the retained regression checks.

Review only changes intended for the public repository. Stage those changes,
then run `make review` for an independent Codex verdict bound to that staged
tree. Use `make review-request` to inspect the exact packet locally first.
An empty, unsupported or oversized index stops before invoking Codex. See the
[staged review guide](.github/skills/reviewing-code-locally/SKILL.md).

The historical full-cycle, proof, phase, build and editorial campaign
commands are retired. Saved analysis, benchmarks and validation can still
be read and run offline. Use `make build-score` for the structural and heuristic
score reports and `make editorial-analyze` for archive metrics. Published
writing about Copilot is available below.

## Current Release Bundle: May 2026

The May 2026 bundle is the current public companion for the cost-aware newsletter
generation work. It is meant to help a developer answer three practical
questions:

1. How do I generate a newsletter with fewer wasted tokens?
2. How do I optimize a similar agentic workflow without lowering quality?
3. What changed across the newsletter generation system beyond the May issue
  itself?

Start here:

- [Start here](release_bundle/2026-05_newsletter_cost_optimization/START_HERE.md) -- thin pointer to the customer companion.
- [Customer companion](release_bundle/2026-05_newsletter_cost_optimization/CUSTOMER_COMPANION.md) -- canonical landing page with developer and admin guidance for cost-aware Copilot usage.
- [System release notes](release_bundle/2026-05_newsletter_cost_optimization/NEWSLETTER_SYSTEM_RELEASE_NOTES.md) -- technical deep dive with exact before/after token counts, code links, and an illustrative cost translation.
- [Admin and FinOps guide](release_bundle/2026-05_newsletter_cost_optimization/ADMIN_FINOPS_GUIDE.md) -- budgets, reporting, governance, attribution, baseline, and showback guidance.
- [Developer guide](release_bundle/2026-05_newsletter_cost_optimization/DEVELOPER_GUIDE.md) -- cost-aware agentic workflows with worked examples.
- [Product feature quick hits](release_bundle/2026-05_newsletter_cost_optimization/PRODUCT_FEATURE_QUICK_HITS.md) -- first-party source inventory for billing, budgets, observability, routing, and token-mechanics references.

Published wording intentionally uses rounded aggregate/proxy metrics and caveats.
Exact retained-run logs, raw token tables, and detailed source notes are not
tracked here.

## Lower-Token Newsletter Workflow

Use the Codex drafting entry above for a new edition. The published case studies describe historical workflow comparisons.

Optimization order:

1. Bind the date range, source set, and acceptance criteria before generation.
2. Reuse accepted artifacts only when identity, freshness, and scope are clear.
3. Compact expensive curation inputs only after preserving required source
  classes and fallback.
4. Suppress broad search or tools only when the relevant files and artifacts are
  already known.
5. Promote model, reasoning, or output-shape changes only after route-level
  validation passes.

The May bundle explains the measured workflow signal and the claim boundaries in
more detail. It does not claim Copilot billing savings, durable savings, model
superiority, or universal percentages.

## System Overview

| Component | Count | Key Files |
|-----------|-------|-----------|
| **Skills** | 18 | `.github/skills/*/SKILL.md` |
| **Historical agents** | 4 | `legacy/agents/*.agent.md` |
| **Historical prompts** | 8 | `legacy/prompts/*.prompt.md` |
| **Scoring tools** | 7 | `tools/score-*.sh` |
| **KB sources** | 72 | `kb/SOURCES.yaml` |
| **Reference docs** | 20 | `reference/` |

## Historical Pipeline Phases

The original six-phase workflow (1A–4) used optional polish, enrichment and
editorial stages (4.5–5).

| Phase | Skill | Input | Output |
|-------|-------|-------|--------|
| 1A | url-manifest | DATE_RANGE, SOURCES.yaml | Candidate URLs |
| 1B | content-retrieval | URL manifest | 5 interim files |
| 1C | content-consolidation | Interim files | 30-50 discoveries |
| 2 | events-extraction | Event URLs | Event tables |
| 3 | content-curation | Discoveries | 15-20 curated sections |
| 4 | newsletter-assembly | Curated + Events | Final newsletter |
| 4.5 | newsletter-polishing, deprecation-consolidation | Assembled newsletter | Polished newsletter |
| 4.6 | video-matching | Polished newsletter | Video-enriched newsletter |
| 5 | editorial-review | Human corrections | Updated newsletter |

## Target Audience

Engineering Managers, DevOps Leads, and IT Leadership at large regulated enterprises (Healthcare, Manufacturing, Financial Services).

## Key Directories

| Path | Purpose |
|------|---------|
| `.github/skills/` | 18 pipeline and meta skills |
| `legacy/prompts/` | Archived phase and pipeline instructions |
| `reference/` | Editorial intelligence, source intelligence, methodology |
| `kb/` | Knowledge base with 72 source entries |
| `tools/` | Scoring, build automation, archival scripts |
| `output/` | Final newsletter files |
| `archive/` | Historical newsletters by year |
| `workspace/` | Pipeline intermediates during local runs; only `.gitkeep` is tracked |
| `benchmark/` | Gitignored benchmark scratch space, created on demand |

## Methodology

- **HIGR** (Hypothesis-Implement-Grade-Rework) for all changes
- **Layered scoring**: structural (free) -> heuristic (5s) -> selection (benchmark) -> editorial rubric
- **Feed-forward learnings**: recurring lessons captured back into skills, validation, and reference guidance
- **Skills-first**: domain logic in skills, the historical agent coordinated the phases

## Makefile Targets

```bash
make validate-all-skills       # Validate all skills
make validate-newsletter FILE= # Validate a newsletter
make validate-kb               # KB link health check
make kb-poll                   # Poll sources for new content
make score-all                 # Run all scoring layers
make newsletter-gen START= END= SOURCES= OUTPUT= # Draft from verified public sources
make help                      # Show documented targets
```

Newsletter-specific validation can also be run directly:

```bash
bash .github/skills/newsletter-validation/scripts/validate_newsletter.sh output/YYYY-MM_month_newsletter.md
bash tools/validate_pipeline_strict.sh START_DATE END_DATE --require-fresh --production-artifacts
bash tools/score-v2-rubric.sh output/YYYY-MM_month_newsletter.md
```

## Documentation

- [May cost optimization bundle](release_bundle/2026-05_newsletter_cost_optimization/CUSTOMER_COMPANION.md) -- canonical shipped-newsletter companion, persona paths, playbooks, examples, and system release notes
- [February public launch bundle](release_bundle/2026-02_newsletter_launch/public/START_HERE.md) -- public case study and runnable example
