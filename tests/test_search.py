import pytest

from django_opensearchpy.test import is_opensearch_online

from .documents import ArticleWithSlugAsIdDocument
from .models import Article


@pytest.fixture
def slug_index():
    if not is_opensearch_online():
        pytest.skip("Needs an OpenSearch server (--opensearch).")
    index = ArticleWithSlugAsIdDocument._index
    index.delete(ignore=[404])
    index.create()
    yield index
    index.delete(ignore=[404])


@pytest.mark.django_db
def test_to_queryset_finds_the_rows_of_a_document_that_ids_them_by_slug(slug_index):
    # bulk_create, so the suite's own signal processor doesn't index them.
    articles = Article.objects.bulk_create([Article(slug=slug) for slug in ("beta", "alpha", "gamma")])
    ArticleWithSlugAsIdDocument().update(articles, refresh=True)

    search = ArticleWithSlugAsIdDocument.search().query("terms", slug=["gamma", "alpha"])

    assert sorted(article.slug for article in search.to_queryset()) == ["alpha", "gamma"]
