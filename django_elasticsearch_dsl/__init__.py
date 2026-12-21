import django
from django.utils.module_loading import autodiscover_modules

from .documents import Document  # noqa
from .fields import *  # noqa
from .indices import Index  # noqa

__version__ = "7.1.1"


def autodiscover():
    autodiscover_modules("documents")
