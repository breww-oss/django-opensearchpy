# Modified by Breww, 2026.
from unittest import TestCase
from unittest.mock import Mock

import pytest
from django.core.exceptions import ImproperlyConfigured
from django.test import override_settings

from django_opensearchpy import Index
from django_opensearchpy.documents import DocType
from django_opensearchpy.registries import DocumentRegistry

from .fixtures import WithFixturesMixin
from .models import Car


class DocumentRegistryTestCase(WithFixturesMixin, TestCase):
    def setUp(self):
        self.registry = DocumentRegistry()
        self.index_1 = Index(name="index_1")
        self.index_2 = Index(name="index_2")

        self.doc_a1 = self._generate_doc_mock(self.ModelA, self.index_1)
        self.doc_a2 = self._generate_doc_mock(self.ModelA, self.index_1)
        self.doc_b1 = self._generate_doc_mock(self.ModelB, self.index_2)
        self.doc_c1 = self._generate_doc_mock(self.ModelC, self.index_1)

    def test_empty_registry(self):
        registry = DocumentRegistry()
        self.assertEqual(registry._indices, {})
        self.assertEqual(registry._models, {})

    def test_register(self):
        self.assertEqual(self.registry._models[self.ModelA], set([self.doc_a1, self.doc_a2]))
        self.assertEqual(self.registry._models[self.ModelB], set([self.doc_b1]))

        self.assertEqual(self.registry._indices[self.index_1], set([self.doc_a1, self.doc_a2, self.doc_c1]))
        self.assertEqual(self.registry._indices[self.index_2], set([self.doc_b1]))

    def test_get_models(self):
        self.assertEqual(self.registry.get_models(), set([self.ModelA, self.ModelB, self.ModelC]))

    def test_get_documents(self):
        self.assertEqual(self.registry.get_documents(), set([self.doc_a1, self.doc_a2, self.doc_b1, self.doc_c1]))

    def test_get_documents_by_model(self):
        self.assertEqual(self.registry.get_documents([self.ModelA]), set([self.doc_a1, self.doc_a2]))

    def test_get_documents_by_unregister_model(self):
        ModelC = Mock()
        self.assertFalse(self.registry.get_documents([ModelC]))

    def test_get_indices(self):
        self.assertEqual(self.registry.get_indices(), set([self.index_1, self.index_2]))

    def test_get_indices_by_model(self):
        self.assertEqual(self.registry.get_indices([self.ModelA]), set([self.index_1]))

    def test_get_indices_by_unregister_model(self):
        ModelC = Mock()
        self.assertFalse(self.registry.get_indices([ModelC]))

    def test_update_instance(self):
        doc_a3 = self._generate_doc_mock(self.ModelA, self.index_1, _ignore_signals=True)

        instance = self.ModelA()
        self.registry.update(instance)

        self.assertFalse(doc_a3.update.called)
        self.assertFalse(self.doc_b1.update.called)
        self.doc_a1.update.assert_called_once_with(instance)
        self.doc_a2.update.assert_called_once_with(instance)

    def test_update_related_instances(self):
        doc_d1 = self._generate_doc_mock(self.ModelD, self.index_1, _related_models=[self.ModelE, self.ModelB])
        doc_d2 = self._generate_doc_mock(self.ModelD, self.index_1, _related_models=[self.ModelE])

        instance_e = self.ModelE()
        instance_b = self.ModelB()
        related_instance = self.ModelD()

        doc_d2.get_instances_from_related.return_value = related_instance
        doc_d1.get_instances_from_related.return_value = related_instance
        self.registry.update_related(instance_e)

        doc_d1.get_instances_from_related.assert_called_once_with(instance_e)
        doc_d1.update.assert_called_once_with(related_instance)
        doc_d2.get_instances_from_related.assert_called_once_with(instance_e)
        doc_d2.update.assert_called_once_with(related_instance)

        doc_d1.get_instances_from_related.reset_mock()
        doc_d1.update.reset_mock()
        doc_d2.get_instances_from_related.reset_mock()
        doc_d2.update.reset_mock()

        self.registry.update_related(instance_b)
        doc_d1.get_instances_from_related.assert_called_once_with(instance_b)
        doc_d1.update.assert_called_once_with(related_instance)
        doc_d2.get_instances_from_related.assert_not_called()
        doc_d2.update.assert_not_called()

    def test_update_related_instances_not_defined(self):
        doc_d1 = self._generate_doc_mock(_model=self.ModelD, index=self.index_1, _related_models=[self.ModelE])

        instance = self.ModelE()

        doc_d1.get_instances_from_related.return_value = None
        self.registry.update_related(instance)

        doc_d1.get_instances_from_related.assert_called_once_with(instance)
        doc_d1.update.assert_not_called()

    def test_delete_instance(self):
        doc_a3 = self._generate_doc_mock(self.ModelA, self.index_1, _ignore_signals=True)

        instance = self.ModelA()
        self.registry.delete(instance)

        self.assertFalse(doc_a3.update.called)
        self.assertFalse(self.doc_b1.update.called)
        self.doc_a1.update.assert_called_once_with(instance, action="delete")
        self.doc_a2.update.assert_called_once_with(instance, action="delete")

    def test_autosync(self):
        instance = self.ModelA()
        with override_settings(OPENSEARCH_DSL_AUTOSYNC=False):
            self.registry.update(instance)
        self.assertFalse(self.doc_a1.update.called)


