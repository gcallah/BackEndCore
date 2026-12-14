"""
This module tests our code for database connectivity.
Driver calls are mocked on whichever driver DATABASE selects.
"""
import random

from unittest.mock import patch
import os

import pymongo.errors
import pytest
import sqlalchemy.exc

import backendcore.data.db_connect as dbc

TEST_DB = 'test_db'
TEST_COLLECT = 'test_collect'

DEF_FLD = 'fld0'
DEF_VAL = 'def_val'

DEF_PAIR = {DEF_FLD: DEF_VAL}

RET_CONST = 17

LIST_FLD = 'a_list'

NEW_FLD = 'fld1'
NEW_VAL = 'flooby!'

BAD_VAL = "Scooby-dooby-doo!"

BIG_INT = 10**32

DBS_LOC = 'backendcore.data.databases'
MONGO_DB_LOC = f'{DBS_LOC}.mongo_connect'
MONGO_DB_OBJ = f'{MONGO_DB_LOC}.MongoDB'
SQL_DB_LOC = f'{DBS_LOC}.sql_connect'
SQL_DB_OBJ = f'{SQL_DB_LOC}.SqlDB'

# Mock whichever driver class dbc.get_db() will instantiate:
# MongoDB for MONGO, SqlDB for everything else (SQL, sqlite, sqlite_mem).
db_type = os.environ.get('DATABASE', dbc.MONGO)
DB_OBJ = MONGO_DB_OBJ if db_type == dbc.MONGO else SQL_DB_OBJ


def rand_fld_val():
    """
    We should only get a duplicate every billion or so tests.
    """
    return str(random.randint(0, BIG_INT))


@patch(f'{DB_OBJ}.read_one', autospec=True, return_value={})
def test_read_one_no_filter(mock_read_one):
    """
    Tests that a fetch with no filter retrieves the rec we inserted
    in the fixture.
    """
    rec = dbc.read_one(TEST_DB, TEST_COLLECT, filters={})
    assert rec is not None


@patch(f'{DB_OBJ}.read_one', autospec=True, return_value=None)
def test_read_one_bad_filter(mock_read_one):
    """
    Tests that a fetch with a bad filter fails.
    """
    rec = dbc.read_one(TEST_DB, TEST_COLLECT, filters={DEF_FLD: BAD_VAL})
    assert rec is None


@patch(f'{DB_OBJ}.read_one', autospec=True, return_value={})
def test_read_one_good_filter(mock_read_one):
    """
    Tests that a fetch with a good filter works.
    """
    rec = dbc.read_one(TEST_DB, TEST_COLLECT, filters=DEF_PAIR)
    assert rec is not None


@patch(f'{DB_OBJ}.read', autospec=True, return_value={})
def test_read(mock_read_one):
    """
    Tests that a fetch with a good filter works.
    """
    rec = dbc.read(TEST_DB, TEST_COLLECT)
    assert rec is not None


@patch(f'{DB_OBJ}.read', autospec=True, return_value={})
def test_read_good_limit(mock_read_one):
    """
    Tests that a fetch with a limit.
    """
    rec = dbc.read(TEST_DB, TEST_COLLECT, limit=5)
    assert rec is not None


@patch(f'{DB_OBJ}.fetch_by_id', autospec=True, return_value={})
def test_fetch_by_id(mock_fetch_by_id):
    ret = dbc.fetch_by_id(TEST_DB, TEST_COLLECT, {'any': 'vals'})
    assert ret is not None


@patch(f'{DB_OBJ}.delete_by_id', autospec=True,
       return_value='Not none')
def test_delete_by_id(mock_delete_by_id):
    assert dbc.delete_by_id(TEST_DB, TEST_COLLECT, 'some id') is not None


@patch(f'{DB_OBJ}.update_fld', autospec=True, return_value=RET_CONST)
def test_update_fld(a_doc):
    assert dbc.update_fld(TEST_DB, TEST_COLLECT,
                          DEF_PAIR, DEF_FLD,
                          'Any value') == RET_CONST


@patch(f'{DB_OBJ}.update', autospec=True, return_value=RET_CONST)
def test_update(mock_update):
    """
    Just testing we get back the return of the installed db.
    """
    ret = dbc.update(TEST_DB, TEST_COLLECT, {}, {})
    assert ret == RET_CONST


@patch(f'{DB_OBJ}.upsert', autospec=True, return_value=RET_CONST)
def test_upsert(mock_upsert):
    """
    Just testing we get back the return of the installed db.
    """
    ret = dbc.upsert(TEST_DB, TEST_COLLECT, {}, {})
    assert ret == RET_CONST


@pytest.mark.skip('Update success must be re-written before testing.')
def test_update_success(a_doc):
    """
    Make sure that updated one can properly detect if a record has been
    updated.
    """
    result = dbc.update(TEST_DB, TEST_COLLECT, DEF_PAIR, DEF_PAIR)
    assert dbc.update_success(result)


