#!/usr/bin/env python3
"""Deterministic controls for public generation and exact staged review."""

from pathlib import Path
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

SOURCE = Path(__file__).resolve().parents[1]
PUBLISHED = "output/2026-02_february_newsletter.md"
VALIDATOR = ".github/skills/newsletter-validation/scripts/validate_newsletter.sh"
REVIEW = ".github/skills/reviewing-code-locally/scripts/local_review.sh"

FAKE = """#!/usr/bin/env python3
import json
import os
from pathlib import Path
import re
import sys

prompt = sys.stdin.read()
Path(__CAPTURE__).write_text(prompt)
user_home = Path(os.environ["HOME"]).resolve()
if (Path.cwd().parent != user_home.parent or list(Path.cwd().iterdir())
        or (user_home / ".codex").exists() or (user_home / ".agents").exists()):
    raise SystemExit("Expected neutral working and user home directories")
if Path(os.environ["CODEX_HOME"]) != Path(__CLEAN_HOME__).resolve():
    raise SystemExit("Unexpected Codex instruction directory")
tree = re.search(r"Staged tree ([a-f0-9]+)", prompt)
message = ("PASS " + tree.group(1) + "\\nApplied staged-only review."
           if tree else Path(__DRAFT__).read_text().strip())
if Path(__TOOL_SENTINEL__).exists():
    print(json.dumps({"type":"item.completed","item":{"type":"command_execution"}}))
Path(sys.argv[sys.argv.index("--output-last-message") + 1]).write_text(message)
print(json.dumps({"type":"item.completed","item":{"type":"agent_message","text":message}}))
print(json.dumps({"type":"turn.completed"}))
"""


def command(args, root, env, status=0):
    run = subprocess.run(args, cwd=root, env=env, capture_output=True, text=True)
    if run.returncode != status:
        raise AssertionError((args, status, run.returncode, run.stdout, run.stderr))
    return run


