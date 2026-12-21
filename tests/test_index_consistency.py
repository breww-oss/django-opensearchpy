import logging
from datetime import date
from unittest.mock import patch

import pytest
from django.db import transaction

from django_opensearchpy import Document
from django_opensearchpy.registries import DocumentRegistry
from django_opensearchpy.signals import CelerySignalProcessor, RealTimeSignalProcessor
from django_opensearchpy.test import is_opensearch_online

from .models import Car, CarProxy, ElectricCar, Manufacturer


class VisibleCarDocument(Document):
    class Index:
        name = "test_visible_cars"

    class Django:
        model = Car
        fields = ["name"]

    def get_queryset(self):
        return super().get_queryset().exclude(name="hidden")

    def should_index_object(self, obj):
        return obj.name != "skipped"


class IgnoredCarDocument(Document):
    class Index:
        name = "test_ignored_cars"

    class Django:
        model = Car
        fields = ["name"]
        ignore_signals = True
        related_models = [Manufacturer]

    def get_instances_from_related(self, related_instance):
        return related_instance.car_set.all()


class ManufacturerCarDocument(Document):
    class Index:
        name = "test_manufacturer_cars"

    class Django:
        model = Car
        fields = ["name"]
        related_models = [Manufacturer]

    def get_instances_from_related(self, related_instance):
        return related_instance.car_set.all()


visible_registry = DocumentRegistry()
visible_registry.register_document(VisibleCarDocument)

related_registry = DocumentRegistry()
related_registry.register_document(ManufacturerCarDocument)

ignored_registry = DocumentRegistry()
ignored_registry.register_document(IgnoredCarDocument)


@pytest.fixture
def realtime():
    # Bypasses __init__, which would connect a second set of handlers to Django's global signals.
    processor = RealTimeSignalProcessor.__new__(RealTimeSignalProcessor)
    with patch("django_opensearchpy.signals.registry", visible_registry):
        yield processor


@pytest.fixture
def visible_index():
    if not is_opensearch_online():
        pytest.skip("Needs an OpenSearch server (--opensearch).")
    index = VisibleCarDocument._index
    index.delete(ignore=[404])
    index.create()
    yield index
    index.delete(ignore=[404])


def indexed_names():
    return sorted(hit.name for hit in VisibleCarDocument.search().params(size=100).execute())


def make_car(name):
    # bulk_create, so the suite's own signal processor doesn't index it.
    [car] = Car.objects.bulk_create([Car(name=name, launched=date(2010, 1, 1))])
    return car


@pytest.mark.django_db
def test_a_rolled_back_save_never_reaches_the_index(realtime, django_capture_on_commit_callbacks):
    car = make_car("508")

    with (
        patch.object(visible_registry, "update_from_database") as update,
        django_capture_on_commit_callbacks(execute=True),
    ):
        with pytest.raises(RuntimeError), transaction.atomic():
            realtime.handle_save(sender=Car, instance=car)
            raise RuntimeError

    update.assert_not_called()


@pytest.mark.django_db
@pytest.mark.parametrize(
    "excluded_name", [pytest.param("hidden", id="get_queryset"), pytest.param("skipped", id="should_index_object")]
)
def test_a_row_that_stops_qualifying_leaves_the_index(
    realtime, visible_index, django_capture_on_commit_callbacks, excluded_name
):
    car = make_car("508")
    with django_capture_on_commit_callbacks(execute=True):
        realtime.handle_save(sender=Car, instance=car)
    assert indexed_names() == ["508"]

    Car.objects.filter(pk=car.pk).update(name=excluded_name)
    with django_capture_on_commit_callbacks(execute=True):
        realtime.handle_save(sender=Car, instance=car)

    assert indexed_names() == []


@pytest.mark.django_db
def test_saves_and_deletes_through_a_proxy_reach_the_concrete_models_documents(
    realtime, visible_index, django_capture_on_commit_callbacks
):
    proxy = CarProxy.objects.get(pk=make_car("508").pk)

    with django_capture_on_commit_callbacks(execute=True):
        realtime.handle_save(sender=CarProxy, instance=proxy)
    assert indexed_names() == ["508"]

    with django_capture_on_commit_callbacks(execute=True):
        realtime.handle_delete(sender=CarProxy, instance=proxy)
    assert indexed_names() == []


