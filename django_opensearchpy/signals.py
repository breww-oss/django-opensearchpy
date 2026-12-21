# encoding: utf-8
# Modified by Breww, 2026.
"""
A convenient way to attach django-opensearchpy to Django's signals and
cause things to index.
"""

from __future__ import absolute_import

from django.apps import apps
from django.core.exceptions import ImproperlyConfigured, ObjectDoesNotExist
from django.db import models, router, transaction
from django.dispatch import Signal

from .apps import DEDConfig
from .registries import registry

# Sent after document indexing is completed
post_index = Signal()


class BaseSignalProcessor(object):
    """Base signal processor.

    By default, does nothing with signals but provides underlying
    functionality.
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

        Given an individual model instance, update the object in the index.
        Update the related objects either.
        """
        registry.update(instance)
        registry.update_related(instance)

    def handle_pre_delete(self, sender, instance, **kwargs):
        """Handle removing of instance object from related models instance.
        We need to do this before the real delete otherwise the relation
        doesn't exists anymore and we can't get the related models instance.
        """
        registry.delete_related(instance)

    def handle_delete(self, sender, instance, **kwargs):
        """Handle delete.

        Given an individual model instance, delete the object from index.
        """
        registry.delete(instance, raise_on_error=False)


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

    def task_options():
        """
        The apply_async() options every task this package dispatches is sent with.
        OPENSEARCH_DSL_CELERY_QUEUE names the queue; without it Celery's own routing applies.
        """
        queue = DEDConfig.celery_queue()
        return {"queue": queue} if queue else {}

    class CelerySignalProcessor(RealTimeSignalProcessor):
        """Celery signal processor.

        Allows automatic updates on the index as delayed background tasks using
        Celery.

        NB: We cannot process deletes as background tasks.
        By the time the Celery worker would pick up the delete job, the
        model instance would already deleted. We can get around this by
        setting Celery to use `pickle` and sending the object to the worker,
        but using `pickle` opens the application up to security concerns.
        """

        def handle_save(self, sender, instance, **kwargs):
            """Handle save with a Celery task.

            Given an individual model instance, update the object in the index.
            Update the related objects either.
            """
            model = instance.__class__
            indexed = model in registry._models
            related = model in registry._related_models
            if not (indexed or related):
                return

            pk = instance.pk
            app_label = instance._meta.app_label
            model_name = model.__name__

            def dispatch_on_commit():
                # A worker started before the commit would read the row as it was.
                if indexed:
                    self.dispatch(self.registry_update_task, pk, app_label, model_name)
                if related:
                    self.dispatch(self.registry_update_related_task, pk, app_label, model_name)

            transaction.on_commit(dispatch_on_commit, using=instance._state.db)

        def get_task_options(self, task):
            """
            The apply_async() options for ``task``. Override to add your own, such as a priority.
            """
            return task_options()

        def dispatch(self, task, *args):
            task.apply_async(args=args, **self.get_task_options(task))

        def queue_bulk_reindex(self, model, pks, chunk_size=None):
            """
            Reindex the rows of ``model`` with these primary keys once the transaction commits, in bulk tasks
            of at most ``chunk_size`` keys (OPENSEARCH_DSL_BULK_REINDEX_CHUNK_SIZE by default).
            """
            pks = list(pks)
            if not pks:
                return
            chunk_size = chunk_size or DEDConfig.bulk_reindex_chunk_size()
            app_label = model._meta.app_label
            model_name = model.__name__

            def dispatch_on_commit():
                for start in range(0, len(pks), chunk_size):
                    self.dispatch(
                        self.bulk_registry_update_task, pks[start : start + chunk_size], app_label, model_name
                    )

            transaction.on_commit(dispatch_on_commit, using=router.db_for_write(model))

        def queue_related_reindex(self, instance):
            """
            Queue a bulk reindex of the documents that list ``instance``'s model in their related_models.
            """
            if not DEDConfig.autosync_enabled():
                return

            for doc in registry.get_related_documents(instance):
                try:
                    related = doc().get_instances_from_related(instance)
                except ObjectDoesNotExist:
                    continue

                if related is None:
                    continue
                if isinstance(related, models.Model):
                    pks = [related.pk]
                elif isinstance(related, models.QuerySet):
                    pks = related.values_list("pk", flat=True)
                else:
                    pks = [obj.pk for obj in related]
                self.queue_bulk_reindex(doc.django.model, dict.fromkeys(pks))

        def handle_pre_delete(self, sender, instance, **kwargs):
            """Handle removing of instance object from related models instance.
            We need to do this before the real delete otherwise the relation
            doesn't exists anymore and we can't get the related models instance.
            """
            self.prepare_registry_delete_related_task(instance)

        def handle_delete(self, sender, instance, **kwargs):
            """Handle delete.

            Given an individual model instance, delete the object from index.
            """
            self.prepare_registry_delete_task(instance)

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
            if not DEDConfig.autosync_enabled():
                return

            for doc in registry.get_documents(models=[instance.__class__]):
                if doc.django.ignore_signals:
                    continue
                # Built now, while the instance still has its pk.
                actions = list(doc().get_actions([instance], "delete"))
                if actions:
                    self.queue_delete(doc, actions, using=instance._state.db)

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
            # Deleting a document the index doesn't hold comes back 404, but absent is the state asked for.
            # Index actions still raise on a 404, where it means the index itself has gone.
            ignore_status = (404,) if actions and all(action["_op_type"] == "delete" for action in actions) else ()
            doc()._bulk(actions, parallel=DEDConfig.parallel_enabled(), ignore_status=ignore_status)

        @shared_task()
        def registry_update_task(pk, app_label, model_name):
            """Handle the update on the registry as a Celery task."""
            try:
                model = apps.get_model(app_label, model_name)
            except LookupError:
                return

            queryset = model._default_manager.all()
            # Read in the same query as the row, so a relation deleted meanwhile can't go missing mid-prepare.
            select_related = {
                name for doc in registry.get_documents(models=[model]) for name in doc.django.select_related
            }
            if select_related:
                queryset = queryset.select_related(*sorted(select_related))

            try:
                instance = queryset.get(pk=pk)
            except model.DoesNotExist:
                # Deleted after the save that queued this; the delete removes it from the index.
                return
            registry.update(instance)

        @shared_task()
        def registry_update_related_task(pk, app_label, model_name):
            """Handle the related update on the registry as a Celery task."""
            try:
                model = apps.get_model(app_label, model_name)
            except LookupError:
                return

            try:
                instance = model._default_manager.get(pk=pk)
            except model.DoesNotExist:
                return
            # Not registry.update_related(), which prepares every related row in this one task, unchunked.
            active_processor().queue_related_reindex(instance)

        @shared_task()
        def bulk_registry_update_task(pks, app_label, model_name):
            """Reindex the rows of a model with these primary keys, one bulk request per document."""
            if not DEDConfig.autosync_enabled():
                return

            try:
                model = apps.get_model(app_label, model_name)
            except LookupError:
                return

            for doc in registry.get_documents(models=[model]):
                if doc.django.ignore_signals:
                    continue
                doc_instance = doc()
                # The document's own queryset decides which rows belong in the index.
                queryset = doc_instance.get_queryset().filter(pk__in=pks)
                if doc.django.select_related:
                    queryset = queryset.select_related(*doc.django.select_related)
                doc_instance.update(queryset, parallel=DEDConfig.parallel_enabled())

    def active_processor():
        """The CelerySignalProcessor OPENSEARCH_DSL_SIGNAL_PROCESSOR names."""
        processor = apps.get_app_config(DEDConfig.name).signal_processor
        if not isinstance(processor, CelerySignalProcessor):
            raise ImproperlyConfigured(
                "Queueing a reindex needs OPENSEARCH_DSL_SIGNAL_PROCESSOR to be "
                "django_opensearchpy.signals.CelerySignalProcessor or a subclass of it."
            )
        return processor

    def queue_bulk_reindex(model, pks, *, chunk_size=None):
        """
        Reindex the rows of ``model`` with these primary keys through Celery, once the transaction commits.
        Call it after writes that send no post_save, such as QuerySet.update() and bulk_update().
        """
        active_processor().queue_bulk_reindex(model, pks, chunk_size=chunk_size)
