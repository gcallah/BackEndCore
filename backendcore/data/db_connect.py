"""
This is the interface to our database, whatever our database may be.
"""
import logging
import os
import warnings
from functools import wraps

import pymongo.errors
import sqlalchemy.exc

import backendcore.common.time_fmts as tfmt
import backendcore.data.databases.mongo_connect as mdb
import backendcore.data.databases.sql_connect as sdb

# For now, get the following from mongo:
from backendcore.data.databases.mongo_connect import (  # noqa F401
    DATE,
    DOC_LIMIT,
    MAX_DB_INT,
    USER_DB,
    API_DB,
    GEO_DB,
    HMDA_DB,
    SFA_DB,
    TIME_SERIES_DB,
)

from backendcore.data.databases.sql_connect import (
    SQLITE_MEM,
    SQLITE,
)

REMOTE = "0"
LOCAL = "1"

DESC = -1
NO_SORT = 0
NO_PROJ = []
ASC = 1

SUCCESS = 0
FAILURE = -1

# Databases supported:
MONGO = 'MongoDB'
SQL = 'SQL'
MY_SQL = 'MySQL'

# Testing flags:
LISTS_IN_DB = 'LISTS_IN_DB'
NO_LISTS_REASON = 'NO_LISTS_REASON'
LISTS_IN_DB_DICT = {
    MONGO: '1',
    SQL: '0',
    MY_SQL: '0',
    # SQLite stores lists as JSON:
    SQLITE: '1',
    SQLITE_MEM: '1',
}

# DB messages:
DUP = "Can't add duplicate"

# For now database is a global singleton.
# Maybe one day we will need a... database per thread? I dunno.
database = None
db_type = os.environ.get('DATABASE', MONGO)

MAX_CONNECT_RETRIES = 2

logger = logging.getLogger(__name__)


def _deprecated(old: str, new: str):
    warnings.warn(f'db_connect.{old}() is deprecated; use {new}() instead.',
                  DeprecationWarning, stacklevel=3)


def setup_connection(db_nm: str):
    if os.environ.get("TEST_DB") == "1":
        db_nm = 'test_' + db_nm
    return db_nm


def get_db(db_type):
    """
    Sets up connection to appropriate DB.
    """
    db = None
    logger.info('Connecting to %s database', db_type)
    if db_type == MONGO:
        local = os.environ.get("LOCAL_MONGO", REMOTE) == LOCAL
        db = mdb.MongoDB(local_db=local)
    else:
        db = sdb.SqlDB(variant=db_type)
    os.environ[LISTS_IN_DB] = LISTS_IN_DB_DICT[db_type]
    os.environ[NO_LISTS_REASON] = "DB does not support lists as values"
    return db


def is_connection_error(exc: Exception) -> bool:
    """
    Is `exc` a lost or failed database connection, which a reconnect
    might fix? Anything else (duplicate keys, bad filters, bugs) is not.
    """
    if isinstance(exc, (ConnectionError,
                        pymongo.errors.ConnectionFailure,
                        sqlalchemy.exc.DisconnectionError)):
        return True
    return (isinstance(exc, sqlalchemy.exc.DBAPIError)
            and exc.connection_invalidated)


def needs_db(fn):
    """
    Should be used to decorate any function that directly uses the DB.
    Functions that call functions that use the DB don't need this
    decorator.
    Connection failures are retried, reconnecting between attempts, up
    to MAX_CONNECT_RETRIES times; then ConnectionError is raised.
    Every other exception propagates unchanged on the first attempt.
    """
    @wraps(fn)
    def wrapper(*args, **kwargs):
        global database
        if not database:
            database = get_db(db_type)
        for i in range(MAX_CONNECT_RETRIES):
            try:
                return fn(*args, **kwargs)
            except Exception as e:
                if not is_connection_error(e):
                    raise
                last_err = e
                logger.warning('Database connection error (attempt %d of '
                               '%d): %s', i + 1, MAX_CONNECT_RETRIES, e)
                if i != MAX_CONNECT_RETRIES - 1:
                    database = get_db(db_type)
        raise ConnectionError('Failed to connect to database') from last_err

    return wrapper


def is_valid_id(rec_id):
    return database.is_valid_id(rec_id)


def get_db_id_len():
    if db_type == MONGO:
        return mdb.MongoDB.get_db_id_len()
    else:
        raise NotImplementedError('db len not implemented for this db type.')