def run():
    with tempfile.TemporaryDirectory(prefix="public-newsletter-test-") as scratch:
        top = Path(scratch)
        repo, bin_dir = top / "target", top / "bin"
        repo.mkdir()
        bin_dir.mkdir()
        for name in ("Makefile", "tools/codex_workflow.py", "tools/render_product_run_prompt.sh",
                     "tools/run_newsletter.sh", "tools/run_newsletter_orchestrated.sh",
                     "tools/run_build.sh", "tools/run_editorial_intel.sh",
                     "tools/analyze-newsletters.sh", PUBLISHED, VALIDATOR, REVIEW):
            target = repo / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(SOURCE / name, target)
        env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        clean_home = top / "codex-home"
        clean_home.mkdir()
        env.update(PATH=f"{bin_dir}:{env['PATH']}", PYTHONIOENCODING="utf-8",
                   GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                   CODEX_HOME=str(clean_home))
        fake = bin_dir / "codex"
        capture = top / "observed.txt"
        fake_draft = top / "configured draft.md"
        shutil.copy2(repo / PUBLISHED, fake_draft)
        tool_sentinel = top / "tool-attempt"
        fake.write_text(FAKE.replace("__CAPTURE__", repr(str(capture)))
                        .replace("__DRAFT__", repr(str(fake_draft)))
                        .replace("__CLEAN_HOME__", repr(str(clean_home)))
                        .replace("__TOOL_SENTINEL__", repr(str(tool_sentinel))))
        fake.chmod(0o755)
        copilot_marker = top / "copilot-invoked"
        copilot = bin_dir / "copilot"
        copilot.write_text(f"#!/usr/bin/env python3\nfrom pathlib import Path\n"
                           f"Path({str(copilot_marker)!r}).touch()\nraise SystemExit(97)\n")
        copilot.chmod(0o755)
        command(["git", "init", "-q"], repo, env)
        command(["git", "add", "."], repo, env)
        command(["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                 "commit", "-qm", "fixture"], repo, env)

        sources = top / "source list.json"
        draft = top / "new edition.md"
        urls = sorted(set(re.findall(r"\]\((https://[^)\s]+)\)", (repo / PUBLISHED).read_text())))
        sources.write_text(json.dumps([{"title":"Fixture","date":"2026-02-13","url":url,
                                        "evidence":"Synthetic source fact."} for url in urls]))
        args = ["START=2026-02-01", "END=2026-02-13", f"SOURCES={sources}", f"OUTPUT={draft}"]
        packet = command(["make", "-s", "newsletter-request", *args], repo, env).stdout
        assert "Admitted evidence JSON" in packet and not draft.exists() and not capture.exists()
        command(["make", "-s", "newsletter-render-prompt", "MODE=benchmark",
                 "START=2025-12-05", "END=2026-02-13"], repo, env)
        assert not capture.exists()
        for target in ("newsletter-proof-run", "newsletter-orchestrated",
                       "newsletter-orchestrated-proof", "stage16-fast",
                       "build-all", "editorial-mine", "editorial-all"):
            retired = command(["make", "-s", target], repo, env, 2)
            hint = "make editorial-analyze" if target.startswith("editorial-") else "make newsletter-gen"
            assert hint in retired.stderr, (target, retired.stderr)
        retired = command(["bash", "tools/run_newsletter_orchestrated.sh",
                           "2026-02-01", "2026-02-13"], repo, env, 69)
        assert "make newsletter-gen" in retired.stderr
        assert not capture.exists() and not copilot_marker.exists()
        archive = repo / "archive" / "2024"
        archive.mkdir(parents=True)
        (archive / "No Labels.md").write_text("Plain text without feature labels.\n")
        (archive / "With Labels.md").write_text("# A Header\n\nCopilot feature (GA)\n")
        editorial = command(["make", "-s", "editorial-analyze"], repo, env)
        assert not editorial.stderr and not capture.exists() and not copilot_marker.exists()
        analysis = (repo / "runs/editorial-intelligence/phase-a/analysis.md").read_text()
        assert "| Signal | Total Mentions Across 2 Newsletters |" in analysis
        assert "| (GA) labels | 1 |" in analysis and "| (PREVIEW) labels | 0 |" in analysis
        for name in ("structural", "heuristic"):
            script = repo / "tools" / f"score-{name}.sh"
            script.write_text(f'#!/usr/bin/env bash\nmkdir -p "$1/scores"\nprintf "%s\\n" scored > "$1/scores/{name}"\n')
        command(["make", "-s", "build-score"], repo, env)
        command(["bash", "tools/run_build.sh", "score"], repo, env)
        status_files = list((repo / "runs").glob("*/STATUS.md"))
        assert len(status_files) == 2
        for status_file in status_files:
            assert "structural=PASS heuristic=PASS" in status_file.read_text()
            assert (status_file.parent / "scores" / "structural").is_file()
            assert (status_file.parent / "scores" / "heuristic").is_file()
        assert not capture.exists() and not copilot_marker.exists()

        empty = command(["make", "-s", "review"], repo, env, 2)
        assert "Nothing staged" in empty.stderr and not capture.exists()
        inside = command(["make", "-s", "newsletter-gen", *args[:-1], "OUTPUT=inside.md"], repo, env, 2)
        assert "outside the checkout" in inside.stderr and not capture.exists()
        alias = top / "target alias"
        alias.symlink_to(repo, target_is_directory=True)
        alias_output = f"OUTPUT={alias / 'inside.md'}"
        alias_case = command(["make", "-s", "newsletter-gen", *args[:-1], alias_output],
                             repo, env, 2)
        assert "outside the checkout" in alias_case.stderr and not capture.exists()
        case_alias = repo.with_name(repo.name.upper())
        if case_alias.is_dir():
            case_aliased = command(["make", "-s", "newsletter-gen", *args[:-1],
                                    f"OUTPUT={case_alias / 'inside.md'}"], repo, env, 2)
            assert "outside the checkout" in case_aliased.stderr and not capture.exists()
        bad_sources = top / "bad sources.json"
        bad_sources.write_text(json.dumps([{"title": "Fixture", "date": "2026-02-13",
                                          "url": "https://127.0.0.1/test", "evidence": "Fact."}]))
        rejected = command(["make", "-s", "newsletter-gen", *args[:2], f"SOURCES={bad_sources}",
                            args[-1]], repo, env, 2)
        assert "public HTTPS" in rejected.stderr and not capture.exists() and not draft.exists()
        instruction = clean_home / "AGENTS.md"
        instruction.write_text("SYNTHETIC_GLOBAL_INSTRUCTIONS_CANARY")
        held = command(["make", "-s", "newsletter-gen", *args], repo, env, 2)
        assert "without global instructions" in held.stderr and not capture.exists() and not draft.exists()
        instruction.unlink()
        valid_body = fake_draft.read_text()
        for unapproved in ("https://example.invalid/outside", "../outside"):
            fake_draft.write_text(valid_body + f"\n[Unapproved]({unapproved})\n")
            rejected = command(["make", "-s", "newsletter-gen", *args], repo, env, 2)
            assert "links outside" in rejected.stderr and not draft.exists(), rejected.stderr
        for unapproved in ("[Outside][ref]\n\n[ref]: https://example.invalid/bare",
                           "<https://example.invalid/auto>",
                           "<a href='https://example.invalid/html'>Outside</a>",
                           "https://example.invalid/bare", "www.example.invalid",
                           "[Outside]: ../somewhere",
                           "&#60;https://example.invalid/escaped&#62;"):
            fake_draft.write_text(valid_body + f"\n{unapproved}\n")
            rejected = command(["make", "-s", "newsletter-gen", *args], repo, env, 2)
            assert "Use plain Markdown inline links" in rejected.stderr and not draft.exists()
        fake_draft.write_text(valid_body)
        command(["make", "-s", "newsletter-gen", *args], repo, env)
        original = draft.read_bytes()
        assert original and capture.exists()
        capture.unlink()
        already = command(["make", "-s", "newsletter-gen", *args], repo, env, 2)
        assert "new Markdown" in already.stderr and draft.read_bytes() == original and not capture.exists()

        sample = repo / "example.md"
        sample.write_text("staged worker example\n")
        command(["git", "add", "example.md"], repo, env)
        sample.write_text("unstaged sentinel never sent\n")
        (repo / "untracked.md").write_text("untracked sentinel never sent\n")
        override = clean_home / "AGENTS.override.md"
        override.write_text("SYNTHETIC_OVERRIDE_INSTRUCTIONS_CANARY")
        stopped = command(["make", "-s", "review"], repo, env, 2)
        assert "without global instructions" in stopped.stderr and not capture.exists()
        override.unlink()
        other = top / "alternate"
        other.mkdir()
        command(["git", "init", "-q"], other, env)
        alternate_index = {**env, "GIT_INDEX_FILE": str(top / "alternate.index")}
        command(["git", "read-tree", "HEAD"], repo, alternate_index)
        sample.write_text("alternate staged version\n")
        command(["git", "add", "example.md"], repo, alternate_index)
        assert command(["git", "show", ":example.md"], repo, alternate_index).stdout == "alternate staged version\n"
        sample.write_text("unstaged sentinel never sent\n")
        for selector in (alternate_index, {**env, "GIT_INDEX_FILE": str(repo / ".git" / "index")},
                         {**env, "GIT_DIR": str(other / ".git"), "GIT_WORK_TREE": str(other)}):
            for target in ("review-request", "review"):
                rejected = command(["make", "-s", target], repo, selector, 2)
                assert "Unset Git selectors" in rejected.stderr
                assert not rejected.stdout and not capture.exists()
        rendered = command(["make", "-s", "review-request"], repo, env).stdout
        assert "staged worker example" in rendered and "alternate staged version" not in rendered
        assert not capture.exists()
        command(["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                 "commit", "-qm", "alternate", "--allow-empty"], other, env)
        missing_loader = command(["bash", str(repo / REVIEW)], other, env, 128)
        assert "fatal:" in missing_loader.stderr and not capture.exists()
        verdict = command(["make", "-s", "review"], repo, env).stdout
        assert verdict.startswith("PASS ")
        observed = capture.read_text()
        assert "staged worker example" in observed and "Staged file" in observed
        assert "unstaged sentinel" not in observed and "untracked sentinel" not in observed
        assert "unstaged sentinel" in sample.read_text()
        tool_sentinel.touch()
        adverse = command(["make", "-s", "review"], repo, env, 2)
        assert "beyond the submitted text" in adverse.stderr
    print("PASS: public Codex authoring, output guards, staged review and legacy rendering")


if __name__ == "__main__":
    run()
