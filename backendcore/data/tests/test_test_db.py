"""
Tests never touch the application's data: under pytest, TEST_DB is on
(backendcore/conftest.py) and every database name gets the test_ prefix.
"""
import os
import random

import pytest

import backendcore.data.databases.common as dcmn
import backendcore.data.databases.mongo_connect as mdb
import backendcore.data.databases.sql_connect as sdb
import backendcore.data.db_connect as dbc

ISOLATION_DB = 'isolationCheckDB'
ISOLATION_CLCT = 'isolation_check'


def test_pytest_turns_test_db_on():
    assert dcmn.testing_db()


def test_db_name_prefixed():
    assert dcmn.db_name(dbc.USER_DB) == 'test_' + dbc.USER_DB


def test_db_name_without_test_db(monkeypatch):
    monkeypatch.setenv(dcmn.TEST_DB, '0')
    assert dcmn.db_name(dbc.USER_DB) == dbc.USER_DB
    monkeypatch.delenv(dcmn.TEST_DB)
    assert dcmn.db_name(dbc.USER_DB) == dbc.USER_DB


def test_sqlite_file_prefixed(monkeypatch):
    assert sdb.connect_str(sdb.SQLITE).endswith('/test_' + sdb.db_nm)
    monkeypatch.setenv(dcmn.TEST_DB, '0')
    assert sdb.connect_str(sdb.SQLITE).endswith('/' + sdb.db_nm)


def test_sqlite_mem_unchanged():
    assert sdb.connect_str(sdb.SQLITE_MEM) == sdb.SQLITE_MEM_STR


@pytest.mark.skipif(os.environ.get('DATABASE', dbc.MONGO) != dbc.MONGO,
                    reason='Needs MongoDB')
def test_mongo_writes_go_to_test_db():
    """
    A real write lands in test_<db> and never in <db> itself.
    """
    marker = f'isolation-{random.randint(0, 10**9)}'
    dbc.create(ISOLATION_DB, ISOLATION_CLCT, {'marker': marker})
    try:
        raw = mdb.client  # the driver's own client, below our naming
        assert raw[f'test_{ISOLATION_DB}'][ISOLATION_CLCT].find_one(
            {'marker': marker})
        assert not raw[ISOLATION_DB][ISOLATION_CLCT].find_one(
            {'marker': marker})
    finally:
        mdb.client.drop_database(f'test_{ISOLATION_DB}')
