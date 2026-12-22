# Searching

`CarDocument.search()` returns an opensearch-py `Search` for that document's index. Its queries, filters, sorting,
aggregations and highlighting all work as they do in opensearch-py, whose
[DSL guide](https://github.com/opensearch-project/opensearch-py/blob/main/guides/dsl.md) covers them.

```python
search = CarDocument.search().query("match", description="beautiful").filter("term", type="Sedan")

for hit in search:
    print(hit.meta.id, hit.meta.score, hit.name)
```

This assumes `type` is [a `KeywordField` holding the label](fields.md#index-a-different-value).

Each method returns a new `Search`, and nothing is sent until you iterate or call `execute()`. Hits are `CarDocument`
instances built from the index, so reading them doesn't query the database.

!!! note "`term` and text fields"

    `term` looks for an exact value, but a `TextField` is broken into lowercase words when indexed. A `term` filter for
    `"Sedan"` needs a `KeywordField`; on a `TextField` it finds nothing. Use `match` for text.

## Page through results

OpenSearch returns 10 hits unless you ask for more. Slice the search to choose which:

```python
first_page = search[:30]
second_page = search[30:60]
```

By default OpenSearch refuses to go past the first 10,000 hits this way. To read everything, use `search.scan()`,
which ignores ordering.

## Get a queryset

`to_queryset()` runs the search and returns a queryset of the matching rows, in the search's order:

```python
cars = search[:30].to_queryset()
```

!!! warning "Slice before you convert"

    The queryset holds only the rows for the hits that came back, so without a slice you get at most 10.

This costs one database query as well as the search. A row deleted since it was indexed is left out, so you may get
fewer rows than hits.

Pass `keep_order=False` if you don't need the search's order. To start from your own queryset, use `filter_queryset()`:

```python
cars = search[:30].filter_queryset(Car.objects.select_related("manufacturer"))
```

If the document [overrides its id](documents.md#choose-the-document-id), both methods need `get_id_field()`.
