---
name: breww-review
description: Use when the user asks for a "full review", "review the branch", "review my changes", "multi-agent review", an audit of the whole project, or before opening or merging a PR. Spins up parallel specialist reviewers (index consistency, the OpenSearch port, logic, version compatibility, test quality, docs and fork obligations, slop and fork divergence, packaging and CI) over the current changes, then consolidates and triages the findings. django-opensearchpy specific.
---

# django-opensearchpy multi-agent review

**Announce at start:** "I'm using the breww-review skill to run a multi-agent review."

The review is split in two:

1. **The harness**: `breww-workflows:multi-agent-review` (plugin). Scope discipline, capturing the
   diff to a file the agents can read, dispatching them in parallel, and triaging what comes back.
   **Invoke that skill and follow it.**
2. **The lenses**: `.claude/review-lenses.md` (this repo). The eight reviewers, their skip
   conditions, the verification commands, and the full-audit scope. The harness reads it at Step 0.

If the plugin skill is unavailable (the `breww-workflows` plugin isn't enabled), say so rather than
improvising a review.

## Notes

- Review only: the agents are read-only. Apply fixes in the main thread after triage.
- For a quick single-lens pass, dispatch the one relevant lens rather than the full set.
- For a full audit of the project, follow the "Full audit" scope note in the lens file: there is no
  diff, so hand the agents the file list to read in full instead.