def test_a_document_without_a_django_class_is_reported_clearly():
    class NoDjangoDocument(DocType):
        class Index:
            name = "test_no_django"

    with pytest.raises(ImproperlyConfigured, match="You must declare the Django class"):
        DocumentRegistry().register_document(NoDjangoDocument)


def test_a_documents_own_index_settings_win_over_the_global_ones(settings):
    settings.OPENSEARCH_DSL_INDEX_SETTINGS = {"number_of_replicas": 1, "number_of_shards": 2}

    class ReplicaFreeDocument(DocType):
        class Index:
            name = "test_replica_free"
            settings = {"number_of_replicas": 0}

        class Django:
            model = Car
            fields = ["name"]

    DocumentRegistry().register_document(ReplicaFreeDocument)

    assert ReplicaFreeDocument._index._settings == {"number_of_replicas": 0, "number_of_shards": 2}


def test_documents_declaring_the_same_index_name_share_one_index():
    class CarNameDocument(DocType):
        class Index:
            name = "test_shared_cars"

        class Django:
            model = Car
            fields = ["name"]

    class CarLaunchDocument(DocType):
        class Index:
            name = "test_shared_cars"

        class Django:
            model = Car
            fields = ["launched"]

    registry = DocumentRegistry()
    registry.register_document(CarNameDocument)
    registry.register_document(CarLaunchDocument)

    [index] = registry.get_indices()
    assert CarLaunchDocument._index is index
    assert set(index.to_dict()["mappings"]["properties"]) == {"name", "launched"}


def car_document(name, index_name="test_shared_cars", **index_attrs):
    index = type("Index", (), {"name": index_name, **index_attrs})
    django = type("Django", (), {"model": Car, "fields": ["name"]})
    return type(name, (DocType,), {"Index": index, "Django": django})


def test_a_second_document_on_an_index_keeps_its_settings_aliases_and_analysis(settings):
    settings.OPENSEARCH_DSL_INDEX_SETTINGS = {"number_of_replicas": 1, "number_of_shards": 2}
    registry = DocumentRegistry()
    registry.register_document(car_document("FirstDocument"))
    registry.register_document(
        car_document(
            "SecondDocument",
            settings={"number_of_replicas": 0, "analysis": {"analyzer": {"names": {"tokenizer": "keyword"}}}},
            aliases={"cars": {}},
        )
    )

    [index] = registry.get_indices()
    body = index.to_dict()
    assert body["settings"]["number_of_replicas"] == 0
    assert body["settings"]["number_of_shards"] == 2
    assert body["settings"]["analysis"] == {"analyzer": {"names": {"tokenizer": "keyword"}}}
    assert body["aliases"] == {"cars": {}}


def test_documents_setting_one_index_setting_two_ways_are_reported():
    registry = DocumentRegistry()
    registry.register_document(car_document("OneShardDocument", settings={"number_of_shards": 1}))

    with pytest.raises(ImproperlyConfigured, match="number_of_shards"):
        registry.register_document(car_document("TwoShardDocument", settings={"number_of_shards": 2}))
