from datetime import date
from io import StringIO

import pytest
from django.core.management import call_command
from opensearchpy.connection.connections import connections

from django_opensearchpy import Document
from django_opensearchpy.management.commands.opensearch_index import Command
from django_opensearchpy.registries import registry
from django_opensearchpy.test import is_opensearch_online

from .documents import AdDocument
from .models import Ad, Car

ALIAS = AdDocument._index._name


@pytest.fixture
def opensearch():
    if not is_opensearch_online():
        pytest.skip("Needs an OpenSearch server (--opensearch).")
    client = connections.get_connection()
    client.indices.delete(index=ALIAS + "*", ignore=[404])
    yield client
    client.indices.delete(index=ALIAS + "*", ignore=[404])


def rebuild(*flags):
    call_command("opensearch_index", "--rebuild", "-f", "--models", "tests.ad", *flags, stdout=StringIO())


def make_ads(*titles):
    # bulk_create, so the suite's own signal processor doesn't index them.
    return Ad.objects.bulk_create([Ad(title=title, description="", url="https://example.com") for title in titles])


def indexed_titles():
    return sorted(hit.title for hit in AdDocument.search().params(size=100).execute())


@pytest.mark.django_db
def test_a_plain_rebuild_of_an_aliased_index_recreates_it(opensearch):
    rebuild("--use-alias")
    rebuild()

    assert opensearch.indices.exists(index=ALIAS)
    mapping = opensearch.indices.get_mapping(index=ALIAS)[ALIAS]["mappings"]["properties"]
    assert mapping["description"]["fields"]["raw"]["type"] == "keyword"


@pytest.mark.django_db
def test_a_second_alias_rebuild_in_one_process_keeps_the_alias(opensearch):
    make_ads("first")
    rebuild("--use-alias")
    rebuild("--use-alias")

    assert {index._name for index in registry.get_indices()} >= {ALIAS}
    assert list(opensearch.indices.get_alias(name=ALIAS)) != []
    assert indexed_titles() == ["first"]


@pytest.mark.django_db
def test_an_alias_rebuild_catches_up_with_writes_made_while_it_populated(opensearch, monkeypatch):
    kept, deleted, excluded = make_ads("kept", "deleted", "excluded")
    rebuild("--use-alias")
    monkeypatch.setattr(AdDocument, "should_index_object", lambda self, ad: ad.title != "hidden")

    update_alias = Command._update_alias

    def write_then_swap(self, *args, **kwargs):
        # Writes the populate already passed, which went to the old index.
        make_ads("added")
        Ad.objects.filter(pk=deleted.pk).delete()
        Ad.objects.filter(pk=kept.pk).update(title="renamed")
        Ad.objects.filter(pk=excluded.pk).update(title="hidden")
        return update_alias(self, *args, **kwargs)

    monkeypatch.setattr(Command, "_update_alias", write_then_swap)
    rebuild("--use-alias")

    assert indexed_titles() == ["added", "renamed"]


@pytest.mark.django_db
def test_the_catch_up_keeps_documents_live_writes_add_while_it_runs(opensearch, monkeypatch):
    make_ads("first")
    pk_batches = Command._pk_batches

    def batches_then_write(doc_instance):
        yield from pk_batches(doc_instance)
        # A row created, and indexed by its own signal, after the catch-up read the table.
        [ad] = make_ads("live")
        AdDocument().update(ad, refresh=True)

    monkeypatch.setattr(Command, "_pk_batches", staticmethod(batches_then_write))
    rebuild("--use-alias")

    assert indexed_titles() == ["first", "live"]


@pytest.mark.django_db
def test_rebuilding_one_models_documents_keeps_the_others_on_the_same_index(opensearch):
    class AdCarDocument(Document):
        class Index:
            name = ALIAS

        class Django:
            model = Car
            fields = ["name"]

        @classmethod
        def generate_id(cls, car):
            return "car-{}".format(car.pk)

    registry.register_document(AdCarDocument)
    [car] = Car.objects.bulk_create([Car(name="508", launched=date(2010, 1, 1))])
    [ad] = make_ads("first")

    rebuild("--use-alias")

    assert opensearch.exists(index=ALIAS, id="car-{}".format(car.pk))
    assert opensearch.exists(index=ALIAS, id=ad.pk)
