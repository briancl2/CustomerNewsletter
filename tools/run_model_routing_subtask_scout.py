#!/usr/bin/env python3
"""Evidence-only Phase 3 subtask-boundary model-routing scout."""

from __future__ import annotations

import sys
import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

from newsletter_phase_experimenter import (
    append_log,
    env_flag_enabled,
    json_dumps,
    load_manifest,
    materialize_surface,
    path_for_copilot_phase,
    resolve_copilot_bin,
    resolve_manifest_repo_root,
    run_logged,
    run_phase3_signature_scan,
    sha256_file,
)


ROOT = Path(__file__).resolve().parent.parent
PLACEHOLDER = "BURST35_SUBTASK_PLACEHOLDER"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    for subparser in (
        subparsers.add_parser("admit", help="Build static admission receipt"),
        subparsers.add_parser("run", help="Run one bounded section subtask row"),
    ):
        subparser.add_argument("--manifest", required=True)
        subparser.add_argument("--surface-id", default="phase4_fast_surface")
        subparser.add_argument("--target-repo", default=str(ROOT))
        subparser.add_argument("--section-heading", required=True)
        subparser.add_argument("--benchmark-mode", default="")
        subparser.add_argument("--min-section-bullets", type=int, default=2)
        subparser.add_argument("--min-section-links", type=int, default=2)
        subparser.add_argument("--max-source-section-words", type=int, default=300)

    admit = subparsers.choices["admit"]
    admit.add_argument("--output", required=True)

    run = subparsers.choices["run"]
    run.add_argument("--model", required=True)
    run.add_argument("--run-dir-override", required=True)
    run.add_argument("--admission-receipt", required=True)
    run.add_argument("--phase-timeout-seconds", type=int, default=600)
    run.add_argument("--copilot-agent-mode", choices=["agent-flag", "prompt-mention-only"], default="prompt-mention-only")

    return parser.parse_args()


