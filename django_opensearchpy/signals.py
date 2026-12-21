# Modified by Breww, 2026.
"""
A convenient way to attach django-opensearchpy to Django's signals and
cause things to index.
"""

from django.apps import apps
from django.core.exceptions import ImproperlyConfigured
from django.db import models, router, transaction
from django.dispatch import Signal

from .apps import DEDConfig
from .registries import registry

# Sent after document indexing is completed
post_index = Signal()


def delete_documents(doc, actions):
    """
    Send these delete actions for ``doc``. Deleting a document the index doesn't hold comes back 404, but
    absent is the state asked for.
    """
    kwargs = {"refresh": doc.django.auto_refresh} if doc.django.auto_refresh else {}
    doc()._bulk(actions, parallel=DEDConfig.parallel_enabled(), ignore_status=(404,), **kwargs)


class BaseSignalProcessor:
    """Base signal processor.

    Keeps the index in line with the database. Every change waits for the transaction to commit, so a
    rolled-back write never reaches the index, and reads the rows back so the index holds what was committed.
    """

    def __init__(self, connections):
        self.connections = connections
        self.setup()

    def setup(self):
        """Set up.

        A hook for setting up anything necessary for
        ``handle_save/handle_delete`` to be executed.

        Default behavior is to do nothing (``pass``).
        """
        # Do nothing.

    def teardown(self):
        """Tear-down.

        A hook for tearing down anything necessary for
        ``handle_save/handle_delete`` to no longer be executed.

        Default behavior is to do nothing (``pass``).
        """
        # Do nothing.

    def handle_m2m_changed(self, sender, instance, action, **kwargs):
        if action in ("post_add", "post_remove", "post_clear"):
            self.handle_save(sender, instance)
        elif action in ("pre_remove", "pre_clear"):
            self.handle_pre_delete(sender, instance)

    def handle_save(self, sender, instance, **kwargs):
        """Handle save.

        Once the transaction commits, bring the instance's documents, and the documents that embed it through
        related_models, in line with the database.
        """
        if not DEDConfig.autosync_enabled():
            return
        indexed = registry.get_indexed_models(type(instance))
        related = registry.get_related_models(type(instance))
        if not (indexed or related):
            return

        pk = instance.pk

        def update_on_commit():
            for model in indexed:
                registry.update_from_database(model, [pk])
            if related:
                for model, pks in registry.get_related_rows(instance).items():
                    registry.update_from_database(model, pks)

        transaction.on_commit(update_on_commit, using=instance._state.db)

    def handle_pre_delete(self, sender, instance, **kwargs):
        """Handle removing of instance object from related models instance.

        The related rows are found now, while the relation still exists, and reindexed once the delete commits.
        """
        if not DEDConfig.autosync_enabled():
            return
        rows = registry.get_related_rows(instance)
        if not rows:
            return

        def update_on_commit():
            for model, pks in rows.items():
                registry.update_from_database(model, pks)

        transaction.on_commit(update_on_commit, using=instance._state.db)

    def handle_delete(self, sender, instance, **kwargs):
        """Handle delete.

        Given an individual model instance, delete its documents once the delete commits.
        """
        if not DEDConfig.autosync_enabled():
            return

        for doc in registry.get_documents(models=registry.get_indexed_models(type(instance))):
            if doc.django.ignore_signals:
                continue
            # Built now, while the instance still has its pk.
            actions = list(doc().get_actions([instance], "delete"))
            if actions:
                self.queue_delete(doc, actions, using=instance._state.db)

    def queue_delete(self, doc, actions, using=None):
        # Sent now, a rolled-back delete would drop a live row out of the index.
        transaction.on_commit(lambda: delete_documents(doc, actions), using=using)


