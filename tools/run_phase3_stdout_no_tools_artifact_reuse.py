#!/usr/bin/env python3
"""Evidence-only Phase 3 stdout/no-tools artifact-reuse runner."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from newsletter_experiment_common import load_json, sha256_path, sha256_text
from newsletter_phase_experimenter import (
    load_phase3_prompt_policy,
    materialize_surface,
    prompt_policy_text,
    refresh_phase_experiment_provenance,
    resolve_repo_path,
)

ROOT = Path(__file__).resolve().parent.parent
HOMEBREW_COPILOT = Path("/opt/homebrew/bin/copilot")
NO_REFETCH_SIDECAR_FILENAMES = {
    "phase2_selected_source_ids": "newsletter_phase2_selected_source_ids_{end}.json",
    "phase2_fetch_attempt_ledger": "newsletter_phase2_fetch_attempt_ledger_{end}.json",
    "phase2_no_refetch_compliance": "newsletter_phase2_no_refetch_compliance_{end}.json",
}
COMPETITIVE_CHOICE_PATTERNS = (
    re.compile(
        r"competitive|rival|claude code|alternative|market|ecosystem|"
        r"platform[- ]choice|customer[- ]choice|provider[- ]choice|agent[- ]provider[- ]choice",
        re.IGNORECASE,
    ),
    re.compile(r"bring.*subscription|take.*subscription|anywhere|platform.*open", re.IGNORECASE),
    re.compile(r"agent.*choice|pick.*agent|choose.*agent|multiple.*provider", re.IGNORECASE),
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, help="Fixture-pack manifest")
    parser.add_argument("--surface-id", default="phase2_entry_surface")
    parser.add_argument("--target-repo", required=True)
    parser.add_argument("--model", default="gpt-5.5")
    parser.add_argument("--benchmark-mode", default="")
    parser.add_argument("--run-dir-override", default="")
    parser.add_argument("--phase-timeout-seconds", type=int, default=900)
    parser.add_argument(
        "--copilot-bin",
        default=os.environ.get("COPILOT_BIN") or str(HOMEBREW_COPILOT),
        help="Copilot CLI executable. Defaults to COPILOT_BIN or /opt/homebrew/bin/copilot.",
    )
    parser.add_argument("--agent", default="", help="Optional Copilot agent flag")
    parser.add_argument("--available-tool", action="append", default=[])
    parser.add_argument("--excluded-tool", action="append", default=[])
    parser.add_argument("--skip-materialize", action="store_true")
    parser.add_argument(
        "--preserve-existing-provenance",
        action="store_true",
        help=(
            "Do not refresh the cycle marker or rebind existing receipts before "
            "Phase 3. Use when the wrapper is called inside a full orchestrated "
            "run that already prepared the run marker."
        ),
    )
    parser.add_argument(
        "--phase3-prompt-policy",
        default="",
        help="Optional evidence-only prompt policy JSON to append to the stdout prompt",
    )
    parser.add_argument(
        "--source-pruning-policy",
        default="",
        help=(
            "Optional compact working-set source pruning policy JSON. When set, "
            "the wrapper builds the canonical working set, applies the policy, "
            "and embeds the compact policy output in the no-tools prompt while "
            "validating against the canonical working set."
        ),
    )
    parser.add_argument(
        "--no-refetch-admission",
        default="",
        help="Optional selected-source/no-refetch admission receipt to bind in run metadata",
    )
    parser.add_argument(
        "--require-v2-readiness",
        action="store_true",
        help="Fail closed unless the stdout Phase 3 artifact passes deterministic V2-readiness checks.",
    )
    return parser.parse_args()


def die(message: str) -> None:
    raise SystemExit(message)


def resolve_copilot_bin(raw: str) -> str:
    candidate = str(raw or "").strip() or str(HOMEBREW_COPILOT)
    path = Path(candidate).expanduser()
    if path.is_absolute() or "/" in candidate:
        return str(path.resolve()) if path.exists() else candidate
    resolved = shutil.which(candidate)
    if resolved:
        return str(Path(resolved).resolve())
    if candidate == "copilot" and HOMEBREW_COPILOT.exists():
        return str(HOMEBREW_COPILOT.resolve())
    return candidate


def json_dumps(payload: Any) -> str:
    return json.dumps(payload, indent=2, sort_keys=True) + "\n"


def append_log(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(text)
        if text and not text.endswith("\n"):
            handle.write("\n")


def run_logged(cmd: list[str], *, cwd: Path, env: dict[str, str], log_file: Path) -> int:
    append_log(log_file, "$ " + " ".join(cmd) + "\n")
    completed = subprocess.run(cmd, cwd=cwd, env=env, text=True, capture_output=True, check=False)
    append_log(log_file, completed.stdout)
    append_log(log_file, completed.stderr)
    return completed.returncode


def load_manifest(path_text: str) -> dict[str, Any]:
    path = Path(path_text).expanduser().resolve()
    payload = load_json(path)
    if not isinstance(payload, dict):
        die(f"Fixture manifest not found or invalid JSON: {path}")
    payload["_manifest_path"] = str(path)
    return payload


def write_prompt_metadata(
    *,
    path: Path,
    base_prompt: str,
    full_prompt: str,
    policy: dict[str, Any] | None,
    policy_path: Path | None,
    working_set: Path,
    scaffold: Path,
    source_pruning_policy: Path | None,
    source_pruning_context: Path | None,
    source_pruning_receipt: Path | None,
    no_refetch_admission: Path | None,
    no_refetch_sidecar_materialization: dict[str, Any] | None,
) -> None:
    payload = {
        "schema_version": 1,
        "receipt_type": "phase3_stdout_no_tools_prompt_metadata",
        "base_prompt_sha256": sha256_text(base_prompt),
        "full_prompt_sha256": sha256_text(full_prompt),
        "working_set_path": str(working_set),
        "working_set_sha256": sha256_path(working_set) if working_set.exists() else None,
        "scaffold_path": str(scaffold),
        "scaffold_sha256": sha256_path(scaffold) if scaffold.exists() else None,
        "source_pruning_applied": source_pruning_context is not None,
        "source_pruning_policy_path": str(source_pruning_policy) if source_pruning_policy else None,
        "source_pruning_policy_sha256": (
            sha256_path(source_pruning_policy)
            if source_pruning_policy and source_pruning_policy.exists()
            else None
        ),
        "source_pruning_context_path": str(source_pruning_context) if source_pruning_context else None,
        "source_pruning_context_sha256": (
            sha256_path(source_pruning_context)
            if source_pruning_context and source_pruning_context.exists()
            else None
        ),
        "source_pruning_receipt_path": str(source_pruning_receipt) if source_pruning_receipt else None,
        "source_pruning_receipt_sha256": (
            sha256_path(source_pruning_receipt)
            if source_pruning_receipt and source_pruning_receipt.exists()
            else None
        ),
        "policy_enabled": policy is not None,
        "policy_id": policy.get("policy_id") if policy else None,
        "policy_path": str(policy_path) if policy_path else None,
        "policy_sha256": sha256_path(policy_path) if policy_path else None,
        "no_refetch_admission_path": str(no_refetch_admission) if no_refetch_admission else None,
        "no_refetch_admission_sha256": (
            sha256_path(no_refetch_admission)
            if no_refetch_admission and no_refetch_admission.exists()
            else None
        ),
        "no_refetch_sidecar_materialization": no_refetch_sidecar_materialization,
        "non_claims": [
            "This prompt is evidence-only and does not change production behavior.",
            "This metadata binds the stdout/no-tools candidate prompt only.",
        ],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json_dumps(payload), encoding="utf-8")


def is_sha256(value: Any) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(char in "0123456789abcdef" for char in value.lower())


def source_contains_competitive_choice(text: str) -> bool:
    return any(pattern.search(text or "") for pattern in COMPETITIVE_CHOICE_PATTERNS)


def resolve_no_refetch_sidecar_source(
    source_text: str,
    *,
    admission_path: Path,
    target_repo: Path,
    filename: str,
    expected_sha: str,
) -> Path:
    raw_path = Path(source_text).expanduser()
    candidates: list[Path] = []
    candidates.append((admission_path.parent / "workspace" / filename).resolve())
    if raw_path.is_absolute():
        candidates.append(raw_path)
    else:
        candidates.append((target_repo / raw_path).resolve())
        candidates.append((admission_path.parent / raw_path).resolve())

    seen: set[str] = set()
    mismatches: list[str] = []
    for candidate in candidates:
        key = str(candidate)
        if key in seen:
            continue
        seen.add(key)
        if not candidate.exists():
            continue
        actual_sha = sha256_path(candidate)
        if actual_sha == expected_sha:
            return candidate
        mismatches.append(f"{candidate} sha256={actual_sha}")
    die(
        "No-refetch sidecar source not found with matching hash for "
        f"{filename}; expected {expected_sha}; tried: "
        f"{', '.join(str(candidate) for candidate in candidates)}"
        + (f"; mismatches: {', '.join(mismatches)}" if mismatches else "")
    )


def materialize_no_refetch_sidecars(admission_path: Path, target_repo: Path, end: str, log_file: Path) -> dict[str, Any]:
    """Copy no-refetch sidecars named by an admission receipt into the candidate repo."""
    admission = load_json(admission_path)
    if admission.get("admission_verdict") != "admit_no_refetch":
        die(f"No-refetch admission receipt verdict is not admit_no_refetch: {admission_path}")
    if admission.get("no_refetch_compliance") != "pass":
        die(f"No-refetch admission receipt compliance is not pass: {admission_path}")
    if admission.get("blockers") not in (None, []):
        die(f"No-refetch admission receipt has blockers: {admission_path}")
    generated = admission.get("generated_artifacts")
    if not isinstance(generated, dict):
        die(f"No-refetch admission receipt lacks generated_artifacts: {admission_path}")

    workspace = target_repo / "workspace"
    workspace.mkdir(parents=True, exist_ok=True)
    copied: dict[str, Any] = {}
    materialized_at = dt.datetime.now(tz=dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for artifact_name, filename_template in NO_REFETCH_SIDECAR_FILENAMES.items():
        filename = filename_template.format(end=end)
        artifact = generated.get(artifact_name)
        if not isinstance(artifact, dict):
            die(f"No-refetch admission receipt lacks {artifact_name}: {admission_path}")
        source_text = str(artifact.get("path") or "").strip()
        if not source_text:
            die(f"No-refetch admission artifact lacks path for {artifact_name}: {admission_path}")

        expected_sha = artifact.get("sha256")
        if not is_sha256(expected_sha):
            die(f"No-refetch admission artifact lacks valid sha256 for {artifact_name}: {admission_path}")
        source_path = resolve_no_refetch_sidecar_source(
            source_text,
            admission_path=admission_path,
            target_repo=target_repo,
            filename=filename,
            expected_sha=expected_sha,
        )
        actual_source_sha = sha256_path(source_path)

        destination = workspace / filename
        shutil.copy2(source_path, destination)
        actual_destination_sha = sha256_path(destination)
        if actual_destination_sha != expected_sha:
            die(
                f"No-refetch sidecar destination hash mismatch for {artifact_name}: "
                f"expected {expected_sha}, got {actual_destination_sha}"
            )
        copied[artifact_name] = {
            "source_path": str(source_path),
            "source_sha256": actual_source_sha,
            "destination_path": str(destination),
            "sha256": actual_destination_sha,
        }
    result = {
        "materialized_at_utc": materialized_at,
        "admission_path": str(admission_path),
        "admission_sha256": sha256_path(admission_path),
        "sidecars": copied,
    }
    append_log(log_file, "Materialized no-refetch sidecars: " + json.dumps(result, sort_keys=True))
    return result


def strip_outer_code_fence(text: str) -> str:
    lines = text.strip().splitlines()
    if len(lines) >= 2 and lines[0].strip().startswith("```") and lines[-1].strip() == "```":
        return "\n".join(lines[1:-1]).strip() + "\n"
    return text.rstrip() + "\n"


def extract_candidate_stdout(raw_text: str) -> str:
    """Extract raw assistant content from Copilot JSONL output when available."""
    messages: list[str] = []
    for line in raw_text.splitlines():
        if not line.strip():
            continue
        try:
            payload = json.loads(line)
        except json.JSONDecodeError:
            continue
        if payload.get("type") != "assistant.message":
            continue
        data = payload.get("data")
        if not isinstance(data, dict):
            continue
        content = data.get("content")
        if isinstance(content, str) and content.strip():
            messages.append(content)
    if messages:
        return strip_outer_code_fence(messages[-1])
    return strip_outer_code_fence(raw_text)


def run_phase3_stdout(args: argparse.Namespace) -> int:
    print("This legacy route is retired. Use make newsletter-gen with admitted public sources.", file=sys.stderr)
    return 69


def write_run_metadata(
    *,
    run_dir: Path,
    run_id: str,
    start: str,
    end: str,
    mode: str,
    model: str,
    manifest: dict[str, Any],
    manifest_path: Path,
    prompt_metadata_path: Path,
    raw_stdout: Path,
    candidate_stdout: Path,
    materialized_artifact: Path,
    validation_result: Path,
    tool_filters: dict[str, list[str]],
    source_pruning_policy: Path | None,
    source_pruning_context: Path | None,
    source_pruning_receipt: Path | None,
    no_refetch_path: Path | None,
    no_refetch_sidecar_materialization: dict[str, Any] | None,
    preserve_existing_provenance: bool,
) -> None:
    payload = {
        "schema_version": 1,
        "receipt_type": "phase3_stdout_no_tools_artifact_reuse_run_metadata",
        "generated_at_utc": dt.datetime.now(tz=dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "run_id": run_id,
        "start": start,
        "end": end,
        "mode": mode,
        "model": model,
        "run_dir": str(run_dir),
        "fixture_manifest_path": str(manifest_path),
        "fixture_manifest_sha256": sha256_path(manifest_path),
        "fixture_manifest_id": manifest.get("manifest_id"),
        "source_run_id": manifest.get("run_id"),
        "preserve_existing_provenance": preserve_existing_provenance,
        "prompt_metadata_path": str(prompt_metadata_path),
        "prompt_metadata_sha256": sha256_path(prompt_metadata_path),
        "raw_stdout_path": str(raw_stdout),
        "raw_stdout_sha256": sha256_path(raw_stdout),
        "stdout_artifact_path": str(candidate_stdout),
        "stdout_artifact_sha256": sha256_path(candidate_stdout),
        "materialized_artifact_path": str(materialized_artifact),
        "materialized_artifact_sha256": sha256_path(materialized_artifact),
        "validation_result_path": str(validation_result),
        "validation_result_sha256": sha256_path(validation_result),
        "tool_filters": tool_filters,
        "source_pruning_applied": source_pruning_context is not None,
        "source_pruning_policy_path": str(source_pruning_policy) if source_pruning_policy else None,
        "source_pruning_policy_sha256": sha256_path(source_pruning_policy) if source_pruning_policy else None,
        "source_pruning_context_path": str(source_pruning_context) if source_pruning_context else None,
        "source_pruning_context_sha256": sha256_path(source_pruning_context) if source_pruning_context else None,
        "source_pruning_receipt_path": str(source_pruning_receipt) if source_pruning_receipt else None,
        "source_pruning_receipt_sha256": sha256_path(source_pruning_receipt) if source_pruning_receipt else None,
        "no_refetch_admission_path": str(no_refetch_path) if no_refetch_path else None,
        "no_refetch_admission_sha256": sha256_path(no_refetch_path) if no_refetch_path else None,
        "no_refetch_sidecar_materialization": no_refetch_sidecar_materialization,
        "non_claims": [
            "This is disabled-by-default evidence tooling.",
            "This run metadata is not production behavior and not a durable savings claim.",
        ],
    }
    (run_dir / "run-metadata.json").write_text(json_dumps(payload), encoding="utf-8")


def write_summary(
    run_dir: Path,
    run_id: str,
    start: str,
    end: str,
    mode: str,
    model: str,
    build_rc: int | None,
    receipt_working_rc: int | None,
    init_rc: int | None,
    phase_rc: int | None,
    validation_rc: int | None,
    receipt_rc: int | None,
    materialization_rc: int | None,
    log_file: Path,
) -> None:
    codes = [build_rc, receipt_working_rc, init_rc, phase_rc, validation_rc, receipt_rc]
    known = [code for code in codes if code is not None]
    overall = next((code for code in known if code != 0), 0 if known and all(code == 0 for code in known) else None)
    status = "pass" if overall == 0 else "fail"
    (run_dir / "summary.md").write_text(
        f"""# Phase 3 Stdout/No-Tools Artifact-Reuse Summary
- Run ID: {run_id}
- Date Range: {start} to {end}
- Mode: {mode}
- Model: {model}
- Build Return Code: {build_rc}
- Working Set Receipt Return Code: {receipt_working_rc}
- Init Return Code: {init_rc}
- Phase Return Code: {phase_rc}
- Validation Return Code: {validation_rc}
- Curated Receipt Return Code: {receipt_rc}
- Materialization Return Code: {materialization_rc}
- Overall Return Code: {overall}
- Final Status: {status}
- Log: {log_file}
""",
        encoding="utf-8",
    )


def main() -> int:
    print("This legacy route is retired. Use make newsletter-gen with admitted public sources.", file=sys.stderr)
    return 69


if __name__ == "__main__":
    raise SystemExit(main())
