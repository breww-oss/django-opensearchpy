<!-- breww-fork-header:start -->
<!-- Modified by Breww, 2026. -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/breww-oss/django-opensearchpy/main/.github/assets/logo-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/breww-oss/django-opensearchpy/main/.github/assets/logo-light.svg">
    <img alt="django-opensearchpy by Breww" src="https://raw.githubusercontent.com/breww-oss/django-opensearchpy/main/.github/assets/logo-light.svg" width="340">
  </picture>
</p>

# django-opensearchpy

[![Tests](https://github.com/breww-oss/django-opensearchpy/actions/workflows/test.yml/badge.svg)](https://github.com/breww-oss/django-opensearchpy/actions/workflows/test.yml)
[![PyPI](https://img.shields.io/pypi/v/django-opensearchpy.svg)](https://pypi.org/project/django-opensearchpy/)
[![Python versions](https://img.shields.io/pypi/pyversions/django-opensearchpy.svg)](https://pypi.org/project/django-opensearchpy/)
[![Django versions](https://img.shields.io/pypi/frameworkversions/django/django-opensearchpy.svg)](https://pypi.org/project/django-opensearchpy/)
[![Licence](https://img.shields.io/pypi/l/django-opensearchpy.svg)](https://github.com/breww-oss/django-opensearchpy/blob/main/LICENSE)

**A [Breww](https://breww.com) fork of [django-es/django-elasticsearch-dsl](https://github.com/django-es/django-elasticsearch-dsl), ported to [OpenSearch](https://opensearch.org) and [opensearch-py](https://github.com/opensearch-project/opensearch-py).**
Maintained and used in production at [Breww](https://breww.com).

Breww is modern brewery management software - one system covering production,
stock, sales, deliveries and duty for hundreds of breweries worldwide. We depend
on open source throughout, and we maintain the packages we depend on.

**Why we forked it** - Breww moved its search from Elasticsearch to OpenSearch.
elasticsearch-py checks which product it is connected to and refuses OpenSearch,
so this package targets opensearch-py instead. It also carries several generic
signal-processor fixes that make it safe for production use. An OpenSearch port
doesn't belong in an Elasticsearch package, so this is a separate project; the
generic fixes are ones we would like to offer upstream.

**Using it** - `pip install django-opensearchpy`, then `import django_opensearchpy`. The import path
changed, so this is not a drop-in replacement for `django_elasticsearch_dsl` despite the version number.

**Issues, ideas and pull requests are welcome here.** Problems with our changes
belong in this repo; if you can still reproduce it against upstream, upstream is
the better home. We upstream what we can.

Breww maintains more open source at [github.com/breww-oss](https://github.com/breww-oss).

Currently based on upstream 9.0 (`49cea31`), taken on 2026-12-21. Licence: Apache-2.0, unchanged.
Our versions continue upstream's line, picking up from 9.0.
<!-- breww-fork-header:end -->

## What changed from upstream

The port:

- Runs on [opensearch-py](https://github.com/opensearch-project/opensearch-py) 3.x against OpenSearch 3.x, in place of elasticsearch-py.
- The settings are named `OPENSEARCH_DSL*` (`OPENSEARCH_DSL`, `OPENSEARCH_DSL_AUTOSYNC`, `OPENSEARCH_DSL_AUTO_REFRESH`,
  `OPENSEARCH_DSL_INDEX_SETTINGS`, `OPENSEARCH_DSL_PARALLEL`, `OPENSEARCH_DSL_SIGNAL_PROCESSOR`).
- The management command is `opensearch_index`, with upstream's `search_index` flags plus `--no-catch-up`.

Fixes to the signal processors:

1. **Only indexed models queue tasks.** A save queues the update task only for a model a document indexes, and the
   related task only for a model a document lists in `related_models`. Upstream queued both for every save of every model.
2. **Tasks are sent once the transaction commits.** Upstream sent them straight away, so a worker could read the row
   before the commit and index stale data.
3. **Deletes work.** Upstream's delete task referred to an undefined name, and its pre-delete handler wrote the
   related documents back with the deleted row still in them. Related rows are now found before the delete and
   reindexed after the commit, and the instance's own documents are deleted by a task sent after the commit (the fix
   proposed upstream in [#473](https://github.com/django-es/django-elasticsearch-dsl/pull/473)).
4. **Deleting a document that is already gone succeeds**, rather than raising on the 404.
5. **`Django.select_related`** loads a document's relations in the same query when either processor reads a saved
   row back, and a row deleted before the task ran is skipped.
6. **Bulk reindexing.** `queue_bulk_reindex(model, pks)` reindexes rows changed by writes that send no `post_save`
   (`QuerySet.update()`, `bulk_update()`), in chunks, through `bulk_registry_update_task`. Related documents reindex
   the same way.
7. **`OPENSEARCH_DSL_CELERY_QUEUE`** names the Celery queue the processor's tasks go to.
8. **Both processors keep the index in line with the database.** The real-time processor also waits for the commit
   now, so a rolled-back save or delete never reaches the index. Every path reads the row back and indexes it only if
   the document's `get_queryset()` returns it and `should_index_object()` accepts it; otherwise it deletes the row's
   document, so a soft-deleted row leaves the index. Upstream's celery tasks skipped such rows and left them searchable.
   Rows are read from the database they were written to. Saves in a Django `TestCase` need
   `captureOnCommitCallbacks(execute=True)` to reach the index, and a failure after the commit is logged rather than
   raised, so it can't stop the transaction's other `on_commit()` hooks.
9. **Proxy models and multi-table children** update the documents of their concrete and parent models.
10. **`queue_bulk_reindex()` reindexes the documents that embed the rows** through `related_models`, and a proxy's
    or child's rows through its concrete model's documents. Celery deletes honour `auto_refresh`, and the related
    paths honour `ignore_signals`. Upgrading from 9.x, deploy the workers before the code that queues tasks.

Fixes to the `opensearch_index` command:

1. **A plain `--rebuild` of an index behind an alias recreates it.** Upstream deleted it and created nothing, so the
   next write auto-created it with a guessed mapping.
2. **`--rebuild --use-alias` catches up** with writes made while the new indices were populated, reading rows back a
   batch at a time and keeping documents live writes add meanwhile, and no longer leaves the process's indices
   renamed, which made a second rebuild delete the live alias. `--rebuild --models` repopulates every document on
   the indices it rebuilds.
3. **`--populate` refreshes each index once**, at the end, rather than after every bulk chunk, and `--models`
   matches app labels in any case.
4. **The indexing queryset can use `prefetch_related`**, which crashed on Django 5.0+.

Other fixes:

1. **`Document.search()` works for a document with no Django model.**
2. **`OPENSEARCH_DSL_INDEX_SETTINGS` acts as defaults**: settings a document's index declares win.
3. **Documents declaring the same index name share one index**, so it is created with all their mappings,
   settings, aliases and analysis. Conflicting settings raise `ImproperlyConfigured`.
4. **`get_id_field()`** lets `to_queryset()` match hits back to rows for a document that overrides `generate_id()`.
5. **`post_index` receivers get the actions that were sent**, not a spent generator, a batch at a time.
6. **`ListField`** reads its value once and honours the value to ignore.

It also adds `registry.get_related_documents(instance)`, a public name for upstream's `_get_related_doc`, and renames
`DjangoElasticsearchDslError`, `ESTestCase` and `is_es_online` to `DjangoOpenSearchError`, `OpenSearchTestCase` and
`is_opensearch_online`, keeping the old names as aliases. It requires Django 5.2 or later and Python 3.12 or later,
and no longer depends on `six`.

# Django OpenSearch DSL

Django OpenSearch DSL is a package that allows indexing of django models in OpenSearch.
It is built as a thin wrapper around [opensearch-py](https://github.com/opensearch-project/opensearch-py)
so you can use all the features developed by the opensearch-py team.

The documentation is in [docs/source](docs/source).

## Features

- Based on [opensearch-py](https://github.com/opensearch-project/opensearch-py) so you can make queries with its `Search` class.
- Django signal receivers on save and delete for keeping OpenSearch in sync, in the request or through Celery.
- Management commands for creating, deleting, rebuilding and populating indices.
- OpenSearch auto mapping from django models fields.
- Complex field type support (ObjectField, NestedField).
- Index fast using `parallel` indexing.
- Requirements
  - Django 5.2 or later
  - Python 3.12 or later
  - opensearch-py >= 3.2, < 4
