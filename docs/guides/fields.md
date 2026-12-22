<!-- Modified by Breww, 2026. -->

# Fields

The simplest way to index a model field is to name it in `Django.fields`. Declare a field on the document when you want
a different type, extra options, or a value that isn't a model field.

## Index a different value

`attr` names the attribute to read. This indexes a car's type as `"Sedan"` rather than `1`, using the method Django
adds to every field with choices:

```python title="cars/documents.py"
from django_opensearchpy import Document, fields
from django_opensearchpy.registries import registry

from .models import Car


@registry.register_document
class CarDocument(Document):
    type = fields.KeywordField(attr="get_type_display")

    class Index:
        name = "cars"

    class Django:
        model = Car
        fields = ["name", "color"]
```

A field you declare must not be in `Django.fields` as well.

`attr` can be a dotted path, such as `"manufacturer.name"`. Each part is looked up as a dictionary key, then an
attribute, then a list index, and anything callable is called without arguments. Without `attr`, the field's own name is
used. If part of the path is missing, the value is `None`, unless the field was declared with `required=True`, in which
case `VariableLookupError` is raised.

[Rebuild the index](indices.md) after changing a document's fields.

## Compute a value

For anything `attr` can't express, add a `prepare_<field name>` method:

```python
class CarDocument(Document):
    summary = fields.TextField()

    # ...

    def prepare_summary(self, instance):
        return f"{instance.color} {instance.name}"
```

## Set field options

Fields subclass opensearch-py's DSL fields and take the same options, which are
[OpenSearch's mapping parameters](https://docs.opensearch.org/latest/mappings/mapping-parameters/index/). This field
has a custom analyzer, and a `raw` sub-field for sorting and exact matches:

```python
from opensearchpy import analyzer

html_strip = analyzer(
    "html_strip",
    tokenizer="standard",
    filter=["lowercase", "stop", "snowball"],
    char_filter=["html_strip"],
)


class CarDocument(Document):
    description = fields.TextField(
        analyzer=html_strip,
        fields={"raw": fields.KeywordField()},
    )

    # ...
```

Search the sub-field as `description.raw`, or `description__raw` in a Python keyword argument.

## Default field types

Fields named in `Django.fields` get these types:

| Django field | Document field |
|---|---|
| `CharField`, `TextField`, `EmailField`, `URLField` | `TextField` |
| `SlugField`, `UUIDField`, `FilePathField` | `KeywordField` |
| `AutoField`, `IntegerField`, `PositiveIntegerField` | `IntegerField` |
| `BigAutoField`, `BigIntegerField`, `PositiveBigIntegerField` | `LongField` |
| `SmallIntegerField`, `PositiveSmallIntegerField` | `ShortField` |
| `DecimalField`, `FloatField` | `DoubleField` |
| `BooleanField` | `BooleanField` |
| `DateField`, `DateTimeField` | `DateField` |
| `TimeField` | `TimeField` |
| `FileField`, `ImageField` | `FileField` |

Any other field raises `ModelFieldNotMappedError`. That includes `ForeignKey`, `JSONField` and your own subclasses of
the fields above, as the lookup uses the exact class. Declare those fields on the document, or
[add them to the mapping](#map-a-custom-model-field).

`CharField` becomes full text, which can't be sorted or matched exactly. Declare a `KeywordField` for values such as
status codes.

## Available fields

All are in `django_opensearchpy.fields`.

| Kind | Fields |
|---|---|
| Text | `TextField`, `KeywordField`, `CompletionField`, `SearchAsYouTypeField` |
| Numbers | `ByteField`, `ShortField`, `IntegerField`, `LongField`, `FloatField`, `DoubleField`, `ScaledFloatField` |
| Dates and times | `DateField`, `TimeField` |
| Geography | `GeoPointField`, `GeoShapeField` |
| Other | `BooleanField`, `IpField`, `FileField` |
| Structured | `ObjectField`, `NestedField` |

Most match the OpenSearch type of the same name. The exceptions are:

- `FileField` indexes a file's URL as text, or an empty string when there is no file.
- `TimeField` indexes a time as an ISO 8601 keyword, such as `"09:30:00"`.
- `ScaledFloatField` needs a `scaling_factor`, for example `fields.ScaledFloatField(scaling_factor=100)`.
- `ObjectField` and `NestedField` hold other fields. See [Related models](related-models.md).

### Lists

OpenSearch has no list type: any field can hold several values. Wrap a field in `ListField` when its attribute returns
an iterable that isn't already a list:

```python
class CarDocument(Document):
    tags = fields.ListField(fields.KeywordField(attr="tag_names"))
```

## Map a custom model field

Override `get_model_field_class_to_field_class()` to give your own model field a default type. Copy the dictionary
before changing it, because every document shares it:

```python
class CarDocument(Document):
    # ...

    @classmethod
    def get_model_field_class_to_field_class(cls):
        return {
            **super().get_model_field_class_to_field_class(),
            ColourField: fields.KeywordField,
        }
```

To use an OpenSearch type this package doesn't wrap, combine `DEDField`, which reads values from model instances, with
the opensearch-py field:

```python
from django_opensearchpy.fields import DEDField
from opensearchpy.helpers.field import DateRange


class DateRangeField(DEDField, DateRange):
    pass
```
