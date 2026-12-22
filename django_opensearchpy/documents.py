# Modified by Breww, 2026.
from collections import deque
from fnmatch import fnmatch
from functools import partial
from itertools import islice

from django.db import models, router
from opensearchpy import Document as DSLDocument
from opensearchpy.helpers import bulk, parallel_bulk

from .exceptions import ModelFieldNotMappedError
from .fields import (
    BooleanField,
    DateField,
    DEDField,
    DoubleField,
    FileField,
    IntegerField,
    KeywordField,
    LongField,
    ShortField,
    TextField,
    TimeField,
)
from .search import Search
from .signals import post_index

model_field_class_to_field_class = {
    models.AutoField: IntegerField,
    models.BigAutoField: LongField,
    models.BigIntegerField: LongField,
    models.BooleanField: BooleanField,
    models.CharField: TextField,
    models.DateField: DateField,
    models.DateTimeField: DateField,
    models.DecimalField: DoubleField,
    models.EmailField: TextField,
    models.FileField: FileField,
    models.FilePathField: KeywordField,
    models.FloatField: DoubleField,
    models.ImageField: FileField,
    models.IntegerField: IntegerField,
    models.PositiveBigIntegerField: LongField,
    models.PositiveIntegerField: IntegerField,
    models.PositiveSmallIntegerField: ShortField,
    models.SlugField: KeywordField,
    models.SmallIntegerField: ShortField,
    models.TextField: TextField,
    models.TimeField: TimeField,
    models.URLField: TextField,
    models.UUIDField: KeywordField,
}


