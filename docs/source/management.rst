.. Modified by Breww, 2026.

Management Commands
###################

Delete all indices in Elasticsearch or only the indices associate with a model (``--models``):

::

    $ opensearch_index --delete [-f] [--models [app[.model] app[.model] ...]]


Create the indices and their mapping in Elasticsearch:

::

    $ opensearch_index --create [--models [app[.model] app[.model] ...]]

Populate the Elasticsearch mappings with the Django models data (index need to be existing):

::

    $ opensearch_index --populate [--models [app[.model] app[.model] ...]] [--parallel] [--refresh]

Recreate and repopulate the indices:

::

    $ opensearch_index --rebuild [-f] [--models [app[.model] app[.model] ...]] [--parallel] [--refresh]

Recreate and repopulate the indices using aliases:

::

    $ opensearch_index --rebuild --use-alias [--models [app[.model] app[.model] ...]] [--parallel] [--refresh]

Recreate and repopulate the indices using aliases, but not deleting the indices that previously pointed to the aliases:

::

    $ opensearch_index --rebuild --use-alias --use-alias-keep-index [--models [app[.model] app[.model] ...]] [--parallel] [--refresh]
