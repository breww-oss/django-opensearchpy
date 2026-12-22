<!-- Modified by Breww, 2026. -->

# Quickstart

This page indexes a `Car` model, then searches it. You need a Django project and an OpenSearch server.

If you don't have a server, this starts a throwaway one with security turned off. Don't use it for anything but local
development:

```sh
docker run -d --name opensearch -p 127.0.0.1:9200:9200 \
  -e discovery.type=single-node \
  -e DISABLE_SECURITY_PLUGIN=true \
  -e DISABLE_INSTALL_DEMO_CONFIG=true \
  opensearchproject/opensearch:3
```

## Install and configure

```sh
pip install django-opensearchpy
```

Add `django_opensearchpy` and the connection to your settings. `cars` is the app this page uses as its example; create
it with `python manage.py startapp cars`, or use one of your own.

```python title="settings.py"
INSTALLED_APPS = [
    # ...
    "django_opensearchpy",
    "cars",
]

OPENSEARCH_DSL = {
    "default": {
        "hosts": "http://localhost:9200",
    },
}
```

`OPENSEARCH_DSL` is required. [Settings](reference/settings.md#opensearch_dsl) shows a connection that uses TLS and a
password.

## Declare a document

Take this model:

```python title="cars/models.py"
from django.db import models


class Car(models.Model):
    class Type(models.IntegerChoices):
        SEDAN = 1, "Sedan"
        TRUCK = 2, "Truck"
        SUV = 4, "SUV"

    name = models.CharField(max_length=100)
    color = models.CharField(max_length=30)
    description = models.TextField(blank=True)
    type = models.IntegerField(choices=Type)
```

Create its table:

```sh
python manage.py makemigrations cars
python manage.py migrate
```

Then create a `documents.py` in the same app. django-opensearchpy imports that module from every installed app when Django
starts, so documents declared elsewhere aren't found unless something imports them.

```python title="cars/documents.py"
from django_opensearchpy import Document
from django_opensearchpy.registries import registry

from .models import Car


@registry.register_document
class CarDocument(Document):
    class Index:
        name = "cars"
        settings = {"number_of_shards": 1, "number_of_replicas": 0}

    class Django:
        model = Car
        fields = ["name", "color", "description", "type"]
```

- `Index` names the OpenSearch index and holds its
  [settings](https://docs.opensearch.org/latest/install-and-configure/configuring-opensearch/index-settings/).
- `Django` names the model and the model fields to index. [Documents](guides/documents.md) lists its other options.

## Create and fill the index

```sh
python manage.py opensearch_index --rebuild
```

!!! warning

    `--rebuild` deletes and recreates every registered index, or only some with `--models`. It asks for confirmation first. To rebuild an index that is
    serving searches, use [an alias](guides/indices.md#rebuild-a-live-index).

From now on, saving a car updates the index:

```python
Car.objects.create(
    name="Car one",
    color="red",
    description="A beautiful car",
    type=Car.Type.SEDAN,
)
```

The update is sent when the surrounding transaction commits. Writes that send no signals, such as
`QuerySet.update()`, [need an extra step](guides/syncing.md#writes-that-send-no-signals).

## Search

```python
search = CarDocument.search().query("match", description="beautiful")

for hit in search:
    print(hit.name, hit.color)
```

Hits hold the indexed data, so this doesn't touch the database. If you need model instances, ask for a queryset:

```python
for car in search[:30].to_queryset():
    print(car.name)
```

## Next steps

- Choose how values are indexed: [Fields](guides/fields.md)
- Index data from related models: [Related models](guides/related-models.md)
- Move index updates to Celery: [Keeping the index in sync](guides/syncing.md#use-celery)
- Get your tests working with the index: [Testing](guides/testing.md)
