from datetime import date
from unittest.mock import call, patch

import pytest
from django.apps import apps

from django_opensearchpy import Document
from django_opensearchpy.registries import DocumentRegistry
from django_opensearchpy.signals import CelerySignalProcessor, queue_bulk_reindex
from django_opensearchpy.test import is_opensearch_online

from .models import Car, Manufacturer


@pytest.fixture
def processor():
    # Bypasses __init__, which would connect a second set of handlers to Django's global signals.
    return CelerySignalProcessor.__new__(CelerySignalProcessor)


@pytest.fixture
def active_processor(processor):
    with patch.object(apps.get_app_config("django_opensearchpy"), "signal_processor", processor):
        yield processor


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
        patch.object(CarWithManufacturerDocument, "update") as update,
    ):
        CelerySignalProcessor.registry_update_task(car.pk, "tests", "Car")

    [[indexed]] = update.call_args[0]
    assert "manufacturer" in indexed._state.fields_cache


@pytest.mark.django_db
def test_update_task_skips_a_row_deleted_before_it_ran():
    with (
        patch("django_opensearchpy.signals.registry", select_related_registry),
        patch.object(CarWithManufacturerDocument, "update") as update,
    ):
        CelerySignalProcessor.registry_update_task(404, "tests", "Car")

    update.assert_not_called()


@pytest.mark.django_db
def test_bulk_reindex_queues_every_pk_once_in_chunks_after_commit(active_processor, django_capture_on_commit_callbacks):
    with (
        patch.object(CelerySignalProcessor, "bulk_registry_update_task") as bulk_task,
        django_capture_on_commit_callbacks(execute=True),
    ):
        queue_bulk_reindex(Car, [1, 2, 3, 4, 5], chunk_size=2)
        bulk_task.apply_async.assert_not_called()

    assert bulk_task.apply_async.call_args_list == [
        call(args=([1, 2], "tests", "Car"), kwargs={"related": True}),
        call(args=([3, 4], "tests", "Car"), kwargs={"related": True}),
        call(args=([5], "tests", "Car"), kwargs={"related": True}),
    ]


@pytest.mark.django_db
def test_bulk_task_indexes_the_rows_with_their_selected_relations():
    manufacturer, *_ = Manufacturer.objects.bulk_create(
        [Manufacturer(name="Peugeot", country_code="FR", created=date(1810, 1, 1))]
    )
    cars = Car.objects.bulk_create(
        [Car(name=name, launched=date(2010, 1, 1), manufacturer=manufacturer) for name in ("208", "308", "508")]
    )

    with (
        patch("django_opensearchpy.signals.registry", select_related_registry),
        patch.object(CarWithManufacturerDocument, "update") as update,
    ):
        CelerySignalProcessor.bulk_registry_update_task([cars[0].pk, cars[2].pk], "tests", "Car")

    [queryset] = update.call_args[0]
    assert sorted(car.pk for car in queryset) == [cars[0].pk, cars[2].pk]
    assert all("manufacturer" in car._state.fields_cache for car in queryset)


class ManufacturerCarsDocument(Document):
    class Index:
        name = "test_manufacturer_cars"

    class Django:
        model = Car
        fields = ["launched"]
        related_models = [Manufacturer]

    def get_instances_from_related(self, related_instance):
        return related_instance.car_set.order_by("pk")


related_registry = DocumentRegistry()
related_registry.register_document(ManufacturerCarsDocument)


@pytest.mark.django_db
def test_related_update_reindexes_through_the_bulk_task(active_processor, django_capture_on_commit_callbacks):
    manufacturer, *_ = Manufacturer.objects.bulk_create(
        [Manufacturer(name="Peugeot", country_code="FR", created=date(1810, 1, 1))]
    )
    cars = Car.objects.bulk_create(
        [Car(name=name, launched=date(2010, 1, 1), manufacturer=manufacturer) for name in ("208", "308")]
    )

    with (
        patch("django_opensearchpy.signals.registry", related_registry),
        patch.object(CelerySignalProcessor, "bulk_registry_update_task") as bulk_task,
        django_capture_on_commit_callbacks(execute=True),
    ):
        CelerySignalProcessor.registry_update_related_task(manufacturer.pk, "tests", "Manufacturer")

    bulk_task.apply_async.assert_called_once_with(args=([car.pk for car in cars], "tests", "Car"))


