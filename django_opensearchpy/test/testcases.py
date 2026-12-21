# Modified by Breww, 2026.
import re

from django.test.utils import captured_stderr
from opensearchpy.connection.connections import connections

from ..registries import registry


def is_opensearch_online(connection_alias="default"):
    with captured_stderr():
        client = connections.get_connection(connection_alias)
        return client.ping()


class OpenSearchTestCase:
    _index_suffixe = "_ded_test"

    def _indices(self):
        # Each Index object once: documents usually share theirs with the registry, and a second suffix would
        # leave the documents writing to an index that was never created.
        return {*registry.get_indices(), *(doc._index for doc in registry.get_documents())}

    def setUp(self):
        for index in self._indices():
            index._name += self._index_suffixe
            index.delete(ignore=[404, 400])
            index.create()

        super().setUp()

    def tearDown(self):
        pattern = re.compile(self._index_suffixe + "$")

        for index in self._indices():
            index.delete(ignore=[404, 400])
            index._name = pattern.sub("", index._name)

        super().tearDown()


# The names before the OpenSearch port, kept for test suites that use them.
is_es_online = is_opensearch_online
ESTestCase = OpenSearchTestCase