@pytest.mark.django_db
def test_a_multi_table_childs_save_reaches_its_parents_documents_and_only_the_parents_delete_removes_them(
    realtime, visible_index, django_capture_on_commit_callbacks
):
    child = ElectricCar.objects.create(name="e-208", launched=date(2020, 1, 1))

    with django_capture_on_commit_callbacks(execute=True):
        realtime.handle_save(sender=ElectricCar, instance=child)
    assert indexed_names() == ["e-208"]

    # A delete with keep_parents=True signals only the child: the parent row, and its document, stay.
    with django_capture_on_commit_callbacks(execute=True):
        realtime.handle_delete(sender=ElectricCar, instance=child)
    assert indexed_names() == ["e-208"]

    with django_capture_on_commit_callbacks(execute=True):
        realtime.handle_delete(sender=Car, instance=child.car_ptr)
    assert indexed_names() == []


@pytest.mark.django_db
def test_a_row_saved_then_deleted_in_one_transaction_is_skipped(django_capture_on_commit_callbacks, caplog):
    processor = RealTimeSignalProcessor.__new__(RealTimeSignalProcessor)

    with (
        patch("django_opensearchpy.signals.registry", related_registry),
        patch.object(related_registry, "update_from_database") as update,
        django_capture_on_commit_callbacks(execute=True),
        transaction.atomic(),
    ):
        manufacturer = Manufacturer.objects.create(name="Peugeot", country_code="FR", created=date(1810, 1, 1))
        processor.handle_save(sender=Manufacturer, instance=manufacturer)
        processor.handle_pre_delete(sender=Manufacturer, instance=manufacturer)
        manufacturer.delete()

    assert [r for r in caplog.records if r.levelno >= logging.ERROR] == []
    update.assert_not_called()


@pytest.mark.django_db
def test_a_failing_update_does_not_stop_the_hooks_queued_after_it(realtime, django_capture_on_commit_callbacks):
    car = make_car("508")
    ran = []

    with (
        patch.object(visible_registry, "update_from_database", side_effect=ConnectionError),
        django_capture_on_commit_callbacks(execute=True),
    ):
        realtime.handle_save(sender=Car, instance=car)
        transaction.on_commit(lambda: ran.append(True))

    assert ran == [True]


def test_a_delete_refreshes_the_index_when_the_document_asks():
    actions = [{"_op_type": "delete", "_index": "test_visible_cars", "_id": 1, "_source": None}]

    with (
        patch("django_opensearchpy.signals.registry", visible_registry),
        patch.object(VisibleCarDocument, "_bulk") as bulk,
    ):
        CelerySignalProcessor.registry_delete_task("tests.test_index_consistency.VisibleCarDocument", actions)

    assert bulk.call_args.kwargs["refresh"] is True


@pytest.mark.django_db
def test_documents_that_ignore_signals_are_left_alone(django_capture_on_commit_callbacks):
    processor = CelerySignalProcessor.__new__(CelerySignalProcessor)
    manufacturer = Manufacturer.objects.create(name="Peugeot", country_code="FR", created=date(1810, 1, 1))
    car = make_car("508")
    Car.objects.filter(pk=car.pk).update(manufacturer=manufacturer)
    # Taken before the patch, which replaces it with a mock.
    bulk_reindex = CelerySignalProcessor.bulk_registry_update_task

    with (
        patch("django_opensearchpy.signals.registry", ignored_registry),
        patch.object(IgnoredCarDocument, "update") as update,
        patch.object(CelerySignalProcessor, "registry_delete_task") as delete_task,
        patch.object(CelerySignalProcessor, "bulk_registry_update_task") as bulk_task,
        django_capture_on_commit_callbacks(execute=True),
    ):
        processor.handle_delete(sender=Car, instance=car)
        processor.queue_related_reindex(manufacturer)
        bulk_reindex([car.pk], "tests", "Car")
        RealTimeSignalProcessor.__new__(RealTimeSignalProcessor).handle_save(sender=Car, instance=car)

    update.assert_not_called()
    delete_task.apply_async.assert_not_called()
    bulk_task.apply_async.assert_not_called()


@pytest.mark.django_db
def test_a_row_deleted_while_it_was_indexed_does_not_come_back():
    car = make_car("508")

    def delete_meanwhile(rows, action="index", **kwargs):
        if action == "index":
            # A delete that commits, and whose own task runs, between the read and the write.
            Car.objects.filter(pk=car.pk).delete()

    with patch.object(VisibleCarDocument, "update", side_effect=delete_meanwhile) as update:
        VisibleCarDocument().update_from_database([car.pk])

    [_, (deleted, kwargs)] = [(c.args[0], c.kwargs) for c in update.call_args_list]
    assert [row.pk for row in deleted] == [car.pk]
    assert kwargs["action"] == "delete"