@pytest.mark.django_db
def test_a_bulk_reindex_also_queues_the_documents_that_embed_the_rows(
    active_processor, django_capture_on_commit_callbacks
):
    peugeot, renault = Manufacturer.objects.bulk_create(
        [Manufacturer(name=name, country_code="FR", created=date(1810, 1, 1)) for name in ("Peugeot", "Renault")]
    )
    cars = Car.objects.bulk_create(
        [
            Car(name=name, launched=date(2010, 1, 1), manufacturer=manufacturer)
            for name, manufacturer in (("208", peugeot), ("Clio", renault))
        ]
    )
    bulk_reindex = CelerySignalProcessor.bulk_registry_update_task

    with (
        patch("django_opensearchpy.signals.registry", related_registry),
        patch.object(CelerySignalProcessor, "bulk_registry_update_task") as bulk_task,
        django_capture_on_commit_callbacks(execute=True),
    ):
        bulk_reindex([peugeot.pk, renault.pk], "tests", "Manufacturer", True)

    # One task for the rows that embed either manufacturer, not one per manufacturer.
    bulk_task.apply_async.assert_called_once_with(args=([car.pk for car in cars], "tests", "Car"))


@pytest.mark.django_db
def test_pre_delete_reindexes_related_documents_only_after_commit(active_processor, django_capture_on_commit_callbacks):
    manufacturer, *_ = Manufacturer.objects.bulk_create(
        [Manufacturer(name="Peugeot", country_code="FR", created=date(1810, 1, 1))]
    )
    cars = Car.objects.bulk_create(
        [Car(name=name, launched=date(2010, 1, 1), manufacturer=manufacturer) for name in ("208", "308")]
    )

    with (
        patch("django_opensearchpy.signals.registry", related_registry),
        patch.object(ManufacturerCarsDocument, "update") as update,
        patch.object(CelerySignalProcessor, "bulk_registry_update_task") as bulk_task,
        django_capture_on_commit_callbacks(execute=True),
    ):
        active_processor.handle_pre_delete(sender=Manufacturer, instance=manufacturer)
        bulk_task.apply_async.assert_not_called()

    update.assert_not_called()
    bulk_task.apply_async.assert_called_once_with(args=([car.pk for car in cars], "tests", "Car"))


@pytest.mark.django_db
def test_delete_removes_the_instances_own_documents_after_commit(processor, django_capture_on_commit_callbacks):
    car = Car(pk=7, name="508")

    with (
        patch("django_opensearchpy.signals.registry", select_related_registry),
        patch.object(CelerySignalProcessor, "registry_delete_task") as delete_task,
        django_capture_on_commit_callbacks(execute=True),
    ):
        processor.handle_delete(sender=Car, instance=car)
        delete_task.apply_async.assert_not_called()

    delete_task.apply_async.assert_called_once_with(
        args=(
            "tests.test_celery_signal_processor.CarWithManufacturerDocument",
            [{"_op_type": "delete", "_index": "test_select_related_cars", "_id": 7, "_source": None}],
        )
    )


def test_delete_task_sends_the_actions_to_the_document_it_names():
    actions = [{"_op_type": "delete", "_index": "test_select_related_cars", "_id": 7, "_source": None}]

    with (
        patch("django_opensearchpy.signals.registry", select_related_registry),
        patch.object(CarWithManufacturerDocument, "_bulk") as bulk,
    ):
        CelerySignalProcessor.registry_delete_task(
            "tests.test_celery_signal_processor.CarWithManufacturerDocument", actions
        )

    assert bulk.call_args[0][0] == actions


