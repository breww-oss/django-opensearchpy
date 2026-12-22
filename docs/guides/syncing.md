# Keeping the index in sync

A signal processor listens for saves, deletes and many-to-many changes, and updates the index to match. It covers every
registered document that doesn't set `ignore_signals`.

## What happens on a save

1. The processor waits for the transaction to commit. A rolled-back write never reaches the index.
2. It reads the row back from the database it was saved to.
3. If `get_queryset()` returns the row and `should_index_object()` accepts it, the document is indexed. Otherwise the
   document is deleted.
4. Documents that embed the row [through `related_models`](related-models.md#reindex-when-a-related-model-changes) are
   brought up to date the same way.

On a delete, the document's id is worked out before the row goes, and the document is deleted after the commit.

Saving through a proxy model, or saving a multi-table child, also updates the documents of the concrete and parent
models.

## If OpenSearch is unavailable

Your data is already committed by the time the index is updated, so a failure doesn't raise an error or undo the save.
Django logs it as an error to the `django.db.backends.base` logger, and the document stays out of date. With
`DEBUG = False`, Django's default logging only emails errors to `ADMINS`, so make sure this logger reaches your logs or
error tracking.

There is no automatic retry. Once OpenSearch is back, reindex rows whose saves failed
[yourself](documents.md#update-documents-yourself). If any deletes failed, [rebuild the index](indices.md): the rows are
gone, so reindexing can't find their leftover documents.

## Choose a processor

| | Real-time | Celery |
|---|---|---|
| Where it runs | In the process that made the write, usually the request | In a Celery worker |
| When the index changes | Before the request finishes | When a worker runs the task |
| Suits | Small projects, and few related rows | Busy sites, slow documents, and saves that touch many rows |

Real-time is the default. To write your own, subclass one of them and name it in
[`OPENSEARCH_DSL_SIGNAL_PROCESSOR`](../reference/settings.md#opensearch_dsl_signal_processor).

## Use Celery

[Set up Celery with Django](https://docs.celeryq.dev/en/stable/django/first-steps-with-django.html) first, then:

```sh
pip install "django-opensearchpy[celery]"
```

```python title="settings.py"
OPENSEARCH_DSL_SIGNAL_PROCESSOR = "django_opensearchpy.signals.CelerySignalProcessor"
OPENSEARCH_DSL_CELERY_QUEUE = "search"  # optional
```

If you name a queue, make sure a worker consumes it.

A save sends the row's primary key, and the worker reads the row when the task runs. If several saves are queued, each
task indexes the latest state. Deletes send the document id, as the row is gone by then.

If the broker can't be reached, the error is logged as described above. If OpenSearch fails while a worker is running
the task, the Celery task fails.

To set other task options, such as a priority, subclass the processor:

```python title="search/processors.py"
from django_opensearchpy.signals import CelerySignalProcessor


class PrioritySignalProcessor(CelerySignalProcessor):
    def get_task_options(self, task):
        return {**super().get_task_options(task), "priority": 3}
```

## Writes that send no signals

Django sends no `post_save` for `QuerySet.update()`, `bulk_create()` or `bulk_update()`, or for raw SQL. Reindex those
rows yourself.

**With Celery**, queue them:

```python
from django_opensearchpy.signals import queue_bulk_reindex

cars = Car.objects.filter(color="red")
pks = list(cars.values_list("pk", flat=True))
cars.update(color="crimson")
queue_bulk_reindex(Car, pks)
```

Collect the primary keys before the update, as the filter may not match afterwards. The tasks are sent after the
commit, in chunks of
[`OPENSEARCH_DSL_BULK_REINDEX_CHUNK_SIZE`](../reference/settings.md#opensearch_dsl_bulk_reindex_chunk_size) keys, or
the `chunk_size` you pass. Documents that embed the rows are reindexed too. Documents that set `ignore_signals` are
skipped.

If `OPENSEARCH_DSL_AUTOSYNC` is off, the tasks run but do nothing. Update the documents directly, as below.

**With the real-time processor**, `queue_bulk_reindex()` raises `ImproperlyConfigured`. Update the document instead:

```python
from django.db import transaction

transaction.on_commit(lambda: CarDocument().update_from_database(pks))
```

This updates `CarDocument` only, not other documents that embed those cars.

`QuerySet.delete()` does send a signal for each row, so it needs nothing extra.

## Make changes searchable sooner or later

OpenSearch makes new documents searchable when an index refreshes, about once a second by default. With
[`OPENSEARCH_DSL_AUTO_REFRESH`](../reference/settings.md#opensearch_dsl_auto_refresh) on, which is the default, each
update forces a refresh so the change can be searched immediately. That is costly under heavy writes. Turn it off, or
set `auto_refresh = False` on busy documents, if a short delay is acceptable.

## Turn it off

- One document: set `ignore_signals = True` in its `Django` class.
- Everything: set `OPENSEARCH_DSL_AUTOSYNC = False`. The management command and direct `update()` calls still work.

## More than one database

Rows are read back from the database they were saved to. Bulk reindexes use the database your router writes the model
to. Pass `using=` to `queue_bulk_reindex()` or `update_from_database()` to choose another.

Your own `get_instances_from_related()` is different: Django asks your router where to run its queries. If the router
sends them to a replica that lags behind, documents can be missed. To avoid that, have `db_for_read()` return
`hints["instance"]._state.db` when it is given an instance, or call `.using()` in the method.

!!! note "Changed in 10.0.1"

    The Celery processor's tasks now read a changed row from the database it was written to before looking for the
    documents that embed it. In 10.0.0 they used the database your router picks for reads.
