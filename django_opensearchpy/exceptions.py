# Modified by Breww, 2026.
class DjangoOpenSearchError(Exception):
    pass


# The name before the OpenSearch port, kept for code that catches it.
DjangoElasticsearchDslError = DjangoOpenSearchError


class VariableLookupError(DjangoOpenSearchError):
    pass


class RedeclaredFieldError(DjangoOpenSearchError):
    pass


class ModelFieldNotMappedError(DjangoOpenSearchError):
    pass
