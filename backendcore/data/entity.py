"""
Building blocks for a simple data entity: a cached collection keyed by
one field, its field descriptions, and its query form.

A package such as `backendcore.text` defines its configuration and binds
these methods to module-level names, e.g.:

    _texts = Entity(DB, COLLECT, key_fld=TITLE, sort_fld=TITLE)
    fetch_list = _texts.fetch_list
"""
from functools import wraps

import backendcore.data.db_connect as dbc
import backendcore.data.fields as cflds
import backendcore.data.form_filler as ff
from backendcore.data.caching import DataCollection, get_cache
from backendcore.data.fields import CODE, NAME


class Entity:
    """
    CRUD access to one collection through a DataCollection cache. The
    cache is registered on first use (and again after tests clear it).
    """
    def __init__(self, db_nm: str, collect_nm: str,
                 key_fld: str = CODE, sort_fld: str = NAME,
                 cache_nm: str = None):
        self.db_nm = db_nm
        self.collect_nm = collect_nm
        self.key_fld = key_fld
        self.sort_fld = sort_fld
        self.cache_nm = cache_nm or collect_nm

    def cache(self) -> DataCollection:
        if not DataCollection.is_registered(self.cache_nm):
            DataCollection(self.db_nm, self.collect_nm,
                           cache_nm=self.cache_nm,
                           key_fld=self.key_fld,
                           sort_order=dbc.ASC,
                           sort_fld=self.sort_fld,
                           no_id=True)
        return get_cache(self.cache_nm)

    def needs_cache(self, fn):
        """
        Decorator for functions that use this entity's cache directly.
        """
        @wraps(fn)
        def wrapper(*args, **kwargs):
            self.cache()
            return fn(*args, **kwargs)
        return wrapper

    def fetch_list(self) -> list:
        return self.cache().fetch_list()

    def fetch_dict(self) -> dict:
        return self.cache().fetch_dict()

    def fetch_codes(self) -> list:
        """
        The key of every record.
        """
        return self.cache().fetch_keys()

    def fetch_by_key(self, key_val):
        return self.cache().fetch_by_key(key_val)

    def is_valid(self, key_val) -> bool:
        return key_val in self.fetch_dict()

    def get_choices(self) -> dict:
        return self.cache().get_choices()

    def add(self, rec: dict):
        return self.cache().add(rec)

    def delete(self, key_val):
        return self.cache().delete(key_val)

    def update(self, key_val, update_dict: dict, upsert: bool = False):
        return self.cache().update(key_val, update_dict, upsert=upsert)


class FieldSet:
    """
    Accessors for a dict of field descriptions.
    """
    def __init__(self, fields: dict):
        self.fields = fields

    def get_flds(self) -> dict:
        return self.fields

    def get_fld_names(self) -> list:
        return cflds.get_fld_names(self.fields)

    def get_disp_name(self, fld_nm: str) -> dict:
        return cflds.get_disp_name(self.fields, fld_nm)


class Form:
    """
    Accessors for a list of query-form field descriptions.
    """
    def __init__(self, form_flds: list):
        self.form_flds = form_flds

    def get_form(self) -> list:
        return self.form_flds

    def get_form_descr(self):
        """
        For Swagger!
        """
        return ff.get_form_descr(self.form_flds)

    def get_fld_names(self) -> list:
        return ff.get_fld_names(self.form_flds)
