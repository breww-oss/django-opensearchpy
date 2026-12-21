import os

import django
import pytest
from django.conf import settings

PROCESSOR_CLASSES = {
    "realtime": "django_opensearchpy.signals.RealTimeSignalProcessor",
    "celery": "django_opensearchpy.signals.CelerySignalProcessor",
}

REGISTRY_MAPPINGS = ("_indices", "_models", "_related_models")

# Nothing listens on the discard port, so without --opensearch the suite never reaches a real
# cluster, such as a development one on localhost:9200.
NO_SERVER_URL = "http://127.0.0.1:9"


def pytest_addoption(parser):
    group = parser.getgroup("django-opensearchpy")
    group.addoption(
        "--opensearch",
        nargs="?",
        metavar="URL",
        const="http://localhost:9200",
        help="Run the integration tests against this OpenSearch server (OPENSEARCH_URL takes precedence)",
    )
    group.addoption(
        "--signal-processor",
        default="realtime",
        choices=tuple(PROCESSOR_CLASSES),
        help="Which signal processor to configure",
    )
    group.addoption("--opensearch-username", help="Username for the OpenSearch user")
    group.addoption("--opensearch-password", help="Password for the OpenSearch user")
    group.addoption("--opensearch-certs-path", help="Path to CA certificates for OpenSearch")


def pytest_configure(config):
    url = NO_SERVER_URL
    if config.getoption("opensearch"):
        url = os.environ.get("OPENSEARCH_URL", config.getoption("opensearch"))

    connection = {"hosts": url}
    username = config.getoption("opensearch_username") or os.environ.get("OPENSEARCH_USERNAME")
    password = config.getoption("opensearch_password") or os.environ.get("OPENSEARCH_PASSWORD")
    if username:
        connection["http_auth"] = (username, password)
    if certs_path := config.getoption("opensearch_certs_path") or os.environ.get("OPENSEARCH_CERTS_PATH"):
        connection["ca_certs"] = certs_path

    settings.configure(
        DEBUG=True,
        USE_TZ=True,
        DATABASES={"default": {"ENGINE": "django.db.backends.sqlite3"}},
        INSTALLED_APPS=[
            "django.contrib.auth",
            "django.contrib.contenttypes",
            "django.contrib.sites",
            "django_opensearchpy",
            "tests",
        ],
        SITE_ID=1,
        OPENSEARCH_DSL={"default": connection},
        DEFAULT_AUTO_FIELD="django.db.models.BigAutoField",
        CELERY_BROKER_URL="memory://localhost/",
        CELERY_TASK_ALWAYS_EAGER=True,
        CELERY_TASK_EAGER_PROPAGATES=True,
        OPENSEARCH_DSL_SIGNAL_PROCESSOR=PROCESSOR_CLASSES[config.getoption("signal_processor")],
    )
    django.setup()

    from celery import Celery

    app = Celery()
    app.config_from_object("django.conf:settings", namespace="CELERY")


@pytest.fixture(autouse=True)
def isolated_registry():
    # Tests register documents in the global registry; left there, they leak into every later test.
    from django_opensearchpy.registries import registry

    saved = {name: {key: set(docs) for key, docs in getattr(registry, name).items()} for name in REGISTRY_MAPPINGS}
    yield
    for name, mapping in saved.items():
        getattr(registry, name).clear()
        getattr(registry, name).update(mapping)
