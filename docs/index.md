<!-- Modified by Breww, 2026. -->

# django-opensearchpy

Index Django models in [OpenSearch](https://opensearch.org), and keep the index up to date as the models change.

You describe what to index in a `Document` class, much as a `ModelForm` describes a form. django-opensearchpy builds the
index mapping from it, fills the index with a management command, and updates it when rows are saved or deleted.
Queries use the DSL in [opensearch-py](https://github.com/opensearch-project/opensearch-py), OpenSearch's official
Python client.

```python
@registry.register_document
class CarDocument(Document):
    class Index:
        name = "cars"

    class Django:
        model = Car
        fields = ["name", "color", "description"]


CarDocument.search().query("match", description="beautiful")
```

[Start with the quickstart](quickstart.md){ .md-button .md-button--primary }

## What it does

- **Mappings from models.** Most Django model fields map to an OpenSearch field type without any configuration.
  [Fields](guides/fields.md)
- **Automatic updates.** Saves and deletes reach the index once their transaction commits, in the same process or
  through Celery. [Keeping the index in sync](guides/syncing.md)
- **Related models.** A document can embed data from other models, and is reindexed when they change.
  [Related models](guides/related-models.md)
- **Index management.** One command creates, fills, rebuilds and deletes indices. It can rebuild a live index behind an
  alias, so searches keep working. [Managing indices](guides/indices.md)
- **Querysets from searches.** Search results can be turned into a Django queryset. [Searching](guides/searching.md)

## Requirements

| | Supported |
|---|---|
| Python | 3.12 or later |
| Django | 5.2 or later |
| opensearch-py | 3.2 or later, below 4 |
| OpenSearch | Tested against 3.x |
| Celery (optional) | 5.5.3 or later |

These pages are built from the `main` branch, so they can be slightly ahead of the latest release. For an older one, read the `docs` directory
[at its Git tag](https://github.com/breww-oss/django-opensearchpy/tags).

## Coming from django-elasticsearch-dsl?

This package is [Breww's](https://breww.com) fork of
[django-elasticsearch-dsl](https://github.com/django-es/django-elasticsearch-dsl), ported to OpenSearch. The document
classes work the same way, but the import path, settings and management command have new names.
[The migration guide](migrating.md) covers the move, and [Changes from upstream](upstream-changes.md) lists what
behaves differently.

## Getting help

Report bugs and suggest improvements on [GitHub](https://github.com/breww-oss/django-opensearchpy/issues). To work on
the package itself, see the
[contributing guide](https://github.com/breww-oss/django-opensearchpy/blob/main/CONTRIBUTING.md).
