# Modified by Breww, 2026.
from django.utils.module_loading import autodiscover_modules

from .documents import Document  # noqa
from .fields import *  # noqa
from .indices import Index  # noqa

__version__ = "10.0.1"


def autodiscover():
    autodiscover_modules("documents")
