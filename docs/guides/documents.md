# Documents

A document describes how one model is stored in an index. Declare it in your app's `documents.py` and register it:

```python title="cars/documents.py"
from django_opensearchpy import Document
from django_opensearchpy.registries import registry

from .models import Car


@registry.register_document
class CarDocument(Document):
    class Index:
        name = "cars"

    class Django:
        model = Car
        fields = ["name", "color"]
```

A model can have several documents, each with its own index and fields.

## Options

These go in the document's `Django` class. Only `model` is required.

| Option | Default | What it does |
|---|---|---|
| `model` | | The model to index. |
| `fields` | `[]` | Model fields to index with [the default field type](fields.md#default-field-types). To choose the type yourself, declare the field on the document instead. Doing both raises `RedeclaredFieldError`. |
| `related_models` | `[]` | Models whose changes should reindex this document. See [Related models](related-models.md). |
| `select_related` | `[]` | Relations to load in the same query when a signal processor reads a saved row back. |
| `ignore_signals` | `False` | Leave this document out of automatic updates. You then update it yourself. |
| `auto_refresh` | [`OPENSEARCH_DSL_AUTO_REFRESH`](../reference/settings.md#opensearch_dsl_auto_refresh) | Refresh the index after each update, so the change is searchable straight away. |
| `queryset_pagination` | `None` | How many rows to read from the database at a time when populating, 2,000 if not set. It is also the batch size for [parallel indexing](../reference/settings.md#opensearch_dsl_parallel) and [`post_index`](#react-to-indexing), which is otherwise 500. |

## Choose which rows are indexed

Override `get_queryset()` to limit or optimise the rows a document covers:

```python
class CarDocument(Document):
    # ...

    def get_queryset(self):
        return super().get_queryset().filter(archived=False).select_related("manufacturer")
```

By default it returns everything from the model's default manager.

For a rule that can't be written as a query, override `should_index_object()`:

```python
class CarDocument(Document):
    # ...

    def should_index_object(self, obj):
        return obj.is_ready_for_sale()
```

Signal processors check both. When a saved row no longer qualifies, its document is deleted from the index. A
soft-deleted row therefore leaves the index the next time it is saved, provided `get_queryset()` leaves it out.

`--populate` only adds documents. If you change either rule, [rebuild the index](indices.md) to remove rows that no
longer qualify.

## Choose the document id

OpenSearch's `_id` is the row's primary key unless you override `generate_id()`. Override `get_id_field()` with it,
naming the model field that holds the id:

```python title="blog/documents.py"
@registry.register_document
class ArticleDocument(Document):
    class Index:
        name = "articles"

    class Django:
        model = Article
        fields = ["title"]

    @classmethod
    def generate_id(cls, article):
        return article.slug

    @classmethod
    def get_id_field(cls):
        return "slug"
```

`to_queryset()` uses `get_id_field()` to match hits to rows. The field needs to be unique. If an id can change,
delete the old document yourself, because a save only writes the new one.

A model with a composite primary key needs both methods, as its primary key is a tuple.

## Update documents yourself

Call `update()` with an instance, a list or a queryset:

```python
CarDocument().update(car)
CarDocument().update(Car.objects.filter(color="red"))
CarDocument().update(car, action="delete")
```

This writes to OpenSearch immediately, without waiting for the transaction. It applies `should_index_object()`, but not
`get_queryset()`, and it never removes a row that stopped qualifying.

To apply both rules and remove what no longer qualifies, pass primary keys to `update_from_database()`:

```python
CarDocument().update_from_database([1, 2, 3])
```

Neither method checks `ignore_signals` or `OPENSEARCH_DSL_AUTOSYNC`, which only control automatic updates.

## React to indexing

The `post_index` signal is sent after a document class sends updates to OpenSearch:

```python
from django.dispatch import receiver
from django_opensearchpy.signals import post_index


@receiver(post_index, sender=CarDocument)
def log_indexing(sender, instance, actions, response, **kwargs):
    succeeded, errors = response
```

| Argument | Value |
|---|---|
| `sender` | The document class. |
| `instance` | The document instance that ran the update. |
| `actions` | The bulk actions that were sent. |
| `response` | What opensearch-py's `bulk()` returned: the number that succeeded, and a list of errors. |

A large update sends the signal once per batch, with that batch's actions and response. A batch is
`queryset_pagination` actions, or 500 by default. Parallel indexing doesn't send the signal.
