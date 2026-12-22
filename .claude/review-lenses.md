# Review lenses: django-opensearchpy

Read by the `breww-workflows:multi-agent-review` skill, which supplies the harness (scope, diff
capture, dispatch, triage). This file supplies the opinions: which reviewers to run, what each one
hunts for, and how to verify a fix.

The entrypoint is `/breww-review`.

## Verification commands

Run these before dispatching and put the results in every agent prompt (the agents have no shell).
The integration tests need an OpenSearch 3.x server with the security plugin off. Without
`--opensearch` they skip, and the 8 `SearchIndexTestCase` tests fail, as recorded in `FORK.md`.
Point the suite at a throwaway server: it creates and deletes indices.

```bash
OPENSEARCH_URL=<url> uv run pytest -q --opensearch --signal-processor realtime
OPENSEARCH_URL=<url> uv run pytest -q --opensearch --signal-processor celery
uv run ruff check .
uv run ruff format --check .
uv run zizmor .github            # only when .github/ changed
uv run --group docs zensical build --clean --strict  # only when docs/, zensical.toml or a docstring changed
uv build                         # only when packaging changed
```

For changes that lens B or D covers, also run CI's other Django cell. `--no-sync` is required;
without it uv reinstalls the locked Django and silently undoes the pin:

```bash
uv pip install "django~=5.2.0" && OPENSEARCH_URL=<url> uv run --no-sync pytest -q --opensearch
uv sync                                                    # restore the locked Django
```

After fixing findings, re-run both processors and report the counts.

## Scope notes

- Default scope is the branch against `main`, as the harness describes.
- **Full audit.** When asked to review the whole project, every tracked file is in scope, upstream
  code included, so "pre-existing" findings are ordinary findings. Exclude `uv.lock`,
  `CHANGELOG.md` and `HISTORY.rst`. Each finding says whether the code is
  upstream's (unchanged since the fork point `49cea31`) or ours, because a fix to upstream code
  costs a rebase conflict on every sync.

## Sources for the "don't re-flag" list

- `FORK.md`: the full rename (deliberately not a drop-in replacement), the Apache-2.0 licence
  decision, and the test baseline's known failures without a server.
- `CHANGELOG.md` and the version in `pyproject.toml` and `django_opensearchpy/__init__.py` are
  written by python-semantic-release; never flag them as missing a hand edit.
- The tree was reformatted with `ruff format` once at adoption; that churn is accepted.
- `LICENSE` is kept exactly as upstream wrote it, on purpose.

## The lens set

| Lens | Skip when |
|---|---|
| A: Index consistency | no `signals.py`, `registries.py`, `documents.py` or celery task code changed |
| B: OpenSearch port & index lifecycle | no client, mapping, field, search or management command code changed |
| C: Logic & bugs | never |
| D: Django & Python version compatibility | no production code or packaging changed |
| E: Test quality & effectiveness | no test file and no production code path changed |
| F: Docs, public contract & fork obligations | no README, `docs/`, public API, setting, command, `FORK.md` or `NOTICE` change |
| G: Slop, simplification & fork divergence | a one-or-two-line fix |
| H: Packaging, CI & supply chain | nothing under `.github/`, `pyproject.toml`, `uv.lock`, `renovate.json` or `conftest.py` changed |

Every lens must be told: read surrounding and sibling code freely (`django_opensearchpy/` is small,
so read the whole module a change lives in), but judge only what the diff changes: added lines and
removed ones, since a deleted guard is a regression too. Pre-existing code is out of scope, except
in a full audit.

**Agent A: Index consistency.** The package's promise: after a write to the database commits, the
index matches it, and a rolled-back write leaves the index alone. For every changed path, walk:
1. a save, an update and a delete, each committed and each rolled back;
2. a save and a delete of the same row in one transaction, and in two quick transactions;
3. the celery task running after the row is gone, running twice, and running before the commit is
   visible to the worker;
4. related documents: a change to a related model, an m2m add/remove/clear, and a parent deleted
   while its related document updates;
5. bulk paths (`queue_bulk_reindex`, the bulk delete) against the same cases;
6. the realtime and celery processors: do they end in the same index state?

Also check: `transaction.on_commit` used wherever work depends on committed data; nothing
serialises a model instance into a task that should carry a primary key; a missing document on
delete is tolerated without hiding other errors; `ignore_signals`, `auto_refresh` and
`should_index_object` are honoured on every path; the configured celery queue is used for every
task; signals are not connected twice (app reload, tests).

**Agent B: OpenSearch port & index lifecycle.** This is a port from elasticsearch-py to
opensearch-py. Hunt for:
- anything left from Elasticsearch: `elasticsearch`/`elasticsearch_dsl` imports, `ELASTICSEARCH_*`
  settings or names, Elasticsearch-only APIs, parameters or exception classes, and docs or error
  messages that still say Elasticsearch where they mean OpenSearch;
