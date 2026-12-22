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

## Quickstart

```sh
pip install django-opensearchpy
```

Add `"django_opensearchpy"` to `INSTALLED_APPS` and point it at your server:

```python
OPENSEARCH_DSL = {"default": {"hosts": "http://localhost:9200"}}
```

Describe what to index in your app's `documents.py`:

```python
from django_opensearchpy import Document
from django_opensearchpy.registries import registry

from .models import Car


@registry.register_document
class CarDocument(Document):
    class Index:
        name = "cars"

    class Django:
        model = Car
        fields = ["name", "color", "description"]
```

Create and fill the index with `python manage.py opensearch_index --rebuild --models cars`, then search it:

```python
CarDocument.search().query("match", description="beautiful")
```

`--rebuild` deletes the index first. For one that is already in use, see
[Rebuild a live index](https://breww-oss.github.io/django-opensearchpy/guides/indices/#rebuild-a-live-index).

Saves and deletes now update the index when their transaction commits.

## Documentation

**[breww-oss.github.io/django-opensearchpy](https://breww-oss.github.io/django-opensearchpy/)**

- [Quickstart](https://breww-oss.github.io/django-opensearchpy/quickstart/)
- [Keeping the index in sync](https://breww-oss.github.io/django-opensearchpy/guides/syncing/), in the request or through Celery
- [Managing indices](https://breww-oss.github.io/django-opensearchpy/guides/indices/), including rebuilding a live one
- [Settings](https://breww-oss.github.io/django-opensearchpy/reference/settings/)
- [Migrating from django-elasticsearch-dsl](https://breww-oss.github.io/django-opensearchpy/migrating/)
- [Upgrading from 9.x to 10](https://breww-oss.github.io/django-opensearchpy/upgrading/)

## What changed from upstream

- It runs on opensearch-py 3.x, and the settings and management command are renamed to match.
- Index updates wait for the transaction to commit, so a rolled-back write never reaches the index.
- Rows that no longer qualify for the index are removed from it.
- Deletes and bulk reindexing work through Celery.
- Rebuilding behind an alias catches up with writes made during the rebuild.

[The full list](https://breww-oss.github.io/django-opensearchpy/upstream-changes/) has the detail.

## Requirements

Python 3.12 or later, Django 5.2 or later, and opensearch-py 3.2 or later (below 4). Tested against OpenSearch 3.x.

## Contributing

See [CONTRIBUTING.md](https://github.com/breww-oss/django-opensearchpy/blob/main/CONTRIBUTING.md).