@pytest.fixture
def cars_index():
    if not is_opensearch_online():
        pytest.skip("Needs an OpenSearch server (--opensearch).")
    index = CarWithManufacturerDocument._index
    index.delete(ignore=[404])
    index.create()
    yield index
    index.delete(ignore=[404])


def test_deleting_a_document_the_index_no_longer_holds_succeeds(cars_index):
    actions = [{"_op_type": "delete", "_index": cars_index._name, "_id": 404, "_source": None}]

    with patch("django_opensearchpy.signals.registry", select_related_registry):
        CelerySignalProcessor.registry_delete_task(
            "tests.test_celery_signal_processor.CarWithManufacturerDocument", actions
        )


@pytest.mark.parametrize("model_name", ["CarProxy", "ElectricCar"])
def test_a_bulk_reindex_of_a_proxy_or_child_updates_the_concrete_models_documents(model_name):
    registry = DocumentRegistry()
    registry._models[Car].add(object)

    with (
        patch("django_opensearchpy.signals.registry", registry),
        patch.object(registry, "update_from_database") as update,
    ):
        CelerySignalProcessor.bulk_registry_update_task([1], "tests", model_name)

    assert [c.args[:2] for c in update.call_args_list] == [(Car, [1])]


def test_a_save_on_another_database_names_it_to_the_task(processor, car_registry):
    car = Car(pk=7, name="508")
    car._state.db = "replica"

    with (
        patch.object(CelerySignalProcessor, "on_commit", staticmethod(lambda func, using: func())),
        patch.object(CelerySignalProcessor, "registry_update_task") as update_task,
        patch.object(CelerySignalProcessor, "registry_update_related_task") as related_task,
    ):
        processor.handle_save(sender=Car, instance=car)

    update_task.apply_async.assert_called_once_with(args=(7, "tests", "Car"), kwargs={"using": "replica"})
    related_task.apply_async.assert_called_once_with(args=(7, "tests", "Car"), kwargs={"using": "replica"})


def test_the_update_task_reads_from_the_database_it_is_given():
    with patch("django_opensearchpy.signals.registry.update_from_database") as update:
        CelerySignalProcessor.registry_update_task(7, "tests", "Car", using="replica")

    assert update.call_args.kwargs["using"] == "replica"


class ReplicaRouter:
    """Sends reads to a replica no test database stands in for, so any read that reaches it raises."""

    def db_for_read(self, model, instance=None, **hints):
        return instance._state.db if instance is not None else "replica"

    def db_for_write(self, model, **hints):
        return "default"


@pytest.mark.django_db
@pytest.mark.parametrize(
    "run_task",
    [
        lambda pk: CelerySignalProcessor.registry_update_related_task(pk, "tests", "Manufacturer"),
        lambda pk: CelerySignalProcessor.bulk_registry_update_task([pk], "tests", "Manufacturer", related=True),
    ],
    ids=["related", "bulk"],
)
def test_related_lookups_read_the_database_the_row_was_written_to(
    active_processor, settings, django_capture_on_commit_callbacks, run_task
):
    manufacturer = Manufacturer(name="Peugeot", country_code="FR", created=date(1810, 1, 1))
    Manufacturer.objects.bulk_create([manufacturer])
    car = Car(name="208", launched=date(2010, 1, 1), manufacturer=manufacturer)
    Car.objects.bulk_create([car])
    settings.DATABASE_ROUTERS = [ReplicaRouter()]

    with (
        patch("django_opensearchpy.signals.registry", related_registry),
        patch.object(CelerySignalProcessor, "queue_bulk_reindex") as queue,
        django_capture_on_commit_callbacks(execute=True),
    ):
        run_task(manufacturer.pk)

    queue.assert_called_once_with(Car, [car.pk], using="default")