class RealTimeSignalProcessor(BaseSignalProcessor):
    """Real-time signal processor.

    Allows for observing when saves/deletes fire and automatically updates the
    search engine appropriately.
    """

    def setup(self):
        # Listen to all model saves.
        models.signals.post_save.connect(self.handle_save)
        models.signals.post_delete.connect(self.handle_delete)

        # Use to manage related objects update
        models.signals.m2m_changed.connect(self.handle_m2m_changed)
        models.signals.pre_delete.connect(self.handle_pre_delete)

    def teardown(self):
        # Listen to all model saves.
        models.signals.post_save.disconnect(self.handle_save)
        models.signals.post_delete.disconnect(self.handle_delete)
        models.signals.m2m_changed.disconnect(self.handle_m2m_changed)
        models.signals.pre_delete.disconnect(self.handle_pre_delete)


try:
    from celery import shared_task
except ImportError:
    pass
else:

    class CelerySignalProcessor(RealTimeSignalProcessor):
        """Celery signal processor.

        Makes the same changes as the real-time processor, in Celery tasks sent once the transaction commits.
        Saves send a primary key and the task reads the row back. Deletes send the delete actions, built while
        the instance still has its pk, because the row is gone by the time a worker runs.
        """

        def handle_save(self, sender, instance, **kwargs):
            """Handle save with a Celery task.

            Given an individual model instance, update the object in the index.
            Update the related objects either.
            """
            if not DEDConfig.autosync_enabled():
                return
            indexed = registry.get_indexed_models(type(instance))
            related = registry.get_related_models(type(instance))
            if not (indexed or related):
                return

            pk = instance.pk

            def dispatch_on_commit():
                # A worker started before the commit would read the row as it was.
                for model in indexed:
                    self.dispatch(self.registry_update_task, pk, model._meta.app_label, model.__name__)
                if related:
                    self.dispatch(
                        self.registry_update_related_task, pk, instance._meta.app_label, type(instance).__name__
                    )

            transaction.on_commit(dispatch_on_commit, using=instance._state.db)

        def get_task_options(self, task):
            """
            The apply_async() options for ``task``. Override to add your own, such as a priority.
            OPENSEARCH_DSL_CELERY_QUEUE names the queue; without it Celery's own routing applies.
            """
            queue = DEDConfig.celery_queue()
            return {"queue": queue} if queue else {}

        def dispatch(self, task, *args):
            task.apply_async(args=args, **self.get_task_options(task))

        def queue_bulk_reindex(self, model, pks, chunk_size=None, using=None, related=False):
            """
            Reindex the rows of ``model`` with these primary keys once the transaction on ``using`` commits, in
            bulk tasks of at most ``chunk_size`` keys (OPENSEARCH_DSL_BULK_REINDEX_CHUNK_SIZE by default).
            With ``related``, the documents that embed those rows through related_models are reindexed too.
            """
            pks = list(pks)
            if not pks:
                return
            chunk_size = chunk_size or DEDConfig.bulk_reindex_chunk_size()
            app_label = model._meta.app_label
            model_name = model.__name__
            # Only sent when set, so tasks queued by an older release still match the signature.
            extra = (True,) if related else ()

            def dispatch_on_commit():
                for start in range(0, len(pks), chunk_size):
                    self.dispatch(
                        self.bulk_registry_update_task, pks[start : start + chunk_size], app_label, model_name, *extra
                    )

            transaction.on_commit(dispatch_on_commit, using=using or router.db_for_write(model))

        def queue_related_reindex(self, instance):
            """
            Queue a bulk reindex of the documents that list ``instance``'s model in their related_models.
            """
            if not DEDConfig.autosync_enabled():
                return

            for model, pks in registry.get_related_rows(instance).items():
                self.queue_bulk_reindex(model, pks, using=instance._state.db)

        def handle_pre_delete(self, sender, instance, **kwargs):
            """Handle removing of instance object from related models instance.
            We need to do this before the real delete otherwise the relation
            doesn't exists anymore and we can't get the related models instance.
            """
            self.prepare_registry_delete_related_task(instance)

        def prepare_registry_delete_related_task(self, instance):
            """
            Queue a reindex of the documents related to this instance, for once the delete has committed.
            """
            # The related rows are found now, while the relation still exists, but read only after the commit:
            # preparing them now would write the deleted instance straight back into their documents.
            self.queue_related_reindex(instance)

        def prepare_registry_delete_task(self, instance):
            """
            Queue the deletion of this instance's own documents, for once the delete has committed.
            """
            self.handle_delete(None, instance)

        def queue_delete(self, doc, actions, using=None):
            doc_path = "{}.{}".format(doc.__module__, doc.__qualname__)

            def dispatch_on_commit():
                # Sent now, a rolled-back delete would drop a live row out of the index.
                self.dispatch(self.registry_delete_task, doc_path, actions)

            transaction.on_commit(dispatch_on_commit, using=using)

        @shared_task()
        def registry_delete_task(doc_path, actions):
            """
            Handle the bulk delete data on the registry as a Celery task.
            The different implementations used are due to the difference between delete and update operations.
            The update operation can re-read the updated data from the database to ensure eventual consistency,
            but the delete needs to be processed before the database record is deleted to obtain the associated data.
            """
            # Looked up in the registry rather than imported, so a task can only reach a registered document.
            docs = {"{}.{}".format(doc.__module__, doc.__qualname__): doc for doc in registry.get_documents()}
            try:
                doc = docs[doc_path]
            except KeyError:
                raise LookupError("No registered document is named {}.".format(doc_path))
            delete_documents(doc, actions)

        @shared_task()
        def registry_update_task(pk, app_label, model_name):
            """Handle the update on the registry as a Celery task."""
            try:
                model = apps.get_model(app_label, model_name)
            except LookupError:
                return

            registry.update_from_database(model, [pk], parallel=DEDConfig.parallel_enabled())

        @shared_task()
        def registry_update_related_task(pk, app_label, model_name):
            """Handle the related update on the registry as a Celery task."""
            try:
                model = apps.get_model(app_label, model_name)
            except LookupError:
                return

            try:
                # The base manager, so a row the default manager filters out still refreshes what embeds it.
                instance = model._base_manager.get(pk=pk)
            except model.DoesNotExist:
                return
            # Not registry.update_related(), which prepares every related row in this one task, unchunked.
            active_processor().queue_related_reindex(instance)

        @shared_task()
        def bulk_registry_update_task(pks, app_label, model_name, related=False):
            """
            Bring the documents of a model's rows with these primary keys in line with the database, one bulk
            request per document. With ``related``, queue the documents that embed those rows too.
            """
            if not DEDConfig.autosync_enabled():
                return

            try:
                model = apps.get_model(app_label, model_name)
            except LookupError:
                return

            registry.update_from_database(model, pks, parallel=DEDConfig.parallel_enabled())
            if related and registry.get_related_models(model):
                processor = active_processor()
                for instance in model._base_manager.filter(pk__in=pks):
                    processor.queue_related_reindex(instance)

    def active_processor():
        """The CelerySignalProcessor OPENSEARCH_DSL_SIGNAL_PROCESSOR names."""
        processor = apps.get_app_config(DEDConfig.name).signal_processor
        if not isinstance(processor, CelerySignalProcessor):
            raise ImproperlyConfigured(
                "Queueing a reindex needs OPENSEARCH_DSL_SIGNAL_PROCESSOR to be "
                "django_opensearchpy.signals.CelerySignalProcessor or a subclass of it."
            )
        return processor

    def queue_bulk_reindex(model, pks, *, chunk_size=None, using=None):
        """
        Reindex the rows of ``model`` with these primary keys through Celery, once the transaction on ``using``
        commits, along with the documents that embed them through related_models. Call it after writes that
        send no post_save, such as QuerySet.update() and bulk_update().
        """
        active_processor().queue_bulk_reindex(model, pks, chunk_size=chunk_size, using=using, related=True)
