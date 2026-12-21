import os

import django
from django.conf import settings

PROCESSOR_CLASSES = {
    "realtime": "django_elasticsearch_dsl.signals.RealTimeSignalProcessor",
    "celery": "django_elasticsearch_dsl.signals.CelerySignalProcessor",
}


def pytest_addoption(parser):
    group = parser.getgroup("django-elasticsearch-dsl")
    group.addoption(
        "--elasticsearch",
        nargs="?",
        metavar="localhost:9200",
        const="localhost:9200",
        help="Run the integration tests against an Elasticsearch server",
    )
    group.addoption(
        "--signal-processor",
        default="realtime",
        choices=tuple(PROCESSOR_CLASSES),
        help="Which signal processor to configure",
    )
    group.addoption("--elasticsearch-username", help="Username for the Elasticsearch user")
    group.addoption("--elasticsearch-password", help="Password for the Elasticsearch user")
    group.addoption("--elasticsearch-certs-path", help="Path to CA certificates for Elasticsearch")


def pytest_configure(config):
    if config.getoption("elasticsearch"):
        os.environ.setdefault("ELASTICSEARCH_URL", "https://127.0.0.1:9200")
        os.environ.setdefault("ELASTICSEARCH_USERNAME", config.getoption("elasticsearch_username") or "elastic")
        os.environ.setdefault("ELASTICSEARCH_PASSWORD", config.getoption("elasticsearch_password") or "changeme")

    if config.getoption("elasticsearch_certs_path"):
        os.environ.setdefault("ELASTICSEARCH_CERTS_PATH", config.getoption("elasticsearch_certs_path"))

    connection = {
        "hosts": os.environ.get("ELASTICSEARCH_URL", "https://127.0.0.1:9200"),
        "basic_auth": (os.environ.get("ELASTICSEARCH_USERNAME"), os.environ.get("ELASTICSEARCH_PASSWORD")),
    }
    if certs_path := os.environ.get("ELASTICSEARCH_CERTS_PATH"):
        connection["ca_certs"] = certs_path
    else:
        connection["verify_certs"] = False

    settings.configure(
        DEBUG=True,
        USE_TZ=True,
        DATABASES={"default": {"ENGINE": "django.db.backends.sqlite3"}},
        INSTALLED_APPS=[
            "django.contrib.auth",
            "django.contrib.contenttypes",
            "django.contrib.sites",
            "django_elasticsearch_dsl",
            "tests",
        ],
        SITE_ID=1,
        MIDDLEWARE_CLASSES=(),
        ELASTICSEARCH_DSL={"default": connection},
        DEFAULT_AUTO_FIELD="django.db.models.BigAutoField",
        CELERY_BROKER_URL="memory://localhost/",
        CELERY_TASK_ALWAYS_EAGER=True,
        CELERY_EAGER_PROPAGATES_EXCEPTIONS=True,
        ELASTICSEARCH_DSL_SIGNAL_PROCESSOR=PROCESSOR_CLASSES[config.getoption("signal_processor")],
    )
    django.setup()

    from celery import Celery

    app = Celery()
    app.config_from_object("django.conf:settings", namespace="CELERY")
    app.autodiscover_tasks(lambda: settings.INSTALLED_APPS)
