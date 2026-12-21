.. Modified by Breww, 2026.

Contributing
############

We are glad to welcome any contributor.

Report bugs or propose enhancements through  `github bug tracker`_

_`github bug tracker`: https://github.com/breww-oss/django-opensearchpy/issues


If you want to contribute, the code is on github:
https://github.com/breww-oss/django-opensearchpy

Testing
=======

Install the development dependencies with `uv <https://docs.astral.sh/uv/>`_ and run the unit tests::

    $ uv sync
    $ uv run pytest

For integration testing with a running OpenSearch server::

    $ OPENSEARCH_URL=http://127.0.0.1:19200 uv run pytest --opensearch

See ``CONTRIBUTING.md`` for starting a throwaway OpenSearch server.

TODO
====
 
- Add support for --using (use another OpenSearch cluster) in management commands.
- Add management commands for mapping level operations (like update_mapping....).
- Generate ObjectField/NestField properties from a Document class.
- More examples.
- Better ``OpenSearchTestCase`` and documentation for testing


