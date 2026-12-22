# Python API

Generated from the source. The guides explain how the pieces fit together.

## Documents

::: django_opensearchpy.documents.DocType
    options:
      heading: Document
      toc_label: Document
      members:
        - search
        - get_queryset
        - get_indexing_queryset
        - should_index_object
        - prepare
        - generate_id
        - get_id_field
        - get_model_field_class_to_field_class
        - to_field
        - update
        - update_from_database

Import it as `django_opensearchpy.Document`. You can also define
[`get_instances_from_related()`](../guides/related-models.md#reindex-when-a-related-model-changes) and
[`prepare_<field name>()`](../guides/fields.md#compute-a-value) on a document.

## Search

::: django_opensearchpy.search.Search
    options:
      members:
        - to_queryset
        - filter_queryset

## Registry

Import the shared instance with `from django_opensearchpy.registries import registry`.

::: django_opensearchpy.registries.DocumentRegistry
    options:
      members:
        - register_document
        - get_documents
        - get_models
        - get_indices
        - get_related_documents

## Signals

`django_opensearchpy.signals.post_index` is sent after documents are indexed. See
[React to indexing](../guides/documents.md#react-to-indexing).

::: django_opensearchpy.signals.queue_bulk_reindex

::: django_opensearchpy.signals.RealTimeSignalProcessor
    options:
      members: false

::: django_opensearchpy.signals.CelerySignalProcessor
    options:
      members:
        - get_task_options

## Testing

::: django_opensearchpy.test.testcases.OpenSearchTestCase
    options:
      members: false

::: django_opensearchpy.test.testcases.is_opensearch_online

## Exceptions

All are in `django_opensearchpy.exceptions` and subclass `DjangoOpenSearchError`.

| Exception | Raised when |
|---|---|
| `ModelFieldNotMappedError` | A field in `Django.fields` has no [default type](../guides/fields.md#default-field-types). |
| `RedeclaredFieldError` | A field is both declared on the document and listed in `Django.fields`. |
| `VariableLookupError` | A `required` field's `attr` path can't be followed. |

Configuration mistakes, such as a document without a `Django` class, raise Django's `ImproperlyConfigured`.
