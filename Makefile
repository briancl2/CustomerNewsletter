.PHONY: help check closure-identity validate-structure validate-skill validate-all-skills test-closure-identity

export START END MODE SOURCES OUTPUT MODEL FILE
export COMMAND MANIFEST SURFACE_ID TARGET_REPO

CLOSURE_PHASE ?= local-validation
CLOSURE_PARENT_COMMAND ?= make closure-identity
CLOSURE_IDENTITY_FIELDS = closure_run_id closure_phase closure_trigger evidence_reuse_key parent_command github_run_id github_run_attempt

check: ## Run the full repo validation battery
	@$(MAKE) --no-print-directory closure-identity CLOSURE_PHASE=check CLOSURE_PARENT_COMMAND="make check"
	@bash tools/test_all.sh

closure-identity: ## Emit local/CI closure-run identity fields
	@CLOSURE_IDENTITY_FIELDS="$(CLOSURE_IDENTITY_FIELDS)" python3 tools/emit_closure_identity.py --phase "$(CLOSURE_PHASE)" --parent-command "$(CLOSURE_PARENT_COMMAND)"

help: ## Show available targets
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-30s\033[0m %s\n", $$1, $$2}'

validate-structure: ## Verify all required files and directories exist
	@echo "Validating repo structure..."
	@errors=0; \
	for f in legacy/agents/customer_newsletter.agent.md \
		legacy/agents/upgrade-advisor.agent.md \
		AGENTS.md \
		legacy/prompts/README.md \
		legacy/prompts/run_pipeline.prompt.md \
		.github/skills/editorial-review/SKILL.md \
		reference/editorial-intelligence.md \
		reference/github_common_jargon.md \
		README.md Makefile .gitignore; do \
		if [ ! -f "$$f" ]; then echo "MISSING: $$f"; errors=$$((errors + 1)); fi; \
	done; \
	for d in archive/2024 archive/2025 workspace/archived output; do \
		if [ ! -d "$$d" ]; then echo "MISSING DIR: $$d"; errors=$$((errors + 1)); fi; \
	done; \
	prompt_count=$$(find legacy/prompts -name "phase_*.prompt.md" 2>/dev/null | wc -l | tr -d ' '); \
	if [ "$$prompt_count" -ne 6 ]; then echo "WRONG COUNT: prompts ($$prompt_count != 6)"; errors=$$((errors + 1)); fi; \
	if [ "$$errors" -eq 0 ]; then echo "✅ All structure checks passed"; else echo "❌ $$errors check(s) failed"; exit 1; fi

validate-skill: ## Validate a skill directory (SKILL=.github/skills/skill-name)
	@if [ -z "$(SKILL)" ]; then echo "Usage: make validate-skill SKILL=.github/skills/skill-name"; exit 1; fi
	@python3 tools/validate_skill.py $(SKILL)

validate-all-skills: ## Validate all skills
	@errors=0; \
	for d in .github/skills/*/; do \
		if python3 tools/validate_skill.py "$$d" 2>/dev/null; then \
			true; \
		else \
			errors=$$((errors + 1)); \
		fi; \
	done; \
	if [ "$$errors" -eq 0 ]; then echo "✅ All skills passed validation"; else echo "❌ $$errors skill(s) failed"; exit 1; fi

validate-fleet: ## Validate fleet skill-building output (run after fleet completes)
	@bash tools/validate_fleet_output.sh

score-structural: ## Run Layer 1 structural rubric scoring
	@bash tools/score-structural.sh

score-heuristic: ## Run Layer 2 heuristic quality scoring (gate: structural must pass first)
	@bash tools/score-heuristic.sh

score-all: ## Run all scoring layers in order (cheapest first)
	@bash tools/score-structural.sh && bash tools/score-heuristic.sh

build-score: ## Score the public skills offline and save the reports
	@bash tools/run_build.sh score

build-preflight build-fleet build-test build-rework build-refactor build-ship build-all:
	@bash tools/run_build.sh

editorial-analyze: ## Phase A: Structural analysis of all 14 newsletters (free, deterministic)
	@bash tools/run_editorial_intel.sh analyze

editorial-mine editorial-synthesize editorial-all:
	@bash tools/run_editorial_intel.sh retired

score-selection: ## Score selection quality: compare skill output vs benchmark (SKILL_OUT= BENCH=)
	@if [ -z "$(SKILL_OUT)" ] || [ -z "$(BENCH)" ]; then echo "Usage: make score-selection SKILL_OUT=path BENCH=path"; exit 1; fi
	@bash tools/score-selection.sh $(SKILL_OUT) $(BENCH)

validate-newsletter: ## Validate a newsletter file (FILE=path/to/newsletter.md)
	@test -n "$$FILE" || { echo "Usage: make validate-newsletter FILE=path/to/newsletter.md"; exit 1; }
	@bash .github/skills/newsletter-validation/scripts/validate_newsletter.sh "$$FILE"

validate-kb: ## Run kb link health check (dry-run)
	@python3 .github/skills/kb-maintenance/scripts/check_link_health.py --dry-run

kb-poll: ## Poll sources for new content (dry-run)
	@python3 .github/skills/kb-maintenance/scripts/poll_sources.py --dry-run

newsletter-gen: ## Author a private draft from public sources (START= END= SOURCES= OUTPUT=)
	@test -z "$${MODEL:-}" || { printf '%s\n' 'Select the model through the installed Codex route.' >&2; exit 2; }
	@python3 -I -B tools/codex_workflow.py generate "$$START" "$$END" "$$SOURCES" "$$OUTPUT"

newsletter newsletter-fresh: newsletter-gen

newsletter-proof-run newsletter-orchestrated newsletter-orchestrated-proof stage16-fast:
	@printf '%s\n' 'This legacy route is retired. Use make newsletter-gen with admitted public sources.' >&2
	@exit 69

newsletter-cost-profiler: ## Build per-run and per-phase cost ledger from retained runs ([RUN_DIR=] [OUTPUT=] [PRICING_SNAPSHOT=])
	@python3 tools/newsletter_cost_profiler.py $$( [ -n "$(RUN_DIR)" ] && printf '%s %s ' --run-dir "$(RUN_DIR)" ) $$( [ -n "$(OUTPUT)" ] && printf '%s %s ' --output "$(OUTPUT)" ) $$( [ -n "$(PRICING_SNAPSHOT)" ] && printf '%s %s ' --pricing-snapshot "$(PRICING_SNAPSHOT)" )

newsletter-hotspot-auditor: ## Rank retained run cost/token hotspots ([PROFILER_JSON=] [RUN_DIR=] [OUTPUT=] [PRICING_SNAPSHOT=])
	@python3 tools/newsletter_hotspot_auditor.py $$( [ -n "$(PROFILER_JSON)" ] && printf '%s %s ' --profiler-json "$(PROFILER_JSON)" ) $$( [ -n "$(RUN_DIR)" ] && printf '%s %s ' --run-dir "$(RUN_DIR)" ) $$( [ -n "$(OUTPUT)" ] && printf '%s %s ' --output "$(OUTPUT)" ) $$( [ -n "$(PRICING_SNAPSHOT)" ] && printf '%s %s ' --pricing-snapshot "$(PRICING_SNAPSHOT)" )

newsletter-phase-experimenter: ## Inventory or materialize retained phase artifacts
	@set -- "$$COMMAND" --manifest "$$MANIFEST"; \
	if [ -n "$$SURFACE_ID" ]; then set -- "$$@" --surface-id "$$SURFACE_ID"; fi; \
	if [ -n "$$TARGET_REPO" ]; then set -- "$$@" --target-repo "$$TARGET_REPO"; fi; \
	python3 tools/newsletter_phase_experimenter.py "$$@"

newsletter-request: ## Render a task for the current agent (START= END= SOURCES= OUTPUT=)
	@python3 -I -B tools/codex_workflow.py generation-request "$$START" "$$END" "$$SOURCES" "$$OUTPUT"

newsletter-render-prompt: ## Render a scoped authoring task or an old dated reference
	@if [ -z "$$SOURCES" ] && [ -z "$$OUTPUT" ]; then \
	    bash tools/render_product_run_prompt.sh "$$START" "$$END" "$${MODE:-production}"; \
	else \
	    bash tools/render_product_run_prompt.sh "$$START" "$$END" "$$SOURCES" "$$OUTPUT"; \
	fi

newsletter-prepare: ## Prepare cycle marker (START= END= NO_REUSE=1 optional)
	@if [ -z "$(START)" ] || [ -z "$(END)" ]; then echo "Usage: make newsletter-prepare START=YYYY-MM-DD END=YYYY-MM-DD [NO_REUSE=1]"; exit 1; fi
	@if [ "$(NO_REUSE)" = "1" ]; then \
		bash tools/prepare_newsletter_cycle.sh $(START) $(END) --no-reuse; \
	else \
		bash tools/prepare_newsletter_cycle.sh $(START) $(END); \
	fi

newsletter-validate-strict: ## Strict contract validation (START= END= REQUIRE_FRESH=1 optional BENCHMARK_MODE=optional)
	@if [ -z "$(START)" ] || [ -z "$(END)" ]; then echo "Usage: make newsletter-validate-strict START=YYYY-MM-DD END=YYYY-MM-DD [REQUIRE_FRESH=1] [BENCHMARK_MODE=mode]"; exit 1; fi
	@if [ "$(REQUIRE_FRESH)" = "1" ]; then \
		if [ -n "$(BENCHMARK_MODE)" ]; then \
			bash tools/validate_pipeline_strict.sh $(START) $(END) --require-fresh --benchmark-mode $(BENCHMARK_MODE); \
		else \
			bash tools/validate_pipeline_strict.sh $(START) $(END) --require-fresh; \
		fi; \
	else \
		if [ -n "$(BENCHMARK_MODE)" ]; then \
			bash tools/validate_pipeline_strict.sh $(START) $(END) --benchmark-mode $(BENCHMARK_MODE); \
		else \
			bash tools/validate_pipeline_strict.sh $(START) $(END); \
		fi; \
	fi

newsletter-validate-benchmark: ## Strict benchmark-mode validation (START= END= MODE=, REQUIRE_FRESH=1 optional)
	@if [ -z "$(START)" ] || [ -z "$(END)" ] || [ -z "$(MODE)" ]; then echo "Usage: make newsletter-validate-benchmark START=YYYY-MM-DD END=YYYY-MM-DD MODE=feb2026_consistency [REQUIRE_FRESH=1]"; exit 1; fi
	@if [ "$(REQUIRE_FRESH)" = "1" ]; then \
		bash tools/validate_pipeline_strict.sh $(START) $(END) --require-fresh --benchmark-mode $(MODE); \
	else \
		bash tools/validate_pipeline_strict.sh $(START) $(END) --benchmark-mode $(MODE); \
	fi

# Archived newsletter production controls remain available through the validators.

test-archive: ## Run archive_workspace.sh test suite
	@bash tools/test_archive_workspace.sh

test-closure-identity: ## Run closure-run identity regression tests
	@bash tools/test_closure_identity.sh

test-validator: ## Run newsletter validator self-test (known-good + known-bad)
	@bash tools/test_validator.sh

test-phase3: ## Run Phase 3 contract regression suite
	@if [ -f workspace/newsletter_phase3_working_set_2026-04-16.md ]; then \
		bash tools/test_phase3_contracts.sh; \
	else \
		echo "SKIP: Phase 3 contract tests require private April workspace fixture"; \
	fi

validate-phase3-instruction-contract: ## Validate the Phase 3 instruction/path contract
	@python3 tools/validate_phase3_instruction_contract.py

test-phase3-instruction: ## Run Phase 3 instruction/path contract regression suite
	@bash tools/test_phase3_instruction_contract.sh

test-phase-route-lock-telemetry: ## Run Phase telemetry route-lock regression suite
	@bash tools/test_phase_route_lock_telemetry.sh

backfill-receipt-order: ## Backfill receipt_order into a legacy receipt file (RECEIPTS= ARTIFACT_ROOT=)
	@if [ -z "$(RECEIPTS)" ] || [ -z "$(ARTIFACT_ROOT)" ]; then echo "Usage: make backfill-receipt-order RECEIPTS=path/to/newsletter_phase_receipts.json ARTIFACT_ROOT=path/to/artifacts"; exit 1; fi
	@python3 tools/backfill_receipt_order.py "$(RECEIPTS)" --artifact-root "$(ARTIFACT_ROOT)"

test-receipt-order-backfill: ## Run retained receipt-order backfill regression suite
	@bash tools/test_receipt_order_backfill.sh

test-product-prompt: ## Run product prompt renderer regression suite
	@bash tools/test_product_run_prompt.sh

test-product-validation: ## Run retained product validation replay suite
	@if [ -f tools/test_product_run_validation.sh ]; then \
		bash tools/test_product_run_validation.sh; \
	else \
		echo "SKIP: retained product validation requires private retained-run tooling"; \
	fi

test-product-audit: ## Run product run-audit collector suite
	@bash tools/test_product_run_audit.sh

test-product-snapshot: ## Run retained product snapshot suite
	@bash tools/test_product_run_snapshot.sh

test-source-pruning: ## Run source/candidate pruning experiment tests
	@bash tools/test_source_pruning_experiment.sh

test-phase3-compact-working-set-gate: ## Run Phase 3 compact working-set gate packet tests
	@if [ -f tools/test_phase3_compact_working_set_gate_packet.sh ]; then \
		bash tools/test_phase3_compact_working_set_gate_packet.sh; \
	else \
		echo "SKIP: Phase 3 compact working-set gate tests require private feature-flag tooling"; \
	fi

test-phase3-v2-readiness: ## Run Phase 3 V2 readiness regression tests
	@bash tools/test_phase3_v2_readiness.sh

test-cost-opt-stack: ## Run integrated cost optimization stack render tests
	@if [ -f tools/test_cost_opt_stack_orchestrator.sh ]; then \
		bash tools/test_cost_opt_stack_orchestrator.sh; \
	else \
		echo "SKIP: cost optimization stack tests require private feature-flag tooling"; \
	fi

test-current-cycle-cost-stack-inputs: ## Run current-cycle cost stack input builder tests
	@bash tools/test_current_cycle_cost_stack_inputs.sh

test-output-shape: ## Run output-shape experiment tests
	@bash tools/test_output_shape_experiment.sh

test-output-shape-amplification: ## Run output-shape amplification trace receipt tests
	@bash tools/test_output_shape_amplification_trace_receipt.sh

test-benchmark: ## Run multi-cycle benchmark regression (Dec, Aug, Jun)
	@bash tools/test_benchmark_regression.sh

test-all: ## Run ALL test suites (structure, unit, scoring, benchmark)
	@bash tools/test_all.sh

check-intel-sync: ## Check intelligence file propagation across all surfaces
	@bash tools/check_intelligence_sync.sh

test-intel-effectiveness: ## Test intelligence gap encoding effectiveness (target >=30%)
	@bash tools/test_intelligence_effectiveness.sh

test-polishing: ## Test polishing rules and benchmark data
	@bash tools/test_polishing_rules.sh

review: ## Review the exact staged tree with Codex
	@bash .github/skills/reviewing-code-locally/scripts/local_review.sh

review-request: ## Print the exact staged review input without starting a reviewer
	@bash .github/skills/reviewing-code-locally/scripts/local_review.sh review-request

## Archive VS Code and CLI session logs (uses new SLM skill)
archive-sessions: ## Copy VS Code + CLI session logs to runs/sessions/
	@bash .github/skills/session-log-manager/scripts/session-archive.sh --repo CustomerNewsletter

## Scan session stores, report sizes, flag hotspots
session-health: ## Session log health check
	@bash .github/skills/session-log-manager/scripts/session-health-check.sh

## Archive sessions for a specific repo (REPO=name)
session-archive: ## Archive sessions (REPO=CustomerNewsletter)
	@bash .github/skills/session-log-manager/scripts/session-archive.sh --repo $(REPO)

## Compress archived sessions older than 7 days
session-rotate: ## Rotate and compress old session archives
	@bash .github/skills/session-log-manager/scripts/session-rotate.sh