@needs_db
def time_str_from_rec(rec):
    return database.time_str_from_rec(rec)


@needs_db
def read_one(db_nm, clct_nm, filters={}, no_id=False):
    """
    Fetch one record that meets filters.
    """
    return database.read_one(db_nm, clct_nm, filters=filters,
                             no_id=no_id)


def fetch_one(db_nm, clct_nm, filters={}, no_id=False):
    """
    Deprecated: use `read_one()`.
    """
    _deprecated('fetch_one', 'read_one')
    return read_one(db_nm, clct_nm, filters=filters, no_id=no_id)


@needs_db
def create_id_filter(_id: str):
    return database.create_id_filter(_id)


# def create_in_filter(fld_nm: str, values: list):
#     return {fld_nm: {'$in': values}}


# def create_exists_filter(fld_nm: str, predicate: bool = True):
#     return {fld_nm: {'$exists': predicate}}


# def create_or_filter(filt1: dict, filt2: dict):
#     return {'$or': [filt1, filt2]}


# def create_and_filter(filt1: dict, filt2: dict):
#     return {'$and': [filt1, filt2]}


@needs_db
def fetch_by_id(db_nm, clct_nm, _id: str, no_id=False):
    """
    Fetch the record identified by _id if it exists.
    We convert the passed in string to an ID for our user.
    """
    return database.fetch_by_id(db_nm, clct_nm, _id, no_id=no_id)


def delete_success(del_obj):
    return del_obj.succeeded()


def num_deleted(del_obj):
    return del_obj.del_count()


@needs_db
def delete(db_nm, clct_nm, filters={}):
    """
    Delete one record that meets filters.
    """
    return database.delete(db_nm, clct_nm, filters=filters)


def del_one(db_nm, clct_nm, filters={}):
    """
    Deprecated: use `delete()`.
    """
    _deprecated('del_one', 'delete')
    return delete(db_nm, clct_nm, filters=filters)


@needs_db
def delete_many(db_nm, clct_nm, filters={}):
    """
    Delete many records that meet filters.
    """
    return database.delete_many(db_nm, clct_nm,
                                filters=filters)


def del_many(db_nm, clct_nm, filters={}):
    """
    Deprecated: use `delete_many()`.
    """
    _deprecated('del_many', 'delete_many')
    return delete_many(db_nm, clct_nm, filters=filters)


@needs_db
def delete_by_id(db_nm, clct_nm, _id: str):
    """
    Delete one record identified by id.
    We convert the passed in string to an ID for our user.
    """
    return database.delete_by_id(db_nm, clct_nm, _id)


def del_by_id(db_nm, clct_nm, _id: str):
    """
    Deprecated: use `delete_by_id()`.
    """
    _deprecated('del_by_id', 'delete_by_id')
    return delete_by_id(db_nm, clct_nm, _id)


@needs_db
def read(
    db_nm: str,
    clct_nm: str,
    sort: int = NO_SORT,
    sort_fld: str = None,
    no_id: bool = False,
    limit: int = None,
    filters: dict = {},
):
    if not database:
        raise ValueError('No database is connected')
    return database.read(
        db_nm,
        clct_nm,
        sort=sort,
        sort_fld=sort_fld,
        no_id=no_id,
        limit=limit,
        filters=filters,
    )


def fetch_all(db_nm, clct_nm, sort=NO_SORT, sort_fld=None,
              no_id=False):
    """
    Deprecated: use `read()`.
    """
    _deprecated('fetch_all', 'read')
    return read(db_nm, clct_nm, sort=sort,
                sort_fld=sort_fld, no_id=no_id)


@needs_db
def select_cursor(db_nm, clct_nm, filters={}, sort=NO_SORT,
                  sort_fld='_id', proj=NO_PROJ, limit=MAX_DB_INT):
    """
    A select that directly returns the db cursor.
    """
    return database.select_cursor(db_nm, clct_nm,
                                  filters=filters,
                                  sort=sort,
                                  sort_fld=sort_fld,
                                  proj=proj,
                                  limit=limit)


@needs_db
def select(db_nm, clct_nm, filters={}, sort=NO_SORT, sort_fld='_id',
           proj=NO_PROJ, limit=DOC_LIMIT, no_id=False, exclude_flds=None):
    """
    Select records from a collection matching filters.
    """
    return database.select(db_nm, clct_nm,
                           filters=filters,
                           sort=sort,
                           sort_fld=sort_fld,
                           proj=proj,
                           limit=limit,
                           no_id=no_id,
                           exclude_flds=exclude_flds)