@pytest.mark.skip('Update success must be re-written before testing.')
def test_update_no_success(a_doc):
    """
    Make sure that updated one can properly detect if a record has not been
    updated.
    """
    result = dbc.update(TEST_DB, TEST_COLLECT,
                        {DEF_FLD: BAD_VAL}, DEF_PAIR)
    assert not dbc.update_success(result)


@pytest.mark.skip('Update success must be re-written before testing.')
def test_num_updated_single(a_doc):
    """
    Make sure that num_updated can properly detect if a single record has been
    updated.
    """
    result = dbc.update(TEST_DB, TEST_COLLECT, DEF_PAIR,
                        {DEF_FLD: 'new val'})
    assert dbc.num_updated(result) == 1


@pytest.mark.skip('num updated must be re-written before testing.')
def test_num_updated_multiple(some_docs):
    """
    Make sure that num_updated can properly detect if several records have been
    updated.
    """
    result = dbc.update_fld_for_many(TEST_DB, TEST_COLLECT, {},
                                     'new field', 'new val')
    assert dbc.num_updated(result) > 1


@pytest.mark.skip('num updated must be re-written before testing.')
def test_num_updated_none(a_doc):
    """
    Make sure that num_updated can properly detect if no records have been
    updated.
    """
    result = dbc.update(TEST_DB, TEST_COLLECT, {DEF_FLD: BAD_VAL},
                        DEF_PAIR)
    assert dbc.num_updated(result) == 0


@patch(f'{DB_OBJ}.select', autospec=True, return_value={})
def test_select(mock_select):
    recs = dbc.select(TEST_DB, TEST_COLLECT, filters={})
    assert isinstance(recs, dict)


@patch(f'{DB_OBJ}.delete', autospec=True,
       return_value='Not none')
def test_delete(mock_delete):
    assert dbc.delete(TEST_DB, TEST_COLLECT) is not None


@patch(f'{DB_OBJ}.delete_many', autospec=True,
       return_value='Not none')
def test_delete_many(mock_delete_many):
    """
    Make sure deleting many docs leaves none behind.
    """
    assert dbc.delete_many(TEST_DB, TEST_COLLECT) is not None


@pytest.mark.skip('Delete result tests will await rewrite of their functions.')
def test_delete_success(a_doc):
    """
    Make sure that deleted one can properly detect if a record has been
    deleted.
    """
    result = dbc.delete(TEST_DB, TEST_COLLECT, filters=DEF_PAIR)
    assert dbc.delete_success(result)


@pytest.mark.skip('Delete result tests will await rewrite of their functions.')
def test_delete_no_success(a_doc):
    """
    Make sure that deleted one can properly detect if a record has not been
    deleted.
    """
    result = dbc.delete(TEST_DB, TEST_COLLECT, filters={DEF_FLD: BAD_VAL})
    assert not dbc.delete_success(result)


@pytest.mark.skip('Delete result tests will await rewrite of their functions.')
def test_num_deleted_single(a_doc):
    """
    Make sure that num_deleted can properly detect if a single record has been
    deleted.
    """
    result = dbc.delete(TEST_DB, TEST_COLLECT, filters=DEF_PAIR)
    assert dbc.num_deleted(result) == 1


@pytest.mark.skip('Delete result tests will await rewrite of their functions.')
def test_num_deleted_multiple(some_docs):
    """
    Make sure that num_deleted can properly detect if several records have been
    deleted.
    """
    result = dbc.delete_many(TEST_DB, TEST_COLLECT, filters={})
    assert dbc.num_deleted(result) > 1


@pytest.mark.skip('Delete result tests will await rewrite of their functions.')
def test_num_deleted_none(a_doc):
    """
    Make sure that num_deleted can properly detect if no records have been
    deleted.
    """
    result = dbc.delete(TEST_DB, TEST_COLLECT, filters={DEF_FLD: BAD_VAL})
    assert dbc.num_deleted(result) == 0


@patch(f'{DB_OBJ}.add_fld_to_all', autospec=True, return_value=RET_CONST)
def test_add_fld_to_all(mock_add_fld_to_all):
    """
    Testing updating all records with some new field.
    """
    ret = dbc.add_fld_to_all(TEST_DB, TEST_COLLECT, NEW_FLD, NEW_VAL)
    assert ret == RET_CONST


@patch(f'{DB_OBJ}.append_to_list', autospec=True, return_value=RET_CONST)
def test_append_to_list(mock_append_to_list):
    """
    Test appending to an interior doc list.
    """
    assert dbc.append_to_list(TEST_DB, TEST_COLLECT, 'any fld', 'any val',
                              'any list', 'any list val') == RET_CONST


@patch(f'{DB_OBJ}.delete_from_list', autospec=True, return_value=RET_CONST)
def test_delete_from_list(mock_delete_from_list):
    """
    Test appending to an interior doc list.
    """
    assert dbc.delete_from_list(TEST_DB, TEST_COLLECT, 'any fld', 'any val',
                                'any list', 'any list val') == RET_CONST


@patch(f'{DB_OBJ}.rename', autospec=True, return_value=RET_CONST)
def test_rename(some_docs):
    """
    Test renaming a field.
    """
    assert dbc.rename(TEST_DB, TEST_COLLECT, {DEF_FLD: NEW_FLD}) == RET_CONST


