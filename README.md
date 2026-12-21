# Django Elasticsearch DSL

[![CI](https://github.com/django-es/django-elasticsearch-dsl/actions/workflows/ci.yml/badge.svg)](https://github.com/django-es/django-elasticsearch-dsl/actions/workflows/ci.yml)
[![Coverage](https://codecov.io/gh/django-es/django-elasticsearch-dsl/coverage.svg?branch=master)](https://codecov.io/gh/django-es/django-elasticsearch-dsl)
[![PyPI](https://badge.fury.io/py/django-elasticsearch-dsl.svg)](https://pypi.python.org/pypi/django-elasticsearch-dsl)
[![Documentation](https://readthedocs.org/projects/django-elasticsearch-dsl/badge/?version=latest&style=flat)](https://django-elasticsearch-dsl.readthedocs.io/en/latest/)

Django Elasticsearch DSL is a package that allows indexing of django models in elasticsearch.
It is built as a thin wrapper around [elasticsearch-py](https://github.com/elastic/elasticsearch-py)
so you can use all the features developed by the elasticsearch-py team.

You can view the full documentation at https://django-elasticsearch-dsl.readthedocs.io

## Features

- Based on [elasticsearch-py](https://github.com/elastic/elasticsearch-py) so you can make queries with the [Search](http://elasticsearch-dsl.readthedocs.io/en/stable/search_dsl.html) class.
- Django signal receivers on save and delete for keeping Elasticsearch in sync.
- Management commands for creating, deleting, rebuilding and populating indices.
- Elasticsearch auto mapping from django models fields.
- Complex field type support (ObjectField, NestedField).
- Index fast using `parallel` indexing.
- Requirements
  - Django >= 4.2
  - Python 3.9, 3.10, 3.11, 3.12, 3.13

**Elasticsearch Compatibility:**
The library is compatible with all Elasticsearch versions since 5.x
**but you have to use a matching major version:**

- For Elasticsearch 9.0 and later, use the major version 9 (9.x.y) of the library.
- For Elasticsearch 8.0 and later, use the major version 8 (8.x.y) of the library.
- For Elasticsearch 7.0 and later, use the major version 7 (7.x.y) of the library.
- For Elasticsearch 6.0 and later, use the major version 6 (6.x.y) of the library.

```python
# Elasticsearch 9.x
elasticsearch>=9.0.0,<10.0.0

# Elasticsearch 8.x
elasticsearch-dsl>=8.0.0,<9.0.0

# Elasticsearch 7.x
elasticsearch-dsl>=7.0.0,<8.0.0

# Elasticsearch 6.x
elasticsearch-dsl>=6.0.0,<7.0.0
```