# def count_documents(db_nm, clct_nm, filters={}):
#     """
#     Counts the documents in a collection, with an optional filter applied.
#     """
#     return database[db_nm][clct_nm].count_documents(filters)


@needs_db
def rename(db_nm: str, clct_nm: str, nm_map: dict):
    """
    Renames specified fields on all documents in a collection.
    """
    return database.rename(db_nm, clct_nm, nm_map)


@needs_db
def create(db_nm: str, clct_nm: str, doc: dict, with_date=False):
    """
    Returns the str() of the inserted ID, or None on failure.
    `with_date=True` adds the current date to any inserted doc.
    """
    if with_date:
        doc[DATE] = str(tfmt.today())
    return database.create(db_nm, clct_nm, doc)


def insert_doc(db_nm: str, clct_nm: str, doc: dict, with_date=False):
    """
    Deprecated: use `create()`.
    """
    _deprecated('insert_doc', 'create')
    return create(db_nm, clct_nm, doc, with_date=with_date)


@needs_db
def add_fld_to_all(db_nm, clct_nm, new_fld, value):
    return database.add_fld_to_all(db_nm, clct_nm, new_fld, value)


@needs_db
def update_fld(db_nm, clct_nm, filters, fld_nm, fld_val):
    """
    This should only be used when we just want to update a single
    field.
    To update more than one field in a doc, use `update`.
    """
    return database.update_fld(db_nm, clct_nm, filters,
                               fld_nm, fld_val)


# @needs_db
# def update_fld_for_many(db_nm, clct_nm, filters, fld_nm, fld_val):
#     """
#     This should only be used when we just want to update a single
#     field in many records.
#     To update more than one field in a doc, use `update`.
#     """
#     collect = get_collect(db_nm, clct_nm)
#     return collect.update_many(filters, {'$set': {fld_nm: fld_val}})


@needs_db
def update(db_nm, clct_nm, filters, update_dict, upsert=False):
    return database.update(db_nm, clct_nm, filters, update_dict, upsert=upsert)


def update_doc(db_nm, clct_nm, filters, update_dict, upsert=False):
    """
    Deprecated: use `update()`.
    """
    _deprecated('update_doc', 'update')
    return update(db_nm, clct_nm, filters, update_dict, upsert)


@needs_db
def upsert(db_nm, clct_nm, filters, update_dict):
    return database.upsert(db_nm, clct_nm, filters, update_dict)


def upsert_doc(db_nm, clct_nm, filters, update_dict):
    """
    Deprecated: use `upsert()`.
    """
    _deprecated('upsert_doc', 'upsert')
    return upsert(db_nm, clct_nm, filters, update_dict)


def update_success(update_obj):
    return update_obj.succeeded()


def num_updated(update_obj):
    return update_obj.mod_count()


# def search_collection(db_nm, clct_nm, fld_nm, regex, active=False):
#     """
#     Searches a collection for occurences of regex in fld_nm.
#     """
#     match_list = []
#     collect = get_collect(db_nm, clct_nm)
#     for doc in collect.find({fld_nm: {"$regex": regex, "$options": 'i'}}):
#         append = True
#         if active:
#             append = doc['active']
#         if append:
#             match_list.append(to_json(doc))
#     return match_list


@needs_db
def append_to_list(db_nm, clct_nm, filter_fld_nm, filter_fld_val,
                   list_nm, new_list_item):
    return database.append_to_list(db_nm,
                                   clct_nm,
                                   filter_fld_nm,
                                   filter_fld_val,
                                   list_nm,
                                   new_list_item)


@needs_db
def delete_from_list(db_nm, clct_nm, filter_fld_nm, filter_fld_val,
                     list_nm, new_list_item):
    """
    Note: This has only been implemented for mongoDB for now.
    """
    return database.delete_from_list(db_nm,
                                     clct_nm,
                                     filter_fld_nm,
                                     filter_fld_val,
                                     list_nm,
                                     new_list_item)


@needs_db
def create_table(table_nm, columns=None, key_fld=None, from_table=False):
    """
    Note: This has only been implemented for SQL for now.
    """
    if from_table:
        return database._create_clct_from_doc(table_nm, columns)
    else:
        return database.create_table(table_nm,
                                     columns=columns,
                                     key_fld=key_fld)
