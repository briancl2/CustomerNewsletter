# AGENTS.md

Use the public repository's scoped Codex entries in [README.md](README.md).
The author owns the source window and confirms each admitted source is public.
Keep generated drafts outside the checkout. Publication and distribution
require separate authorization.

Run focused deterministic tests first and `make check` for software changes.
Stage the exact public changes and obtain independent Codex review before
release. When migrating the review command, use an independently trusted
reviewer on the frozen candidate. Keep unrelated work and published issues
intact. Review and validation do not publish an edition.

The historical role and prompt examples under `legacy/` document the earlier
pipeline. Use them as history. For a new edition use the current authoring
route and the relevant assembly and validation skills.

## Skills (18)

| # | Skill | Purpose |
|---|---|---|
| 1 | url-manifest | Phase 1a: Discover announcement URLs |
| 2 | content-retrieval | Phase 1b: Fetch and extract content |
| 3 | content-consolidation | Phase 1c: Merge discoveries |
| 4 | events-extraction | Phase 2: Extract events and dates |
| 5 | content-curation | Phase 3: Select and organize content |
| 6 | newsletter-assembly | Phase 4: Assemble final newsletter |
| 7 | newsletter-validation | Validate assembled newsletter |
| 8 | newsletter-polishing | Phase 4.5: Apply editorial polish |
| 9 | video-matching | Phase 4.6: Match YouTube videos to entries |
| 10 | editorial-review | Post-assembly editorial corrections |
| 11 | kb-maintenance | Knowledge base upkeep |
| 12 | testing-prompt-changes | A/B test prompt modifications |
| 13 | building-skill | Create new skills (meta-skill) |
| 14 | scope-contract | Manage scope boundaries |
| 15 | curator-notes | Phase 1.5: Process curator brain dump |
| 16 | reviewing-code-locally | Fast local code review |
| 17 | deprecation-consolidation | Phase 4.5: Consolidate deprecation notices |
| 18 | session-log-manager | Archive and inspect Copilot/IDE session logs |

Skills are at `.github/skills/<name>/SKILL.md`.

## Scoring Tools (Layered, Cheapest First)

| Layer | Tool | Max | Use |
|---|---|---|---|
| 1 | `tools/score-structural.sh` | 30 | Gate: must pass before Layer 2 |
| 2 | `tools/score-heuristic.sh` | 41 | Quality dimensions check |
| 3 | `tools/score-selection.sh` | 25 | Content selection quality |
| 4 | `tools/score-v2-rubric.sh` | 50 | Full editorial rubric |

## Key Files

| File | Purpose |
|---|---|
| HYPOTHESES.md | Hypothesis ledger — testable predictions |
| LEARNINGS.md | Append-only operational lessons |
| .github/skills/ | 18 skills |
| tools/ | Scoring + build automation |
| reference/ | Editorial intelligence + source intelligence |
| kb/ | Knowledge base (sources, taxonomy, maintenance) |
