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
- The management command is `opensearch_index`, with the same flags as upstream's `search_index`.

Fixes, mostly to the Celery signal processor:

1. **Only indexed models queue tasks.** A save queues the update task only for a model a document indexes, and the
   related task only for a model a document lists in `related_models`. Upstream queued both for every save of every model.
2. **Tasks are sent once the transaction commits.** Upstream sent them straight away, so a worker could read the row
   before the commit and index stale data.
3. **Deletes work.** Upstream's delete task referred to an undefined name, and its pre-delete handler wrote the
   related documents back with the deleted row still in them. Related rows are now found before the delete and
   reindexed after the commit, and the instance's own documents are deleted by a task sent after the commit (the fix
   proposed upstream in [#473](https://github.com/django-es/django-elasticsearch-dsl/pull/473)).
4. **Deleting a document that is already gone succeeds**, rather than raising on the 404.
5. **Update tasks honour `Django.select_related`**, loading a document's relations in the same query as its row, and
   skip a row deleted before the task ran.
6. **Bulk reindexing.** `queue_bulk_reindex(model, pks)` reindexes rows changed by writes that send no `post_save`
   (`QuerySet.update()`, `bulk_update()`), in chunks, through `bulk_registry_update_task`. Related documents reindex
   the same way.
7. **`Document.search()` works for a document with no Django model.**
8. **`OPENSEARCH_DSL_CELERY_QUEUE`** names the Celery queue the processor's tasks go to.

It also adds `registry.get_related_documents(instance)`, a public name for upstream's `_get_related_doc`.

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
  - Django >= 4.2
  - Python 3.10 or later
  - opensearch-py >= 3.2, < 4