- opensearch-py misuse: `opensearchpy.helpers.bulk`/`parallel_bulk` arguments, `Document`,
  `Index`, `InnerDoc`, `connections` and `Search` API differences, and behaviour that changed in
  opensearch-py 3.x;
- field mappings in `fields.py` that produce a mapping OpenSearch 3.x rejects or silently
  interprets differently, and `prepare()` paths that return the wrong shape;
- the `opensearch_index` command: can `create`, `delete`, `populate` or `rebuild` drop or
  half-build an index that is serving traffic? Are aliases swapped atomically, old indices cleaned
  up, and `--force`/`--parallel`/`--use-alias` combinations safe?
- `search.py`: query construction from caller input, `to_queryset` ordering and missing rows.

Name the opensearch-py or OpenSearch version a finding depends on.

**Agent C: Logic & bugs.** Trace the changed paths end to end: off-by-ones, missing branches,
None/empty cases, wrong early returns, exceptions swallowed or mis-classified, mutable default
arguments and class-level state shared between documents, registry state that depends on import
order, non-idempotent retries and partial-failure states. For a change to shared code
(`documents.py`, `registries.py`, `signals.py`), verify it is correct for every caller, not just
the one that motivated it.

**Agent D: Django & Python version compatibility.** `pyproject.toml` claims Python 3.10-3.15 and
the Django versions in its classifiers. CI runs Python 3.15 with Django 6.1 and Python 3.13 with
Django 5.2 only. Flag:
- private or deprecated Django APIs, and APIs removed or changed anywhere in the claimed range;
- syntax or stdlib use outside the claimed Python range;
- Python 2 leftovers (`six`, `mock` over `unittest.mock`, `__future__`, `object` base classes)
  that cost a dependency;
- claims in the classifiers or `requires-python` that CI never exercises.

Name the version where the behaviour differs.

**Agent E: Test quality & effectiveness.** Would each new or changed test fail if the behaviour it
names broke? Hunt for:
- tests that mock the client or the signal processor so heavily that they assert the call graph,
  not what ends up in the index;
- integration tests that skip without a server in a way that would also hide a real failure, and
  class-level skips (the other processor's DocType class) that hide more than they should;
- assertions inside a `pytest.raises` block, assertions on construction, and smoke tests with no
  content check;
- indices, documents, settings, signal connections or registry entries left behind between tests;
- tests that pass only because of test order;
- tests of private helpers where the public path (save a model, run the command) would cover it.

Test style: the suite is upstream's unittest-style classes run under pytest; new fork tests should
match their neighbours rather than restyle them. Coverage gaps: for each changed branch, name the
plausible mistake a missing test would catch, at most two per review, and prefer a case in an
existing test.

**Agent F: Docs, public contract & fork obligations.** README.md and `docs/**/*.md` make
specific claims. For every change, is each affected claim still true? Covers settings
(`OPENSEARCH_DSL*`), command flags, document and field options, signal processors and the celery
queue setting. Also flag:
- a new public setting, command option, document option or helper with no docs entry;
- a change to public behaviour or signatures without a `BREAKING CHANGE:` footer;
- a Breww-modified file without the `Modified by Breww, 2026.` header that Apache-2.0 §4(b)
  requires, a `NOTICE` that no longer describes our modifications, and any edit to `LICENSE`;
- `FORK.md`'s "Our changes" table missing a commit, or its "Upstream this?" column wrong.

**Agent G: Slop, simplification & fork divergence.** At most 2 simplification recommendations,
plus uncapped outright slop; "nothing found" is a valid result. Hunt for:
- speculative parameters or abstractions with a single use;
- defensive handling of states that can't occur;
- scratch files in the diff;
- comments that narrate the task or the debugging instead of explaining why.

Fork divergence: our commits are rebased onto upstream on every sync, so each change to upstream
code is a future conflict. Flag reformatting, renames or restructuring of upstream code that the
change doesn't need. Prefer fixes that touch the fewest upstream lines.

House style comes from `pyproject.toml` and the existing code: ruff with 120-character lines,
comments a single line stating why. Flag divergences with a concrete sibling reference
(`file:line`). Never recommend a change solely for consistency or line count.

**Agent H: Packaging, CI & supply chain.** Hunt for:
- the wheel or sdist missing a module, template or data file the package needs, or shipping
  tests and scratch files it shouldn't;
- dependency ranges that don't match what is imported or what the classifiers claim, and
  runtime dependencies that are only needed for tests;
- python-semantic-release config, tags and the publish workflow disagreeing about the branch,
  version source or build steps;
- workflows that `zizmor` would flag: unpinned actions, broad `permissions`, untrusted input in
  `run:`, credentials persisted on checkout, `pull_request_target`;
- `renovate.json` and the upstream-watch workflow doing what `FORK.md` says they do.
