# Modified by Breww, 2026.
from collections import defaultdict
from copy import deepcopy
from itertools import chain

from django.core.exceptions import ImproperlyConfigured, ObjectDoesNotExist
from django.db.models import Model, QuerySet
from opensearchpy import Index as DSLIndex
from opensearchpy.helpers.utils import AttrDict

from django_opensearchpy.exceptions import RedeclaredFieldError

from .apps import DEDConfig


class DocumentRegistry:
    """
    Registry of models classes to a set of Document classes.
    """

    def __init__(self):
        self._indices = defaultdict(set)
        self._models = defaultdict(set)
        self._related_models = defaultdict(set)

    def register(self, index, doc_class):
        """Register the model with the registry"""
        self._models[doc_class.django.model].add(doc_class)

        for related in doc_class.django.related_models:
            self._related_models[related].add(doc_class.django.model)

        for idx, docs in self._indices.items():
            if index._name == idx._name:
                if index is not idx:
                    # One Index object per name, so the index is created with every document's mapping and a
                    # rename (tests, --use-alias) moves all of them.
                    DSLIndex.document(idx, doc_class)
                    idx._settings = {**index._settings, **idx._settings}
                    doc_class._index = idx
                docs.add(doc_class)
                return

        self._indices[index].add(doc_class)

    def register_document(self, document):
        django_meta = getattr(document, "Django", None)
        # Raise error if Django class can not be found
        if not django_meta:
            message = "You must declare the Django class inside {}".format(document.__name__)
            raise ImproperlyConfigured(message)

        # Keep all django related attribute in a django_attr AttrDict
        data = {"model": getattr(document.Django, "model")}
        django_attr = AttrDict(data)

        if not django_attr.model:
            raise ImproperlyConfigured("You must specify the django model")

        # Add The model fields into the OpenSearch mapping
        model_field_names = getattr(document.Django, "fields", [])
        mapping_fields = document._doc_type.mapping.properties.properties.to_dict().keys()

        for field_name in model_field_names:
            if field_name in mapping_fields:
                raise RedeclaredFieldError(
                    "You cannot redeclare the field named '{}' on {}".format(field_name, document.__name__)
                )

            django_field = django_attr.model._meta.get_field(field_name)

            field_instance = document.to_field(field_name, django_field)
            document._doc_type.mapping.field(field_name, field_instance)

        django_attr.ignore_signals = getattr(django_meta, "ignore_signals", False)
        django_attr.auto_refresh = getattr(django_meta, "auto_refresh", DEDConfig.auto_refresh_enabled())
        django_attr.related_models = getattr(django_meta, "related_models", [])
        django_attr.queryset_pagination = getattr(django_meta, "queryset_pagination", None)
        django_attr.select_related = list(getattr(django_meta, "select_related", []))

        # Add django attribute in the document class with all the django attribute
        setattr(document, "django", django_attr)

        # Set the fields of the mappings
        fields = document._doc_type.mapping.properties.properties.to_dict()
        setattr(document, "_fields", fields)

        # The global settings are defaults: settings the document's index declares win.
        default_index_settings = deepcopy(DEDConfig.default_index_settings())
        document._index._settings = {**default_index_settings, **document._index._settings}

        # Register the document and index class to our registry
        self.register(index=document._index, doc_class=document)

        return document

    @staticmethod
    def _matching(model, registered):
        """
        The models in ``registered`` that a ``model`` instance's signals stand for: the model itself, the
        concrete model of a proxy, the parents of a multi-table child, and proxies of any of those.
        """
        concrete = model._meta.concrete_model
        family = {concrete, *concrete._meta.get_parent_list()}
        return [candidate for candidate in registered if candidate._meta.concrete_model in family]

    def get_indexed_models(self, model):
        """The registered models whose documents a save or delete of a ``model`` instance changes."""
        return self._matching(model, self._models)

    def get_related_models(self, model):
        """The models listed in some document's related_models that a ``model`` instance stands for."""
        return self._matching(model, self._related_models)

    def get_related_documents(self, instance):
        """
        The Document classes that list ``instance``'s model in their ``Django.related_models``.
        """
        seen = set()
        for related_model in self.get_related_models(type(instance)):
            for model in self._related_models[related_model]:
                for doc in self._models[model]:
                    if related_model in doc.django.related_models and doc not in seen:
                        seen.add(doc)
                        yield doc

    # Upstream's name, kept for code that already calls it.
    _get_related_doc = get_related_documents

    def update_related(self, instance, **kwargs):
        """
        Update docs that have related_models.
        """
        if not DEDConfig.autosync_enabled():
            return

        for doc in self.get_related_documents(instance):
            if doc.django.ignore_signals:
                continue
            doc_instance = doc()
            try:
                related = doc_instance.get_instances_from_related(instance)
            except ObjectDoesNotExist:
                related = None

            if related is not None:
                doc_instance.update(related, **kwargs)

    def delete_related(self, instance, **kwargs):
        """
        Remove `instance` from related models.
        """
        if not DEDConfig.autosync_enabled():
            return

        for doc in self.get_related_documents(instance):
            if doc.django.ignore_signals:
                continue
            doc_instance = doc(related_instance_to_ignore=instance)
            try:
                related = doc_instance.get_instances_from_related(instance)
            except ObjectDoesNotExist:
                related = None

            if related is not None:
                doc_instance.update(related, **kwargs)

    def update(self, instance, **kwargs):
        """
        Update all the OpenSearch documents attached to this model (if their
        ignore_signals flag allows it)
        """
        if not DEDConfig.autosync_enabled():
            return

        for model in self.get_indexed_models(type(instance)):
            for doc in self._models[model]:
                if not doc.django.ignore_signals:
                    doc().update(instance, **kwargs)

    def update_from_database(self, model, pks, **kwargs):
        """
        Bring the documents of ``model``'s rows with these primary keys in line with the database, for every
        document whose ignore_signals allows it. See DocType.update_from_database().
        """
        if not DEDConfig.autosync_enabled():
            return

        for doc in self._models.get(model, ()):
            if not doc.django.ignore_signals:
                doc().update_from_database(pks, **kwargs)

    def get_related_rows(self, instance):
        """
        The rows whose documents embed ``instance`` through related_models, as {model: [pk, ...]}, for the
        documents whose ignore_signals allows it.
        """
        rows = defaultdict(dict)
        for doc in self.get_related_documents(instance):
            if doc.django.ignore_signals:
                continue
            try:
                related = doc().get_instances_from_related(instance)
            except ObjectDoesNotExist:
                continue

            if related is None:
                continue
            if isinstance(related, Model):
                pks = [related.pk]
            elif isinstance(related, QuerySet):
                pks = related.values_list("pk", flat=True)
            else:
                pks = [obj.pk for obj in related]
            rows[doc.django.model].update(dict.fromkeys(pks))
        return {model: list(pks) for model, pks in rows.items()}

    def delete(self, instance, **kwargs):
        """
        Delete all the OpenSearch documents attached to this model (if their
        ignore_signals flag allows it)
        """
        self.update(instance, action="delete", **kwargs)

    def get_documents(self, models=None):
        """
        Get all documents in the registry or the documents for a list of models
        """
        if models is not None:
            return set(chain.from_iterable(self._models[model] for model in models if model in self._models))
        return set(chain.from_iterable(self._indices.values()))

    def get_models(self):
        """
        Get all models in the registry
        """
        return set(self._models.keys())

    def get_indices(self, models=None):
        """
        Get all indices in the registry or the indices for a list of models
        """
        if models is not None:
            return set(indice for indice, docs in self._indices.items() for doc in docs if doc.django.model in models)

        return set(self._indices.keys())

    def __contains__(self, model):
        """
        Checks that model is in registry
        """
        return model in self._models or model in self._related_models


registry = DocumentRegistry()
