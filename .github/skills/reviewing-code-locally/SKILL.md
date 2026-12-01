---
name: reviewing-code-locally
description: Review the exact staged tree with Codex from a public CustomerNewsletter checkout.
---

# Review staged changes

Stage the intended public changes and run `make review` from the repository
root. Use `make review-request` to inspect the packet first. The request
contains the staged diff and staged versions of changed files. Run with the
checkout's standard index and metadata. An explicit Git index or checkout
override stops before rendering or review. Unstaged
content and an automatic fallback to a previous commit are excluded.

The committed runner uses a Codex CLI on PATH within a temporary working
directory, with a read-only shell policy and restricted integrations. Use a
signed-in Codex home without global instructions. The README shows the standard
sign-in setup for a separate Codex home. The request contains the selected
packet. Review data remains subject to the operator's Codex account. Review only material intended for
public release.

A valid response names the staged tree and returns PASS or REQUEST CHANGES.
A changed index, empty diff, binary or unsupported content, CLI failure, or
unbound response stops without a passing verdict.
