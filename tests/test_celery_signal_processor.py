import pytest
from mock import patch

from django_opensearchpy.signals import CelerySignalProcessor

from .models import Car


@pytest.fixture
def processor():
    # Bypasses __init__, which would connect a second set of handlers to Django's global signals.
    return CelerySignalProcessor.__new__(CelerySignalProcessor)


@pytest.mark.django_db
def test_tasks_are_sent_to_the_queue_the_setting_names(processor, settings, django_capture_on_commit_callbacks):
    settings.OPENSEARCH_DSL_CELERY_QUEUE = "search"
    car = Car(pk=7, name="508")

    with (
        patch.object(CelerySignalProcessor, "registry_update_task") as update_task,
        patch.object(CelerySignalProcessor, "registry_update_related_task") as related_task,
        django_capture_on_commit_callbacks(execute=True),
    ):
        processor.handle_save(sender=Car, instance=car)

    update_task.apply_async.assert_called_once_with(args=(7, "tests", "Car"), queue="search")
    related_task.apply_async.assert_called_once_with(args=(7, "tests", "Car"), queue="search")


@pytest.mark.django_db
def test_save_tasks_wait_for_the_transaction_to_commit(processor, django_capture_on_commit_callbacks):
    car = Car(pk=7, name="508")

    with (
        patch.object(CelerySignalProcessor, "registry_update_task") as update_task,
        patch.object(CelerySignalProcessor, "registry_update_related_task"),
        django_capture_on_commit_callbacks(execute=True),
    ):
        processor.handle_save(sender=Car, instance=car)
        update_task.apply_async.assert_not_called()

    update_task.apply_async.assert_called_once_with(args=(7, "tests", "Car"))
