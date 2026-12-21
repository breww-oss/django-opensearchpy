<!-- breww-fork-header:start -->
<!-- Modified by Breww, 2026. -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)"  srcset="https://breww-assets.fra1.cdn.digitaloceanspaces.com/logos/logo-light.svg">
    <source media="(prefers-color-scheme: light)" srcset="https://breww-assets.fra1.cdn.digitaloceanspaces.com/logos/logo-dark.svg">
    <img alt="Breww" src="https://breww-assets.fra1.cdn.digitaloceanspaces.com/logos/logo-dark.svg" width="240">
  </picture>
</p>

# django-opensearchpy

[![Tests](https://github.com/breww-oss/django-opensearchpy/actions/workflows/test.yml/badge.svg)](https://github.com/breww-oss/django-opensearchpy/actions/workflows/test.yml)
[![PyPI](https://img.shields.io/pypi/v/django-opensearchpy.svg)](https://pypi.org/project/django-opensearchpy/)
[![Python versions](https://img.shields.io/pypi/pyversions/django-opensearchpy.svg)](https://pypi.org/project/django-opensearchpy/)
[![Django versions](https://img.shields.io/pypi/frameworkversions/django/django-opensearchpy.svg)](https://pypi.org/project/django-opensearchpy/)
[![Licence](https://img.shields.io/pypi/l/django-opensearchpy.svg)](https://github.com/breww-oss/django-opensearchpy/blob/master/LICENSE)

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

# Django Elasticsearch DSL

[![CI](https://github.com/django-es/django-elasticsearch-dsl/actions/workflows/ci.yml/badge.svg)](https://github.com/django-es/django-elasticsearch-dsl/actions/workflows/ci.yml)
[![Coverage](https://codecov.io/gh/django-es/django-elasticsearch-dsl/coverage.svg?branch=master)](https://codecov.io/gh/django-es/django-elasticsearch-dsl)
[![PyPI](https://badge.fury.io/py/django-elasticsearch-dsl.svg)](https://pypi.python.org/pypi/django-elasticsearch-dsl)
[![Documentation](https://readthedocs.org/projects/django-elasticsearch-dsl/badge/?version=latest&style=flat)](https://django-elasticsearch-dsl.readthedocs.io/en/latest/)

Django Elasticsearch DSL is a package that allows indexing of django models in elasticsearch.
It is built as a thin wrapper around [elasticsearch-py](https://github.com/elastic/elasticsearch-py)
so you can use all the features developed by the elasticsearch-py team.

You can view the full documentation at https://django-elasticsearch-dsl.readthedocs.io

## Features

- Based on [elasticsearch-py](https://github.com/elastic/elasticsearch-py) so you can make queries with the [Search](http://elasticsearch-dsl.readthedocs.io/en/stable/search_dsl.html) class.
- Django signal receivers on save and delete for keeping Elasticsearch in sync.
- Management commands for creating, deleting, rebuilding and populating indices.
- Elasticsearch auto mapping from django models fields.
- Complex field type support (ObjectField, NestedField).
- Index fast using `parallel` indexing.
- Requirements
  - Django >= 4.2
  - Python 3.9, 3.10, 3.11, 3.12, 3.13

**Elasticsearch Compatibility:**
The library is compatible with all Elasticsearch versions since 5.x
**but you have to use a matching major version:**

- For Elasticsearch 9.0 and later, use the major version 9 (9.x.y) of the library.
- For Elasticsearch 8.0 and later, use the major version 8 (8.x.y) of the library.
- For Elasticsearch 7.0 and later, use the major version 7 (7.x.y) of the library.
- For Elasticsearch 6.0 and later, use the major version 6 (6.x.y) of the library.

```python
# Elasticsearch 9.x
elasticsearch>=9.0.0,<10.0.0

# Elasticsearch 8.x
elasticsearch-dsl>=8.0.0,<9.0.0

# Elasticsearch 7.x
elasticsearch-dsl>=7.0.0,<8.0.0

# Elasticsearch 6.x
elasticsearch-dsl>=6.0.0,<7.0.0
```
