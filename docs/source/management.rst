.. Modified by Breww, 2026.

Management Commands
###################

Delete all indices in OpenSearch or only the indices associate with a model (``--models``):

::

    $ opensearch_index --delete [-f] [--models [app[.model] app[.model] ...]]

With ``--use-alias``, delete the indices an alias points at, rather than an index of that name:

::

    $ opensearch_index --delete --use-alias [-f] [--models [app[.model] app[.model] ...]]


Create the indices and their mapping in OpenSearch:

::

    $ opensearch_index --create [--models [app[.model] app[.model] ...]]

Populate the OpenSearch mappings with the Django models data (index need to be existing):

::

    $ opensearch_index --populate [--models [app[.model] app[.model] ...]] [--parallel | --no-parallel] [--refresh] [--no-count]

The indices are refreshed once, at the end, when ``--refresh`` is given or the document's ``auto_refresh`` is on.
``--no-count`` skips counting each queryset for the progress line, which can be slow on a large table.
``--parallel`` and ``--no-parallel`` override ``OPENSEARCH_DSL_PARALLEL``.

Recreate and repopulate the indices:

::

    $ opensearch_index --rebuild [-f] [--models [app[.model] app[.model] ...]] [--parallel] [--refresh]

The index is empty until the populate finishes, so searches see missing results meanwhile. For a live index, use
``--use-alias``.

Recreate and repopulate the indices using aliases:

::

    $ opensearch_index --rebuild --use-alias [--models [app[.model] app[.model] ...]] [--parallel] [--refresh] [--no-catch-up]

The new indices are built under timestamped names while the alias keeps serving the old ones, and the alias is
swapped over in one step. Writes made during the populate go to the old indices, so once the alias points at the new
ones a catch-up pass reads every row back, a batch at a time, indexes it or deletes its document as the signal
processors would, and deletes the documents of rows deleted meanwhile. Documents live writes add while it runs are
kept. That pass reads the whole table a second time; ``--no-catch-up`` skips it when nothing writes during the rebuild.

With ``--models``, a rebuild repopulates every document on the indices those models use, as the rebuilt index
would otherwise lose the other documents'.

Recreate and repopulate the indices using aliases, but not deleting the indices that previously pointed to the aliases:

::

    $ opensearch_index --rebuild --use-alias --use-alias-keep-index [--models [app[.model] app[.model] ...]] [--parallel] [--refresh]
