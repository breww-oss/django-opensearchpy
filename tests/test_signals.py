# Modified by Breww, 2026.
from unittest import TestCase
from unittest.mock import Mock, patch

from django_opensearchpy.documents import DocType
from django_opensearchpy.registries import DocumentRegistry, registry
from django_opensearchpy.signals import post_index

from .models import Car


class PostIndexSignalTestCase(TestCase):
    @patch("django_opensearchpy.documents.DocType._get_actions")
    @patch("django_opensearchpy.documents.bulk")
    def test_post_index_signal_sent(self, bulk, get_actions):

        @registry.register_document
        class CarDocument(DocType):
            class Django:
                fields = ["name"]
                model = Car

        bulk.return_value = (1, [])

        # register a mock signal receiver
        mock_receiver = Mock()
        post_index.connect(mock_receiver)
        self.addCleanup(post_index.disconnect, mock_receiver)

        doc = CarDocument()
        car = Car(pk=51, name="Type 57")
        doc.update(car)

        bulk.assert_called_once()

        mock_receiver.assert_called_once_with(
            signal=post_index, sender=CarDocument, instance=doc, actions=list(get_actions()), response=(1, [])
        )


def test_post_index_receivers_get_the_actions_that_were_sent():
    class CarNameDocument(DocType):
        class Index:
            name = "test_car_names"

        class Django:
            fields = ["name"]
            model = Car

    DocumentRegistry().register_document(CarNameDocument)
    received = []

    def receiver(actions, **kwargs):
        received.extend(actions)

    post_index.connect(receiver, sender=CarNameDocument)
    try:
        with patch("django_opensearchpy.documents.bulk", side_effect=lambda client, actions, **kwargs: list(actions)):
            CarNameDocument().update(Car(pk=51, name="Type 57"))
    finally:
        post_index.disconnect(receiver, sender=CarNameDocument)

    assert [action["_id"] for action in received] == [51]