def utc_now() -> str:
    return dt.datetime.now(tz=dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def rel_or_abs(path: Path, root: Path = ROOT) -> str:
    resolved = path.resolve()
    try:
        return str(resolved.relative_to(root.resolve()))
    except ValueError:
        return str(resolved)


def manifest_artifact_path(manifest: dict[str, Any], surface_id: str, artifact_name: str) -> Path:
    surface = (manifest.get("surfaces") or {}).get(surface_id)
    if not isinstance(surface, list):
        raise SystemExit(f"surface not found in manifest: {surface_id}")
    repo_root = resolve_manifest_repo_root(manifest)
    for artifact in surface:
        if artifact.get("artifact_name") != artifact_name:
            continue
        source_path = Path(str(artifact.get("source_path") or ""))
        if not source_path.is_absolute():
            source_path = repo_root / source_path
        if not source_path.exists():
            raise SystemExit(f"manifest artifact missing on disk: {source_path}")
        return source_path.resolve()
    raise SystemExit(f"artifact {artifact_name!r} not found in surface {surface_id!r}")


def heading_pattern(heading: str) -> re.Pattern[str]:
    escaped = re.escape(heading.strip())
    return re.compile(rf"(?m)^{escaped}\s*$")


def section_bounds(text: str, heading: str) -> tuple[int, int, int]:
    match = heading_pattern(heading).search(text)
    if not match:
        raise ValueError(f"section heading not found: {heading}")
    next_heading = re.search(r"(?m)^#{1,2}\s+", text[match.end() :])
    end = match.end() + next_heading.start() if next_heading else len(text)
    return match.start(), match.end(), end


def section_text(text: str, heading: str) -> str:
    start, _heading_end, end = section_bounds(text, heading)
    return text[start:end]


def section_metrics(text: str, heading: str) -> dict[str, Any]:
    try:
        section = section_text(text, heading)
    except ValueError as exc:
        return {
            "heading": heading,
            "present": False,
            "error": str(exc),
            "word_count": None,
            "bullet_count": None,
            "link_count": None,
        }
    return {
        "heading": heading,
        "present": True,
        "sha256": hashlib_text(section),
        "word_count": len(section.split()),
        "bullet_count": sum(1 for line in section.splitlines() if line.startswith("- ")),
        "link_count": len(re.findall(r"\[[^\]]+\]\([^)]+\)", section)),
        "placeholder_present": PLACEHOLDER in section,
        "todo_present": "TODO" in section,
        "html_comment_present": "<!--" in section,
    }


def hashlib_text(text: str) -> str:
    import hashlib

    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def validate_curated(
    *,
    target_repo: Path,
    start: str,
    end: str,
    curated: Path,
    working_set: Path,
    benchmark_mode: str,
) -> tuple[int, str]:
    cmd = [
        "python3",
        "tools/validate_phase3_curated.py",
        start,
        end,
        str(curated.relative_to(target_repo) if curated.is_relative_to(target_repo) else curated),
        "--working-set",
        str(working_set.relative_to(target_repo) if working_set.is_relative_to(target_repo) else working_set),
    ]
    if benchmark_mode:
        cmd.extend(["--benchmark-mode", benchmark_mode])
    completed = subprocess.run(cmd, cwd=target_repo, text=True, capture_output=True, check=False)
    return completed.returncode, completed.stdout + completed.stderr


def validate_section_output(path: Path, heading: str, min_bullets: int, min_links: int) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8", errors="ignore")
    metrics = section_metrics(text, heading)
    checks = {
        "section_present": metrics.get("present") is True,
        "placeholder_removed": metrics.get("placeholder_present") is False,
        "todo_absent": metrics.get("todo_present") is False,
        "html_comment_absent": metrics.get("html_comment_present") is False,
        "min_section_bullets": (metrics.get("bullet_count") or 0) >= min_bullets,
        "min_section_links": (metrics.get("link_count") or 0) >= min_links,
    }
    return {
        "metrics": metrics,
        "checks": checks,
        "passed": all(checks.values()),
        "blockers": [key for key, value in checks.items() if not value],
    }


def build_static_admission(args: argparse.Namespace, manifest: dict[str, Any]) -> dict[str, Any]:
    target_repo = Path(args.target_repo).expanduser().resolve()
    start = str(manifest["start"])
    end = str(manifest["end"])
    curated = manifest_artifact_path(manifest, args.surface_id, "phase3_curated")
    working_set = manifest_artifact_path(manifest, args.surface_id, "phase3_working_set")
    curated_text = curated.read_text(encoding="utf-8", errors="ignore")
    metrics = section_metrics(curated_text, args.section_heading)
    validate_rc, validate_output = validate_curated(
        target_repo=target_repo,
        start=start,
        end=end,
        curated=curated,
        working_set=working_set,
        benchmark_mode=args.benchmark_mode,
    )
    checks = {
        "source_curated_exists": curated.is_file(),
        "source_working_set_exists": working_set.is_file(),
        "source_curated_validates": validate_rc == 0,
        "section_present": metrics.get("present") is True,
        "section_word_count_bounded": metrics.get("word_count") is not None
        and int(metrics["word_count"]) <= args.max_source_section_words,
        "section_min_bullets": (metrics.get("bullet_count") or 0) >= args.min_section_bullets,
        "section_min_links": (metrics.get("link_count") or 0) >= args.min_section_links,
    }
    admitted = all(checks.values())
    return {
        "schema_version": "1.0.0",
        "receipt_type": "model_routing_subtask_static_admission",
        "generated_at_utc": utc_now(),
        "admitted": admitted,
        "verdict": "subtask_route_admitted" if admitted else "subtask_route_failed_closed",
        "manifest_path": rel_or_abs(Path(str(manifest["_manifest_path"]))),
        "surface_id": args.surface_id,
        "mode": str(manifest.get("mode") or ""),
        "start": start,
        "end": end,
        "section_heading": args.section_heading,
        "thresholds": {
            "min_section_bullets": args.min_section_bullets,
            "min_section_links": args.min_section_links,
            "max_source_section_words": args.max_source_section_words,
        },
        "checks": checks,
        "blockers": [key for key, value in checks.items() if not value],
        "source_artifacts": {
            "phase3_curated": {
                "path": rel_or_abs(curated),
                "sha256": sha256_file(curated),
            },
            "phase3_working_set": {
                "path": rel_or_abs(working_set),
                "sha256": sha256_file(working_set),
            },
        },
        "section_metrics": metrics,
        "source_validation": {
            "return_code": validate_rc,
            "output": validate_output.strip(),
        },
        "route_boundary": {
            "type": "phase3_section_subtask",
            "expansion_controls": [
                "Prompt edits only the selected markdown section.",
                "Prompt uses retained Phase 3 working set and curated artifact only.",
                "Wrapper validates the full curated artifact and section-specific bullets/links.",
                "Pair receipt rejects request/tool amplification.",
            ],
        },
        "non_claims": [
            "Static admission is not a savings claim.",
            "This route is evidence-only and does not change production behavior.",
        ],
    }


def blank_section(text: str, heading: str) -> str:
    start, heading_end, end = section_bounds(text, heading)
    heading_text = text[start:heading_end].rstrip()
    replacement = (
        f"{heading_text}\n"
        f"<!-- {PLACEHOLDER}: replace this section only. -->\n"
        f"- {PLACEHOLDER}: use the Phase 3 working set to restore this section with concise, sourced bullets.\n"
    )
    return text[:start] + replacement + text[end:]


def write_summary(
    *,
    run_dir: Path,
    run_id: str,
    start: str,
    end: str,
    model: str,
    section_heading: str,
    codes: dict[str, int | None],
    section_validation: dict[str, Any] | None,
    log_file: Path,
) -> None:
    known = [value for value in codes.values() if value is not None]
    overall = next((value for value in known if value != 0), 0 if known and all(value == 0 for value in known) else None)
    if section_validation is not None and not section_validation.get("passed") and overall == 0:
        overall = 2
    final_status = "pass" if overall == 0 else "fail"
    summary = run_dir / "summary.md"
    summary.write_text(
        f"""# Phase 3 Section Subtask Experiment Summary
- Run ID: {run_id}
- Date Range: {start} to {end}
- Model: {model}
- Section Heading: {section_heading}
- Phase Return Code: {codes.get('phase')}
- Signature Scan Return Code: {codes.get('signature_scan')}
- Validation Return Code: {codes.get('validate')}
- Section Validation Passed: {section_validation.get('passed') if section_validation else None}
- Receipt Return Code: {codes.get('receipt')}
- Overall Return Code: {overall}
- Final Status: {final_status}
- Log: {log_file}
""",
        encoding="utf-8",
    )


def run_subtask(args: argparse.Namespace, manifest: dict[str, Any]) -> int:
    print("This legacy route is retired. Use make newsletter-gen with admitted public sources.", file=sys.stderr)
    return 69


def main() -> int:
    args = parse_args()
    manifest = load_manifest(args.manifest)
    if args.command == "admit":
        receipt = build_static_admission(args, manifest)
        output = Path(args.output).expanduser().resolve()
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps({"admitted": receipt["admitted"], "output": str(output)}, sort_keys=True))
        return 0 if receipt["admitted"] else 1
    if args.command == "run":
        return run_subtask(args, manifest)
    raise SystemExit(f"unsupported command: {args.command}")


if __name__ == "__main__":
    raise SystemExit(main())
