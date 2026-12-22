# Migrating from django-elasticsearch-dsl

django-opensearchpy is a fork of django-elasticsearch-dsl 9.0. Document classes keep their structure, so most of the work
is renaming. The index data isn't moved: you fill the new indices from your database.

## 1. Swap the package

```sh
pip uninstall django-elasticsearch-dsl
pip install django-opensearchpy
```

To switch over gradually, keep both installed. They have different import paths, settings and commands, so they can run
side by side, each updating its own server.

## 2. Rename

| django-elasticsearch-dsl | django-opensearchpy |
|---|---|
| `django_elasticsearch_dsl` | `django_opensearchpy` |
| `ELASTICSEARCH_DSL` | `OPENSEARCH_DSL` |
| `ELASTICSEARCH_DSL_*` | `OPENSEARCH_DSL_*` |
| `manage.py search_index` | `manage.py opensearch_index` |
| `DjangoElasticsearchDslError` | `DjangoOpenSearchError` |
| `ESTestCase`, `is_es_online` | `OpenSearchTestCase`, `is_opensearch_online` |

The old names in the last two rows still work, imported from the new package. Update `INSTALLED_APPS` and the class path
in `OPENSEARCH_DSL_SIGNAL_PROCESSOR` too.

## 3. Update the connection

The settings are now passed to opensearch-py's client, whose arguments differ from elasticsearch-py's. Most often,
`basic_auth` becomes `http_auth`:

```python
OPENSEARCH_DSL = {
    "default": {
        "hosts": "https://localhost:9200",
        "http_auth": ("username", "password"),
    },
}
```

## 4. Update DSL imports

Import the DSL from `opensearchpy` instead of `elasticsearch.dsl` or `elasticsearch_dsl`:

```python
from opensearchpy import InnerDoc, Q, analyzer
```

Common queries, filters and aggregations are written the same way. Newer additions to Elasticsearch's DSL, such as
`mapped_column()` and typed field declarations, aren't available. If you call the client directly, check those calls
against opensearch-py's documentation.

## 5. Check what behaves differently

Index updates now wait for the transaction to commit. This affects your tests, and any code that searches for a row
in the transaction that saved it. Read these before you deploy:

- [Upgrading from 9.x to 10](upgrading.md), whose behaviour changes apply to you as well
- [Changes from upstream](upstream-changes.md), for the full list

## 6. Fill the new indices

```sh
python manage.py opensearch_index --rebuild
```
