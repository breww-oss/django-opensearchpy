<!-- Modified by Breww, 2026. -->

# Settings

All of these go in your Django settings. Only `OPENSEARCH_DSL` is required.

## `OPENSEARCH_DSL`

**Required.** Your OpenSearch connections, by name. Documents use the one called `default`.

```python
OPENSEARCH_DSL = {
    "default": {
        "hosts": "https://search.example.com:9200",
        "http_auth": ("username", os.environ["OPENSEARCH_PASSWORD"]),
        "ca_certs": "/path/to/ca.pem",
        "timeout": 30,
    },
}
```

Each connection takes the arguments of opensearch-py's `OpenSearch` client. To put a document on another connection, set
`using` in its `Index` class:

```python
class Index:
    name = "cars"
    using = "analytics"
```

The `opensearch_index` command manages aliases through `default` only, so indices on another connection can't be rebuilt
with `--use-alias`.

## `OPENSEARCH_DSL_SIGNAL_PROCESSOR`

Default: `"django_opensearchpy.signals.RealTimeSignalProcessor"`

The class that updates the index when models change. The other built-in choice is
`"django_opensearchpy.signals.CelerySignalProcessor"`. See
[Keeping the index in sync](../guides/syncing.md#choose-a-processor).

## `OPENSEARCH_DSL_AUTOSYNC`

Default: `True`

Set to `False` to turn off automatic updates everywhere, including `queue_bulk_reindex()`'s tasks. The management command
and direct `Document().update()` calls still work.

## `OPENSEARCH_DSL_AUTO_REFRESH`

Default: `True`

Whether each update forces an
[index refresh](https://docs.opensearch.org/latest/api-reference/index-apis/refresh/), which makes the change searchable
immediately. Turn it off to reduce load when a delay of about a second is acceptable. A document can override it with
[`Django.auto_refresh`](../guides/documents.md#options).

## `OPENSEARCH_DSL_INDEX_SETTINGS`

Default: `{}`

[Index settings](https://docs.opensearch.org/latest/install-and-configure/configuring-opensearch/index-settings/) for
every index. A document's own `Index` settings take precedence.

```python
OPENSEARCH_DSL_INDEX_SETTINGS = {"number_of_replicas": 2}
```

## `OPENSEARCH_DSL_PARALLEL`

Default: `False`

Send bulk data to OpenSearch from several threads, using opensearch-py's `parallel_bulk()`. It applies to:

- the management command, where `--parallel` and `--no-parallel` override it
- the Celery processor's tasks
- document deletes from either processor

Some databases, such as SQLite, don't cope well with it. Parallel updates don't send
[`post_index`](../guides/documents.md#react-to-indexing).

## `OPENSEARCH_DSL_CELERY_QUEUE`

Default: `None`

The Celery queue that `CelerySignalProcessor` sends its tasks to. With `None`, Celery's own routing decides.

## `OPENSEARCH_DSL_BULK_REINDEX_CHUNK_SIZE`

Default: `1000`

The most primary keys that one of `CelerySignalProcessor`'s bulk reindex tasks takes. See
[Writes that send no signals](../guides/syncing.md#writes-that-send-no-signals).
