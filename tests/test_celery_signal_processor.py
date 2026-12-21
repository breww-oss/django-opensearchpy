from datetime import date

import pytest
from mock import patch

from django_opensearchpy import Document
from django_opensearchpy.registries import DocumentRegistry
from django_opensearchpy.signals import CelerySignalProcessor

from .models import Car, Manufacturer


@pytest.fixture
def processor():
    # Bypasses __init__, which would connect a second set of handlers to Django's global signals.
    return CelerySignalProcessor.__new__(CelerySignalProcessor)


@pytest.fixture
def car_registry():
    registry = DocumentRegistry()
    registry._models[Car].add(object)
    registry._related_models[Car].add(object)
    with patch("django_opensearchpy.signals.registry", registry):
        yield registry


@pytest.mark.django_db
def test_tasks_are_sent_to_the_queue_the_setting_names(
    processor, car_registry, settings, django_capture_on_commit_callbacks
):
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
def test_save_tasks_wait_for_the_transaction_to_commit(processor, car_registry, django_capture_on_commit_callbacks):
    car = Car(pk=7, name="508")

    with (
        patch.object(CelerySignalProcessor, "registry_update_task") as update_task,
        patch.object(CelerySignalProcessor, "registry_update_related_task"),
        django_capture_on_commit_callbacks(execute=True),
    ):
        processor.handle_save(sender=Car, instance=car)
        update_task.apply_async.assert_not_called()

    update_task.apply_async.assert_called_once_with(args=(7, "tests", "Car"))


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("indexed", "related", "update_queued", "related_update_queued"),
    [(False, False, False, False), (True, False, True, False), (False, True, False, True)],
)
def test_save_queues_only_the_tasks_the_registry_needs(
    processor, django_capture_on_commit_callbacks, indexed, related, update_queued, related_update_queued
):
    registry = DocumentRegistry()
    if indexed:
        registry._models[Car].add(object)
    if related:
        registry._related_models[Car].add(object)
    car = Car(pk=7, name="508")

    with (
        patch("django_opensearchpy.signals.registry", registry),
        patch.object(CelerySignalProcessor, "registry_update_task") as update_task,
        patch.object(CelerySignalProcessor, "registry_update_related_task") as related_task,
        django_capture_on_commit_callbacks(execute=True) as callbacks,
    ):
        processor.handle_save(sender=Car, instance=car)

    assert update_task.apply_async.called is update_queued
    assert related_task.apply_async.called is related_update_queued
    assert bool(callbacks) is (indexed or related)


class CarWithManufacturerDocument(Document):
    class Index:
        name = "test_select_related_cars"

    class Django:
        model = Car
        fields = ["name"]
        select_related = ["manufacturer"]


select_related_registry = DocumentRegistry()
select_related_registry.register_document(CarWithManufacturerDocument)


@pytest.mark.django_db
def test_update_task_loads_the_relations_the_document_selects():
    # bulk_create, so the suite's own signal processor doesn't index these.
    [manufacturer] = Manufacturer.objects.bulk_create(
        [Manufacturer(name="Peugeot", country_code="FR", created=date(1810, 1, 1))]
    )
    [car] = Car.objects.bulk_create([Car(name="508", launched=date(2010, 1, 1), manufacturer=manufacturer)])

    with (
        patch("django_opensearchpy.signals.registry", select_related_registry),
        patch.object(select_related_registry, "update") as update,
    ):
        CelerySignalProcessor.registry_update_task(car.pk, "tests", "Car")

    assert "manufacturer" in update.call_args[0][0]._state.fields_cache


@pytest.mark.django_db
def test_update_task_skips_a_row_deleted_before_it_ran():
    with (
        patch("django_opensearchpy.signals.registry", select_related_registry),
        patch.object(select_related_registry, "update") as update,
    ):
        CelerySignalProcessor.registry_update_task(404, "tests", "Car")

    update.assert_not_called()
