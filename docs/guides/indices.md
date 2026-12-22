<!-- Modified by Breww, 2026. -->

# Managing indices

The `opensearch_index` command creates, fills, rebuilds and deletes the indices your documents declare. This page covers
the common jobs; [the command reference](../reference/command.md) lists every option.

## Which command to run

| You want to | Run |
|---|---|
| Set up an index for the first time | `opensearch_index --rebuild` |
| Apply a change to fields, analyzers or settings | `opensearch_index --rebuild --use-alias` |
| Refill an index that already exists | `opensearch_index --populate` |
| Remove an index | `opensearch_index --delete` |

`--populate` writes every row again but removes nothing. Use a rebuild to clear out documents that shouldn't be there.

Changing a document class doesn't change the index in OpenSearch. Rebuild after you deploy a mapping change.

## Rebuild a live index

A plain `--rebuild` deletes the index first, so searches find missing results until it finishes. For an index in use:

```sh
python manage.py opensearch_index --rebuild --use-alias
```

This makes `cars` an alias for a timestamped index, such as `cars-20261222093000000000`:

1. The new index is created and filled while searches carry on using the old one.
2. The alias moves to the new index in one step, and the old index is deleted.
3. A catch-up pass reads every row again. Writes made during step 1 went to the old index, so this applies them to the
   new one and removes documents for rows deleted meanwhile.

Your code keeps using the name `cars`. If `cars` is an ordinary index the first time you run this, the alias replaces it
in one step too.

You need enough disk space for both copies. Until the catch-up finishes, searches can miss changes made during the
rebuild. A row saved at the moment the catch-up is writing it can also be left with the older version, so rebuild at a
quiet time if you can.

!!! warning "No confirmation"

    `--rebuild --use-alias` doesn't ask before it starts, and it deletes the old index once the alias has moved. Add
    `--use-alias-keep-index` to keep it.

    The first time, when `cars` is still an ordinary index, that option can't keep it: the alias needs its name. Take a
    snapshot first if you may need to go back.

If nothing writes to the database during the rebuild, `--no-catch-up` skips step 3 and saves reading the table twice.

### After moving to an alias

- Keep using `--use-alias` for later rebuilds. A plain `--rebuild` deletes the indices behind the alias and creates an
  ordinary index in its place.
- To delete, add `--use-alias` to `--delete`. Without it, the command refuses to delete an alias.

## Rebuild some models only

`--models` takes app labels and models:

```sh
python manage.py opensearch_index --rebuild --use-alias --models cars blog.Article
```

If a chosen index is shared with other models' documents, those are repopulated as well, so nothing is lost.

## Speed up a large index

- Load relations in `get_queryset()` with `select_related()` and `prefetch_related()`. This usually helps most.
- Add `--parallel` to send data to OpenSearch from several threads. Some databases, such as SQLite, don't cope well with
  it.
- Add `--no-count` to skip counting rows for the progress message, which can be slow on a big table.
- Set `Django.queryset_pagination` to change how many rows are read at a time, and sent at a time with `--parallel`.

## Configure an index

`class Index` takes the index `name`, `settings` and `aliases`. To set the same values on every index, such as the
number of replicas, use
[`OPENSEARCH_DSL_INDEX_SETTINGS`](../reference/settings.md#opensearch_dsl_index_settings).

Analyzers used by a document's fields are added to its index for you.

### Use an Index object

To build the index in code, use `Index` as a decorator. It registers the document, so leave out
`registry.register_document`:

```python title="cars/documents.py"
from django_opensearchpy import Document, Index

from .models import Car

cars = Index("cars")
cars.settings(number_of_shards=1, number_of_replicas=0)


@cars.document
class CarDocument(Document):
    class Django:
        model = Car
        fields = ["name", "color"]
```

### Share an index

Documents that declare the same index name share one index. It is created with all of their fields, settings, aliases
and analyzers. If two documents give the same setting different values, Django raises `ImproperlyConfigured` at startup.

!!! warning "Ids must not clash"

    Two models' primary keys usually overlap, and a car and an article that both have the id `1` would overwrite each
    other. Give the documents distinct ids with [`generate_id()`](documents.md#choose-the-document-id), or use separate
    indices.