def test_create():
    """
    There should not be more than one of these after create,
    but let's test just that there is at least one.
    """
    unique_val = rand_fld_val()
    ret = dbc.create(TEST_DB, TEST_COLLECT, {DEF_FLD: unique_val})
    recs = dbc.select(TEST_DB, TEST_COLLECT, filters={DEF_FLD: unique_val})
    assert len(recs) >= 1
    dbc.delete_by_id(TEST_DB, TEST_COLLECT, ret)


def test_insert_doc_w_date():
    """
    Make sure `with_date=True` adds a date field to the doc.
    """
    unique_val = rand_fld_val()
    ret = dbc.create(
        TEST_DB,
        TEST_COLLECT,
        {DEF_FLD: unique_val},
        with_date=True,
    )
    recs = dbc.select(TEST_DB, TEST_COLLECT, filters={DEF_FLD: unique_val})
    assert len(recs) >= 1
    for rec in recs:
        assert dbc.DATE in rec
        break
    assert len(recs) >= 1
    dbc.delete_by_id(TEST_DB, TEST_COLLECT, ret)


def test_cleanup():
    """
    Makes sure there are no documents left in the database after testing is
    done
    """
    ret = dbc.read(TEST_DB, TEST_COLLECT)
    assert len(ret) == 0


@patch(
    f'{DB_OBJ}.read_one',
    autospec=True,
    side_effect=[ConnectionError, {}]
)
def test_disconnect_catch(mock_mongo_disconnect):
    """
    Tests that a fetch with no filter retrieves the rec we inserted
    in the fixture.
    """
    rec = dbc.read_one(TEST_DB, TEST_COLLECT, filters={})
    assert rec is not None


@patch(
    f'{DB_OBJ}.read_one',
    autospec=True,
    side_effect=[
        ConnectionError for i in range(dbc.MAX_CONNECT_RETRIES + 1)
    ]
)
def test_disconnect_catch_too_many_retries(mock_mongo_disconnect):
    """
    Tests that a fetch with no filter retrieves the rec we inserted
    in the fixture.
    """
    with pytest.raises(ConnectionError):
        dbc.read_one(TEST_DB, TEST_COLLECT, filters={})


@patch(f'{DB_OBJ}.read_one', autospec=True,
       side_effect=ValueError('not a connection problem'))
def test_non_connection_error_not_retried(mock_read_one):
    """
    Ordinary errors must surface unchanged, after one attempt: retrying
    could repeat a write, and ConnectionError would hide the real cause.
    """
    with pytest.raises(ValueError):
        dbc.read_one(TEST_DB, TEST_COLLECT, filters={})
    assert mock_read_one.call_count == 1


@pytest.mark.parametrize('conn_err', [
    pymongo.errors.AutoReconnect('lost primary'),
    pymongo.errors.ServerSelectionTimeoutError('no servers'),
    sqlalchemy.exc.DisconnectionError('dropped'),
])
def test_driver_connection_errors_retried(conn_err):
    with patch(f'{DB_OBJ}.read_one', autospec=True,
               side_effect=[conn_err, {}]) as mock_read_one:
        assert dbc.read_one(TEST_DB, TEST_COLLECT, filters={}) == {}
    assert mock_read_one.call_count == 2


def test_is_connection_error():
    invalidated = sqlalchemy.exc.OperationalError(
        'stmt', {}, Exception('gone'), connection_invalidated=True)
    still_valid = sqlalchemy.exc.OperationalError(
        'stmt', {}, Exception('no such table'))
    assert dbc.is_connection_error(ConnectionError())
    assert dbc.is_connection_error(pymongo.errors.AutoReconnect())
    assert dbc.is_connection_error(invalidated)
    assert not dbc.is_connection_error(still_valid)
    assert not dbc.is_connection_error(ValueError())
    assert not dbc.is_connection_error(pymongo.errors.DuplicateKeyError('dup'))


@pytest.mark.parametrize('old, new, args', [
    ('fetch_one', 'read_one', (TEST_DB, TEST_COLLECT)),
    ('del_one', 'delete', (TEST_DB, TEST_COLLECT)),
    ('del_many', 'delete_many', (TEST_DB, TEST_COLLECT)),
    ('del_by_id', 'delete_by_id', (TEST_DB, TEST_COLLECT, 'an id')),
    ('fetch_all', 'read', (TEST_DB, TEST_COLLECT)),
    ('insert_doc', 'create', (TEST_DB, TEST_COLLECT, DEF_PAIR)),
    ('update_doc', 'update', (TEST_DB, TEST_COLLECT, {}, DEF_PAIR)),
    ('upsert_doc', 'upsert', (TEST_DB, TEST_COLLECT, {}, DEF_PAIR)),
])
def test_deprecated_names_warn_and_delegate(old, new, args):
    with patch.object(dbc, new, autospec=True,
                      return_value=RET_CONST) as mock_new, \
         pytest.warns(DeprecationWarning, match=f'{old}.*{new}'):
        assert getattr(dbc, old)(*args) == RET_CONST
    mock_new.assert_called_once()
