# Breww fork record

## Upstream

- Repository: https://github.com/django-es/django-elasticsearch-dsl
- Licence at fork time: Apache-2.0, per the `LICENSE` file (the evidence conflicts; see [Licence](#licence))
- Forked-at SHA: `49cea31ca1e6c19eda868c4026f505bbdeffe9f7` ("Bumping version 9.0")
- Upstream release: 9.0. Upstream has no git tag for it; the PyPI upload of `django-elasticsearch-dsl` 9.0 is dated 2025-07-23 and matches this commit.
- Fork date: 2026-12-21
- Upstream registry and package name: `PyPI: django-elasticsearch-dsl`

## Why we forked

Breww is moving its search from Elasticsearch to OpenSearch. elasticsearch-py checks which product it is connected to and refuses OpenSearch, so the package has to move to opensearch-py. We also carry several generic signal-processor fixes that make it safe for production use.

It was not proposed upstream. Upstream has been quiet since July 2025, and an OpenSearch port doesn't belong in an Elasticsearch package. The generic fixes are candidates to offer upstream; the delete fix relates to upstream PR [#473](https://github.com/django-es/django-elasticsearch-dsl/pull/473).

## Licence

- **Verdict:** `PROCEED WITH OBLIGATIONS`. Class: permissive with a NOTICE duty (Apache-2.0).
- The licence audit returned `STOP - EVIDENCE CONFLICT`, because the three sources disagree:
  1. **`LICENSE` file** at `49cea31`: "Apache Software License 2.0 ... Licensed under the Apache License, Version 2.0", Copyright (c) 2016, Sabre. There is no `NOTICE` file upstream.
  2. **PyPI metadata** for `django-elasticsearch-dsl` 9.0: the `license` field says "Apache Software License 2.0", but the classifier says "License :: OSI Approved :: BSD License".
  3. **GitHub's SPDX id**: `NOASSERTION` ("Other").
- **Decision:** treat the package as Apache-2.0, per its `LICENSE` file, and carry Apache-2.0's obligations. Decided by Luke, Breww's CTO, on 2026-12-21.
- **Consumer scope:** web SaaS backend only. Apache-2.0 places no restriction on that scope.
- **Obligations:**
  - Keep `LICENSE` exactly as upstream wrote it.
  - Keep `NOTICE`, which records that Breww modified the work (2026).
  - Put a short `Modified by Breww, 2026.` notice in the header of every file a Breww commit modifies (Apache-2.0 §4(b)).

## Naming

- Distribution name: `django-opensearchpy` (PyPI)
- Import name: `django_opensearchpy`
- Rename depth: **full rename**. The module directory and every internal import changed, so this is not a drop-in replacement for `django_elasticsearch_dsl`; the README says so. It also lets both packages be installed side by side while a project migrates.
- The settings (`ELASTICSEARCH_DSL*` to `OPENSEARCH_DSL*`) and the management command (`search_index` to `opensearch_index`) are renamed by the OpenSearch port, not here.

## Versions

Continues upstream's line. First Breww release is the next minor above upstream's last.

| Our version | Upstream base | Date |
|---|---|---|
| 9.1.0 | 9.0 (`49cea31`) | 2026-12-21 |
| 10.0.0 | 9.0 (`49cea31`) | 2026-12-21: drops Django < 5.2 and Python < 3.12, and changes when and what the signal processors index. Saves in a `TestCase` need `captureOnCommitCallbacks(execute=True)`, and celery workers deploy before the code that queues tasks. |

python-semantic-release writes the version, from conventional commits. It counts from a `v9.0.0` tag on the fork point, `49cea31`, which stands for upstream's 9.0 release (upstream never tagged it). The tag has to be pushed before the first release, or the tool counts from 0.0.0. With it in place, the first `feat` commit releases 9.1.0.

## Test baseline

### As adopted (upstream's runner)

Upstream's runner is tox driving `runtests.py` (Django's test runner). Everything below ran upstream's suite completely unchanged, on Python 3.13.15 with Django 5.2.20 and celery 5.7.0, in a fresh virtualenv created by uv, on 2026-12-21.

**1. `python -m tox -e py313-dj52` with no search server (no `--elasticsearch` flag).**
The suite cannot build a client: without `--elasticsearch`, `runtests.py` passes `basic_auth=(None, None)`, which elasticsearch-py 9 rejects with `TypeError: sequence item 0: expected str instance, NoneType found`. Ran 96: 5 failures, 25 errors, 1 skipped, and `tests.test_integration` failed to import. This is not a usable mode; upstream's CI always passes `--elasticsearch`.

**2. `python -m tox -e py313-dj52 -- --elasticsearch --signal-processor {realtime,celery}`, no server reachable.**
Unit tests only: the integration tests skip themselves ("Elasticsearch is offline").

| Client | Processor | Ran | Passed | Failed | Errors | Skipped |
|---|---|---|---|---|---|---|
| elasticsearch 9.0.5 | realtime | 110 | 87 | 0 | 8 | 15 |
| elasticsearch 9.0.5 | celery | 110 | 87 | 0 | 8 | 15 |
| elasticsearch 9.6.2 (what upstream's range resolves to today) | realtime | 110 | 78 | 8 | 9 | 15 |
| elasticsearch 9.6.2 | celery | 110 | 78 | 8 | 9 | 15 |

- The 8 errors with either client are `tests.test_commands.SearchIndexTestCase`: `test_create_all_indices`, `test_delete_foo_index`, `test_force_delete_all_indices`, `test_force_delete_bar_model_c_index`, `test_populate_all_doc_type`, `test_populate_all_doc_type_refresh`, `test_rebuild_indices`, `test_rebuild_indices_aborted`. Each needs a live server, because `search_index` lists aliases before it does anything.
- The extra failures with elasticsearch 9.6.2 are client drift: `DocType.prepare()` returns `{}` under the newer DSL. In `tests.test_documents.{RealTime,Celery}DocTypeTestCase`, `test_init_prepare_correct`, `test_init_prepare_results`, `test_innerdoc_prepare`, `test_model_instance_iterable_update`, `test_model_instance_update`, `test_prepare`, `test_prepare_ignore_dsl_base_field` and `test_should_index_object_working_perfectly` fail, and `test_custom_generate_id_is_called` errors.
- The 15 skips are the `tests.test_integration.IntegrationTestCase` tests.
- In every run, the DocType tests for the *other* signal processor (31 tests in `RealTimeDocTypeTestCase` or `CeleryDocTypeTestCase`) are skipped as a class in `setUpClass`. Django reports that as one extra skip outside the "Ran" count ("Ran 110 ... skipped=16" above is 15 tests plus that class), so it is left out of these tables.

**3. The same command against a local Elasticsearch 9.0.8 (single node, security off).**

| Client | Processor | Ran | Passed | Failed | Errors | Skipped |
|---|---|---|---|---|---|---|
| elasticsearch 9.0.5 | realtime | 110 | 110 | 0 | 0 | 0 |
| elasticsearch 9.0.5 | celery | 110 | 107 | 0 | 3 | 0 |
| elasticsearch 9.6.2 | realtime | 110 | 89 | 17 | 4 | 0 |
| elasticsearch 9.6.2 | celery | 110 | 89 | 17 | 4 | 0 |

- **Pre-existing failure, celery processor:** `IntegrationTestCase.test_related_docs_are_updated`, `test_m2m_related_docs_are_updated` and `test_related_docs_with_prepare_are_updated` error with `ModuleNotFoundError: No module named 'CarDocument'`. `CelerySignalProcessor.registry_delete_task` calls `import_module()` on a class name and refers to an undefined `bulk_data`. This is the bug upstream PR #473 addresses.
- With elasticsearch 9.6.2, the drift failures above appear, plus 9 `IntegrationTestCase` failures caused by the same empty `prepare()`: `test_custom_document_id`, `test_default_document_id`, `test_doc_to_dict`, `test_filter_queryset`, `test_get_doc_with_many_to_many_relationships`, `test_get_doc_with_relationships`, `test_get_doc_with_reverse_relationships`, `test_queryset_iterator_queries` and `test_to_queryset`.

None of these were fixed during adoption.

### After standardisation

- Command: `uv run pytest --elasticsearch --signal-processor {realtime,celery}` (pytest 9 with pytest-django). `conftest.py` reproduces `runtests.py`'s settings and its flags, so the old invocation carries over one-to-one; `tox.ini`, `runtests.py` and `requirements_test.txt` are gone.
- The migration was config-only. No test file changed.
- Compared test by test with the Django runner (elasticsearch 9.0.5, realtime, no server, run with verbosity 2): the outcomes are **identical**. 87 passed, 8 errors (the same 8 `SearchIndexTestCase` tests, reported by pytest as failures) and 15 skipped.
- The one difference is in the counts, not the outcomes. pytest reports the other processor's DocType class as 31 skipped tests (46 skipped in total), where Django reported it as one skipped `setUpClass`.

### After the OpenSearch port

`uv run pytest --opensearch --signal-processor {realtime,celery}` against a local OpenSearch 3.10.1 (single node, security off), opensearch-py 3.2.0, Python 3.13, Django 5.2, on 2026-12-21:

| Stage | Processor | Passed | Failed | Skipped |
|---|---|---|---|---|
| Port only (`f21f213`) | realtime | 110 | 0 | 31 |
| Port only (`f21f213`) | celery | 107 | 3 | 31 |
| With the fixes | realtime | 125 | 0 | 31 |
| With the fixes | celery | 125 | 0 | 31 |

- The three celery failures after the port are upstream's delete bug above; the delete fix (`12a5af5`) turns them green.
- The 31 skips are the other processor's DocType class, as above. The 15 fork tests added with the fixes account for the rise from 110.
- Without a server, the 8 `SearchIndexTestCase` tests still fail, as in the baseline.

### After the audit fixes

`uv run pytest --opensearch --signal-processor {realtime,celery}` against a local OpenSearch 3.10.1 (single node, security off), opensearch-py 3.2.0, on 2026-12-21:

| Python | Django | Processor | Passed | Failed | Skipped |
|---|---|---|---|---|---|
| 3.14 | 6.1 | realtime | 157 | 0 | 31 |
| 3.14 | 6.1 | celery | 157 | 0 | 31 |
| 3.12 | 5.2 | realtime | 157 | 0 | 31 |
| 3.12 | 5.2 | celery | 157 | 0 | 31 |

- The 32 tests added since the port cover the two audits' fixes: index consistency on both processors (proxies, multi-table children, other databases, rows deleted mid-transaction, failing hooks), the rebuild paths and the catch-up, `get_id_field()`, the registry and shared indices, `ListField` and `post_index`.
- The 31 skips are still the other processor's DocType class.
- Without a server, the 8 `SearchIndexTestCase` tests still fail, as in the baseline.
- CI also runs Python 3.14 with Django 6.0 and Python 3.15 with Django 6.1.

## Our changes

| Commit | What | Upstream this? |
|---|---|---|
| `6842b6f` | docs: add the fork record | No - Breww fork bookkeeping. |
| `cf6e4b4` | build: lint and format with ruff | No - our tooling standard. |
| `fc3179d` | style: format the tree with ruff format | No - reformatting only; it would conflict with upstream's open work. |
| `7c2dee4` | build: move the packaging metadata into pyproject.toml | Possibly - a pyproject.toml build would help upstream too, but it is not worth proposing on its own. |
| `543e529` | test: standardise the suite on pytest | No - our tooling standard. |
| `ef41025` | docs: convert the readme to markdown | No - needed for our header only. |
| `f650f55` | docs: add the Breww fork header to the readme | No - Breww-specific. |
| `eec5b88` | docs: add security, contributing and pull request templates | No - Breww's community files. |
| `00c3970` | build: publish as django-opensearchpy | No - the rename is what makes this a separate package. |
| `45853e8` | build: continue upstream's version line at 9.1.0 | No - our release process. |
| `a8b89cc` | docs: start the changelog at the fork point | No - our changelog. |
| `e83c1e6` | ci: run the tests on github actions | No - our CI. |
| `9497122` | ci: publish to pypi via trusted publishing | No - our release process. |
| `d615b2a` | ci: open an issue when upstream moves ahead | No - fork maintenance. |
| `e11ec8e` | ci: keep dependencies current with renovate | No - fork maintenance. |
| `36ce56b` | docs: record our modifications in NOTICE | No - Apache-2.0 obligations for our modifications. |
| `a03982b` | docs: repair links to files the adoption removed | No - fixes our own adoption changes. |
| `23d5a6c` | feat: run on opensearch-py instead of elasticsearch-py | No - the port is why this is a separate package. |
| `9a75785` | feat: rename the settings to OPENSEARCH_DSL | No - part of the rename. |
| `bd73448` | feat: rename the management command to opensearch_index | No - part of the rename. |
| `f466c82` | ci: run the suite against opensearch 3.x | No - our CI. |
| `f21f213` | docs: describe opensearch rather than elasticsearch | No - part of the port. |
| `679f207` | feat: a setting naming the celery queue the processor uses | Yes - generic; offer as `ELASTICSEARCH_DSL_CELERY_QUEUE`. |
| `24952f1` | fix: send the celery save tasks once the transaction commits | Yes - a correctness bug in upstream's processor. |
| `b832e66` | fix: queue celery save tasks only for models the registry indexes | Yes - generic. |
| `4d7a0ac` | fix: honour a document's select_related in the celery update task | Yes - generic, adds an optional `Django.select_related`. |
| `58e3ab4` | feat: a public registry method listing an instance's related documents | Yes - small and generic. |
| `9162fa5` | feat: a bulk reindex task and a queue_bulk_reindex helper | Yes - candidate; larger, so propose after the fixes. |
| `12a5af5` | fix: process celery deletes after the commit, without writing back the deleted row | Yes - overlaps upstream PR #473; comment there rather than open a second PR. |
| `84f1133` | fix: let celery bulk deletes succeed when the document is already gone | Yes - generic, pairs with the delete fix. |
| `31ac4fe` | fix: let a document without a django model search | Yes - generic. |
| `68d6bcb` | docs: describe the port and list our fixes over upstream | No - our README and fork record. |
| `b2f844b` | ci: open the upstream-watch issue in this repository, not upstream's | No - fork maintenance. |
| `f9e719a` | build: require Django 5.2+ and Python 3.12+, and drop six and mock | Possibly - upstream still claims Django 4.2; dropping six would help them, but the floor is our call. |
| `0fa24a3` | fix: let the indexing queryset use prefetch_related on Django 5.0+ | Yes - generic crash fix. |
| `c05d008` | fix: give post_index receivers the actions that were sent, not a spent generator | Yes - generic. |
| `d26e1b1` | fix: keep a document's index settings, share one index per name, report a missing Django class | Yes - generic; the test registry isolation is ours. |
| `b569b73` | fix: read a ListField once, keeping its value to ignore, and match --models app labels in any case | Yes - small and generic. |
| `db407f5` | feat: keep the index in line with the database on every path | Possibly - it changes the real-time processor's behaviour, so offer it as a discussion first. |
| `4b1c2fd` | fix: make rebuilds safe on aliased and live indices, and refresh once per populate | Yes - generic; the catch-up pass may want discussing. |
| `4528677` | feat: a get_id_field() hook, so to_queryset() works for documents that override generate_id() | Yes - generic. |
| `3ff7bf7` | refactor: name the base exception and test helpers for OpenSearch, keeping the old names as aliases | No - part of the rename; the double-suffix fix in the test case is generic. |
| `ab867bc` | test: restore the settings and document options tests change | Yes - test hygiene. |
| `cb365aa` | docs: repair the quickstart and Sphinx config, and drop the example project and Read the Docs config | No - mostly port damage; upstream may want the example removed, but that is their call. |
| `6e2a78b` | docs: record the audit fixes in the readme and fork record | No - our README and fork record. |
| `2745055` | fix: delete the document of a row deleted while it was being indexed | Yes - generic. |
| `946d68b` | ci: install the locked dependencies, and test Django 6.0 on Python 3.14 | No - our CI. |
| `b725387` | fix: close the gaps a second audit found in the signal processors, rebuilds and shared indices | Yes - mostly generic; the robust hooks and the catch-up want discussing with the earlier processor changes. |
| `34bc39d` | docs: describe the read-back database, robust hooks, testing with on_commit and the deploy order | No - documents our changes. |
| `8bd2554` | docs: record the second audit's fixes in the fork record | No - our fork record. |
| `e410051` | docs: rewrite the documentation and build it with Zensical | No - our docs site; the corrected examples could be offered separately. |
| `913e255` | ci: build the docs on pull requests and publish them from main | No - our CI. |
| `e52bbdc` | docs: record the documentation site in the fork record | No - our fork record. |
| `a549b16` | docs: correct claims the review found too strong | No - our docs site. |
| this commit | fix: look up related documents from the database the row was written to | Yes - generic; upstream's related task reads through the router too. |

## Sync history

Our Breww commits are rebased onto upstream and the default branch is force-updated on every sync - never merged. Expect rewritten history here.

| Date | Synced to | Licence re-check | Test delta |
|---|---|---|---|
