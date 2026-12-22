# Testing

## Turn indexing off

Most tests don't need OpenSearch. Turn off automatic updates in your test settings, so saving a model doesn't try to
reach a server:

```python title="settings/test.py"
OPENSEARCH_DSL_AUTOSYNC = False
```

## Test against OpenSearch

Use a server that is only for tests, such as a local container.

Add `OpenSearchTestCase` to the tests that search. Before each test it creates an empty copy of every registered index,
with `_ded_test` added to the name, and it deletes them afterwards. An existing index with
that name is deleted too.

```python
from django.test import TestCase, override_settings
from django_opensearchpy.test import OpenSearchTestCase

from cars.documents import CarDocument
from cars.models import Car


@override_settings(OPENSEARCH_DSL_AUTOSYNC=True)
class CarSearchTests(OpenSearchTestCase, TestCase):
    def test_finds_a_car_by_name(self):
        with self.captureOnCommitCallbacks(execute=True):
            car = Car.objects.create(name="Beetle", color="red", type=Car.Type.SEDAN)

        results = CarDocument.search().query("match", name="beetle").to_queryset()

        self.assertEqual(list(results), [car])
```

Put `OpenSearchTestCase` before Django's class.

### Why `captureOnCommitCallbacks()`?

The index is updated when a transaction commits. Django's `TestCase` wraps each test in a transaction that never
commits, so without this the update never runs. You can instead:

- use `TransactionTestCase`, which commits for real but is slower;
- with pytest-django, use the `django_capture_on_commit_callbacks` fixture in the same way:

```python
import pytest


@pytest.mark.django_db
def test_car_is_indexed(django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        Car.objects.create(name="Beetle", color="red", type=Car.Type.SEDAN)
```

An error while updating the index is logged rather than raised, so if a document is missing, check the test's log
output.

### If a search finds nothing

New documents are searchable only after a refresh. If you've turned off `OPENSEARCH_DSL_AUTO_REFRESH`, refresh the index
before searching:

```python
CarDocument._index.refresh()
```

### Skip tests without a server

```python
from unittest import skipUnless

from django_opensearchpy.test import is_opensearch_online


@skipUnless(is_opensearch_online(), "OpenSearch is not running")
class CarSearchTests(OpenSearchTestCase, TestCase): ...
```

In CI, make sure the server is there, or these tests will be skipped without failing the build.

### Run tests in parallel

Parallel test processes would share the same index names and delete each other's data. Give each process its own server,
or run the search tests in a single process.

## Test with Celery

To run tasks inside the test, set `CELERY_TASK_ALWAYS_EAGER = True`, assuming your Celery app reads Django settings with
the `CELERY_` prefix. You still need to capture the commit callbacks, because that is when tasks are sent.
