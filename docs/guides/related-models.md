# Related models

A document can embed data from other models, so one search covers it all. These examples add two models to
[the quickstart's](../quickstart.md) `Car`:

```python title="cars/models.py"
class Manufacturer(models.Model):
    name = models.CharField(max_length=100)
    country_code = models.CharField(max_length=2)


class Car(models.Model):
    # ...
    manufacturer = models.ForeignKey(Manufacturer, null=True, on_delete=models.SET_NULL)


class Ad(models.Model):
    title = models.CharField(max_length=100)
    description = models.TextField()
    car = models.ForeignKey(Car, on_delete=models.CASCADE, related_name="ads")
```

## Embed related data

```python title="cars/documents.py"
from django_opensearchpy import Document, fields
from django_opensearchpy.registries import registry

from .models import Ad, Car, Manufacturer


@registry.register_document
class CarDocument(Document):
    manufacturer = fields.ObjectField(
        properties={
            "name": fields.TextField(),
            "country_code": fields.KeywordField(),
        }
    )
    ads = fields.NestedField(
        properties={
            "pk": fields.IntegerField(),
            "title": fields.TextField(),
            "description": fields.TextField(),
        }
    )

    class Index:
        name = "cars"

    class Django:
        model = Car
        fields = ["name", "color"]
        related_models = [Manufacturer, Ad]
        select_related = ["manufacturer"]

    def get_queryset(self):
        return super().get_queryset().select_related("manufacturer").prefetch_related("ads")

    def get_instances_from_related(self, related_instance):
        if isinstance(related_instance, Manufacturer):
            return related_instance.car_set.all()
        if isinstance(related_instance, Ad):
            return related_instance.car
```

Both field types read a single object or an iterable, including a related manager such as `car.ads`.

- **`ObjectField`** suits a single related object. Given several, OpenSearch flattens them, so a search can match the
  title of one ad and the description of another.
- **`NestedField`** keeps each object separate, which suits lists. It needs a `nested` query:

```python
CarDocument.search().query("nested", path="ads", query={"match": {"ads.title": "bargain"}})
```

Load the relations in `get_queryset()`, as above, or filling the index runs extra queries for every row.

### Reuse the embedded fields

Put the fields in an `InnerDoc` to share them between documents or to compute values with `prepare_` methods:

```python
from opensearchpy import InnerDoc


class ManufacturerInnerDoc(InnerDoc):
    name = fields.TextField()
    label = fields.KeywordField()

    def prepare_label(self, manufacturer):
        return f"{manufacturer.name} ({manufacturer.country_code})"


class CarDocument(Document):
    manufacturer = fields.ObjectField(doc_class=ManufacturerInnerDoc)

    # ...
```

## Reindex when a related model changes

Two things are needed for a change to an `Ad` to update its car's document:

1. List `Ad` in `Django.related_models`.
2. Write `get_instances_from_related()`, which takes the changed instance and returns the row or rows to reindex. Return
   `None` if there are none.

Without the second, the update fails after the commit. The error is logged, not raised, and the document goes stale.

When a related row is deleted, the rows to reindex are found before the delete and reindexed after it commits.

Changes to a many-to-many relation, through `add()`, `remove()`, `set()` or `clear()`, count as a change to the
instance you called them on.

!!! warning "One save can reindex many rows"

    Saving a manufacturer with 50,000 cars reindexes all 50,000, during the request with the real-time processor.
    [Use Celery](syncing.md#use-celery) for relations like that, or leave the model out of `related_models` and reindex
    on your own schedule.

## Moving a row between parents

If an ad moves from one car to another, only the new car is reindexed. By the time the save is handled, the ad no longer
knows its old car. Reindex that one yourself:

```python
from django.db import transaction


def move_ad(ad, new_car):
    old_car_id = ad.car_id
    ad.car = new_car
    ad.save()
    transaction.on_commit(lambda: CarDocument().update_from_database([old_car_id]))
```