class DocType(DSLDocument):
    _prepared_fields = []

    def __init__(self, related_instance_to_ignore=None, **kwargs):
        super(DocType, self).__init__(**kwargs)
        self._related_instance_to_ignore = related_instance_to_ignore
        self._prepared_fields = self.init_prepare()

    def __eq__(self, other):
        return id(self) == id(other)

    def __hash__(self):
        return id(self)

    @classmethod
    def _matches(cls, hit):
        """
        Determine which index or indices in a pattern to be used in a hit.
        Overrides DSLDocument _matches function to match indices in a pattern,
        which is needed in case of using aliases. This is needed as the
        document class will not be used to deserialize the documents. The
        documents will have the index set to the concrete index, whereas the
        class refers to the alias.
        """
        return fnmatch(hit.get("_index", ""), cls._index._name + "*")

    @classmethod
    def search(cls, using=None, index=None):
        """
        Return a Search over this document's index, or over ``index`` if given, using the connection ``using``.
        """
        # A document that was never registered has no model, and its hits stay plain documents.
        model = cls.django.model if hasattr(cls, "django") else None
        return Search(using=cls._get_using(using), index=cls._default_index(index), doc_type=[cls], model=model)

    def get_queryset(self):
        """
        Return the queryset that should be indexed by this doc type.
        """
        return self.django.model._default_manager.all()

    def get_indexing_queryset(self):
        """
        Build queryset (iterator) for use by indexing.
        """
        # Always sized: since Django 5.0, iterator() refuses a prefetch_related() queryset without a chunk_size.
        return self.get_queryset().iterator(chunk_size=self.django.queryset_pagination or 2000)

    def init_prepare(self):
        """
        Initialise the data model preparers once here. Extracts the preparers
        from the model and generate a list of callables to avoid doing that
        work on every object instance over.
        """
        index_fields = getattr(self, "_fields", {})
        fields = []
        for name, field in index_fields.items():
            if not isinstance(field, DEDField):
                continue

            if not field._path:
                field._path = [name]

            prep_func = getattr(self, "prepare_%s_with_related" % name, None)
            if prep_func:
                fn = partial(prep_func, related_to_ignore=self._related_instance_to_ignore)
            else:
                prep_func = getattr(self, "prepare_%s" % name, None)
                if prep_func:
                    fn = prep_func
                else:
                    fn = partial(field.get_value_from_instance, field_value_to_ignore=self._related_instance_to_ignore)

            fields.append((name, field, fn))

        return fields

    def prepare(self, instance):
        """
        Take a model instance, and turn it into a dict that can be serialized
        based on the fields defined on this DocType subclass
        """
        data = {name: prep_func(instance) for name, field, prep_func in self._prepared_fields}
        return data

    @classmethod
    def get_model_field_class_to_field_class(cls):
        """
        Returns dict of relationship from model field class to OpenSearch
        field class

        You may want to override this if you have model field class not included
        in model_field_class_to_field_class.
        """
        return model_field_class_to_field_class

    @classmethod
    def to_field(cls, field_name, model_field):
        """
        Returns the OpenSearch field instance appropriate for the model
        field class. This is a good place to hook into if you have more complex
        model field to OpenSearch field logic
        """
        try:
            return cls.get_model_field_class_to_field_class()[model_field.__class__](attr=field_name)
        except KeyError:
            raise ModelFieldNotMappedError("Cannot convert model field {} to an OpenSearch field!".format(field_name))

    def bulk(self, actions, **kwargs):
        if not post_index.has_listeners(self.__class__):
            response = bulk(client=self._get_connection(), actions=actions, **kwargs)
            post_index.send(sender=self.__class__, instance=self, actions=actions, response=response)
            return response

        # bulk() consumes a generator, which would leave the receivers nothing to read. Sent in batches, so the
        # receivers get each batch's actions without a whole table's being held at once.
        size = self.django.queryset_pagination or kwargs.get("chunk_size", 500)
        actions = iter(actions)
        success, errors = 0, 0 if kwargs.get("stats_only") else []
        # The first batch is sent even when empty, so the receivers hear of every update as they always have.
        batch = list(islice(actions, size))
        while True:
            response = bulk(client=self._get_connection(), actions=batch, **kwargs)
            post_index.send(sender=self.__class__, instance=self, actions=batch, response=response)
            success += response[0]
            errors += response[1]
            batch = list(islice(actions, size))
            if not batch:
                break
        return success, errors

    def parallel_bulk(self, actions, **kwargs):
        if self.django.queryset_pagination and "chunk_size" not in kwargs:
            kwargs["chunk_size"] = self.django.queryset_pagination
        bulk_actions = parallel_bulk(client=self._get_connection(), actions=actions, **kwargs)
        # As the `parallel_bulk` is lazy, we need to get it into `deque` to run it instantly
        # See https://discuss.elastic.co/t/helpers-parallel-bulk-in-python-not-working/39498/2
        deque(bulk_actions, maxlen=0)
        # Fake return value to emulate bulk() since we don't have a result yet,
        # the result is currently not used upstream anyway.
        return (1, [])

    @classmethod
    def generate_id(cls, object_instance):
        """
        The default behavior is to use the Django object's pk (id) as the
        OpenSearch index id (_id). If needed, this method can be overloaded
        to change this default behavior.
        """
        return object_instance.pk

    @classmethod
    def get_id_field(cls):
        """
        The model field that holds what generate_id() returns, so search hits can be matched back to their rows
        (Search.to_queryset()). Override it alongside generate_id().
        """
        return "pk"

    def _prepare_action(self, object_instance, action):
        return {
            "_op_type": action,
            "_index": self._index._name,
            "_id": self.generate_id(object_instance),
            "_source": (self.prepare(object_instance) if action != "delete" else None),
        }

    def _get_actions(self, object_list, action):
        for object_instance in object_list:
            if action == "delete" or self.should_index_object(object_instance):
                yield self._prepare_action(object_instance, action)

    def get_actions(self, object_list, action):
        """
        Generate the OpenSearch payload.
        """
        return self._get_actions(object_list, action)

    def _bulk(self, *args, **kwargs):
        """Helper for switching between normal and parallel bulk operation"""
        parallel = kwargs.pop("parallel", False)
        if parallel:
            return self.parallel_bulk(*args, **kwargs)
        else:
            return self.bulk(*args, **kwargs)

    def should_index_object(self, obj):
        """
        Overwriting this method and returning a boolean value
        should determine whether the object should be indexed.
        """
        return True

    def update_from_database(self, pks, using=None, **kwargs):
        """
        Bring the documents of the rows with these primary keys in line with the database ``using`` (by default
        the one the router writes the model to, so a read replica's lag can't be indexed): index the rows
        get_queryset() returns and should_index_object() accepts, and delete the documents of the rest.
        A row that no longer exists is left to the delete signal, which knows its document's id.
        Returns the rows it indexed.
        """
        pks = list(pks)
        model = self.django.model
        using = using or router.db_for_write(model)
        rows = model._base_manager.db_manager(using)
        queryset = self.get_queryset().using(using).filter(pk__in=pks)
        if self.django.select_related:
            queryset = queryset.select_related(*self.django.select_related)

        indexed, excluded = [], []
        for obj in queryset:
            (indexed if self.should_index_object(obj) else excluded).append(obj)
        found = [obj.pk for obj in indexed + excluded]
        excluded.extend(rows.filter(pk__in=pks).exclude(pk__in=found))

        if indexed:
            self.update(indexed, **kwargs)
            # A row deleted between the read and the write would otherwise come back for good: its delete may have
            # already run.
            remaining = set(rows.filter(pk__in=[obj.pk for obj in indexed]).values_list("pk", flat=True))
            deleted = [obj for obj in indexed if obj.pk not in remaining]
            if deleted:
                indexed = [obj for obj in indexed if obj.pk in remaining]
                excluded.extend(deleted)
        if excluded:
            # A row that was never indexed has no document to delete.
            self.update(excluded, action="delete", ignore_status=(404,), **kwargs)
        return indexed

    def update(self, thing, refresh=None, action="index", parallel=False, **kwargs):
        """
        Update each document in OpenSearch for a model, iterable of models or queryset
        """
        if refresh is not None:
            kwargs["refresh"] = refresh
        elif self.django.auto_refresh:
            kwargs["refresh"] = self.django.auto_refresh

        if isinstance(thing, models.Model):
            object_list = [thing]
        else:
            object_list = thing

        return self._bulk(self._get_actions(object_list, action), parallel=parallel, **kwargs)


# Alias of DocType. Need to remove DocType in 7.x
Document = DocType
