# Upgrading from 9.x to 10

Version 10 changes when the index is updated and which rows stay in it. No index rebuild is required, though a rebuild
will remove any stale documents 9.x left behind.

## Before you upgrade

You need Python 3.12 or later and Django 5.2 or later.

## With Celery, deploy the workers first

Upgrade the workers before the code that queues tasks. A 9.x worker rejects some version 10 tasks: bulk reindexes that
include related documents, and any task for a database other than the model's usual one.

## Index updates wait for the commit

In 9.x, the real-time processor updated the index during `save()`. Both processors now wait for the transaction to
commit.

**In tests**, a Django `TestCase` never commits, so saves no longer reach the index by themselves. Wrap them in
`captureOnCommitCallbacks(execute=True)`. See [Testing](guides/testing.md#why-captureoncommitcallbacks).

**In your code**, a search inside `transaction.atomic()` won't see rows saved in the same block.

## Failures are logged, not raised

If OpenSearch can't be reached, the save succeeds and Django logs the error. If you caught OpenSearch exceptions around
`save()`, watch the logs instead. See [If OpenSearch is unavailable](guides/syncing.md#if-opensearch-is-unavailable).

## Rows that don't qualify are removed

After a save, a row that `get_queryset()` or `should_index_object()` leaves out has its document deleted. Before, the
document could stay in the index.

Check that your `get_queryset()` isn't narrower than you intend. If it filters rows only to speed up populating, those
rows now leave the index when they're saved.

## Conflicting index settings raise an error

If two documents share an index name and give one setting different values, Django raises `ImproperlyConfigured` at
startup. Make the values match, or set it on one document only.

A document's own index settings now override `OPENSEARCH_DSL_INDEX_SETTINGS`. Before, the global setting won.

## `post_index` can be sent more than once

A large update sends the signal once per batch, each with its own actions and response. If your receiver counts results,
add them up across calls.
