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

In this ``CelerySignalProcessor`` implementation,
Create and update operations will record the updated data primary key from the database and delay the time to find the association to ensure eventual consistency.
Delete operations are processed to obtain associated data before database records are deleted.
And celery needs to be pre-configured in the django project, for example  `Using Celery with Django <https://docs.celeryq.dev/en/stable/django/first-steps-with-django.html>`.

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

The tasks are sent once the transaction commits. Related documents reindex the same way.
