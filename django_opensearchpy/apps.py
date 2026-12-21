# Modified by Breww, 2026.
from django.apps import AppConfig
from django.conf import settings
from django.utils.module_loading import import_string
from opensearchpy.connection.connections import connections


class DEDConfig(AppConfig):
    name = "django_opensearchpy"
    verbose_name = "Django OpenSearch"
    signal_processor = None

    def ready(self):
        self.module.autodiscover()
        connections.configure(**settings.OPENSEARCH_DSL)
        # Setup the signal processor.
        if not self.signal_processor:
            signal_processor_path = getattr(
                settings,
                "OPENSEARCH_DSL_SIGNAL_PROCESSOR",
                "django_opensearchpy.signals.RealTimeSignalProcessor",
            )
            signal_processor_class = import_string(signal_processor_path)
            self.signal_processor = signal_processor_class(connections)

    @classmethod
    def autosync_enabled(cls):
        return getattr(settings, "OPENSEARCH_DSL_AUTOSYNC", True)

    @classmethod
    def default_index_settings(cls):
        return getattr(settings, "OPENSEARCH_DSL_INDEX_SETTINGS", {})

    @classmethod
    def auto_refresh_enabled(cls):
        return getattr(settings, "OPENSEARCH_DSL_AUTO_REFRESH", True)

    @classmethod
    def celery_queue(cls):
        """The Celery queue the Celery signal processor's tasks go to, or None for Celery's default routing."""
        return getattr(settings, "OPENSEARCH_DSL_CELERY_QUEUE", None)

    @classmethod
    def parallel_enabled(cls):
        return getattr(settings, "OPENSEARCH_DSL_PARALLEL", False)

    @classmethod
    def bulk_reindex_chunk_size(cls):
        """How many primary keys each bulk reindex task takes, so one task never loads an unbounded queryset."""
        return getattr(settings, "OPENSEARCH_DSL_BULK_REINDEX_CHUNK_SIZE", 1000)
