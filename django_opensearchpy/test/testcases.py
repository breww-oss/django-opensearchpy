# Modified by Breww, 2026.
import re

from django.test.utils import captured_stderr
from opensearchpy.connection.connections import connections

from ..registries import registry


def is_opensearch_online(connection_alias="default"):
    """Whether the server behind this ``OPENSEARCH_DSL`` connection answers a ping."""
    with captured_stderr():
        client = connections.get_connection(connection_alias)
        return client.ping()


class OpenSearchTestCase:
    """
    A mixin that gives each test its own empty copy of every registered index, and deletes them afterwards.
    List it before Django's test case class.
    """

    _index_suffixe = "_ded_test"

    def _indices(self):
        # The registry keeps one Index object per name, which every document on that index uses.
        return registry.get_indices()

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
