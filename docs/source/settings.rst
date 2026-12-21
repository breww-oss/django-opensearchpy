.. Modified by Breww, 2026.

Settings
########


OPENSEARCH_DSL_AUTOSYNC
==========================

Default: ``True``

Set to ``False`` to globally disable auto-syncing.

OPENSEARCH_DSL_INDEX_SETTINGS
================================

Default: ``{}``

Additional options passed to the opensearch-py's DSL Index settings (like ``number_of_replicas`` or ``number_of_shards``).
These are defaults: a setting the document's ``Index`` declares takes precedence. Documents that share an index name
share one index, and declaring one setting two different ways on it raises ``ImproperlyConfigured``.

OPENSEARCH_DSL_AUTO_REFRESH
==============================

Default: ``True``

Set to ``False`` not force an `index refresh <https://docs.opensearch.org/latest/api-reference/index-apis/refresh/>`_ with every save.

OPENSEARCH_DSL_SIGNAL_PROCESSOR
==================================

This (optional) setting controls what SignalProcessor class is used to handle
Django's signals and keep the search index up-to-date.

An example:

.. code-block:: python

    OPENSEARCH_DSL_SIGNAL_PROCESSOR = 'django_opensearchpy.signals.RealTimeSignalProcessor'

Defaults to ``django_opensearchpy.signals.RealTimeSignalProcessor``.

Options: ``django_opensearchpy.signals.RealTimeSignalProcessor`` \ ``django_opensearchpy.signals.CelerySignalProcessor``

Both processors change the index only once the transaction commits, so a rolled-back write never reaches it.
After a save, they read the row back and index it if the document's ``get_queryset()`` returns it and its
``should_index_object()`` accepts it; otherwise they delete the row's document. A row that is filtered out, such as a
soft-deleted one, leaves the index the next time it is saved. Saves and deletes through a proxy model, or of a
multi-table child, update the documents of the concrete and parent models too.

Rows are read back from the database the instance was saved to, and by default from the one the router writes the
model to, so a read replica's lag is never indexed. A failure once the transaction has committed, such as OpenSearch
or the broker being unreachable, is logged by Django (``robust`` ``on_commit()`` hooks) rather than raised, so it
can't stop the hooks queued after it, the application's own included.

``RealTimeSignalProcessor`` does this in the request. ``CelerySignalProcessor`` does it in Celery tasks: saves send
the row's primary key, and deletes send the delete actions, built before the row is deleted. Celery needs to be
configured in the Django project, see `Using Celery with Django
<https://docs.celeryq.dev/en/stable/django/first-steps-with-django.html>`_.

Upgrading ``CelerySignalProcessor`` from 9.x, deploy the workers before the code that queues tasks: a 9.x worker
rejects the bulk reindex tasks that ask for related documents, and any task naming a database other than the
model's write database.

Because changes wait for the commit, saves in a Django ``TestCase``, which never commits, no longer reach the index.
Wrap them in ``self.captureOnCommitCallbacks(execute=True)`` (pytest-django:
``django_capture_on_commit_callbacks(execute=True)``), or use ``TransactionTestCase``.

You could, for instance, make a ``CustomSignalProcessor`` which would apply
update jobs as your wish.

OPENSEARCH_DSL_PARALLEL
==========================

Default: ``False``

Run indexing (populate and rebuild) in parallel using opensearch-py's parallel_bulk() method.
``CelerySignalProcessor``'s bulk reindex task uses it too.
Note that some databases (e.g. sqlite) do not play well with this option.

OPENSEARCH_DSL_CELERY_QUEUE
===========================

Default: ``None``

The Celery queue ``CelerySignalProcessor`` sends its tasks to, for example ``"search"``.
With the default, Celery's own routing decides. To send other ``apply_async()`` options,
such as a priority, subclass the processor and override ``get_task_options(task)``.

OPENSEARCH_DSL_BULK_REINDEX_CHUNK_SIZE
======================================

Default: ``1000``

How many primary keys each of ``CelerySignalProcessor``'s bulk reindex tasks takes.
Writes that send no ``post_save``, such as ``QuerySet.update()`` and ``bulk_update()``,
can reindex what they changed with:

.. code-block:: python

    from django_opensearchpy.signals import queue_bulk_reindex

    queue_bulk_reindex(Car, pks)  # or queue_bulk_reindex(Car, pks, chunk_size=200)

The tasks are sent once the transaction commits (pass ``using=`` for a database other than the model's write
database). The documents that embed those rows through ``related_models`` are reindexed too.
