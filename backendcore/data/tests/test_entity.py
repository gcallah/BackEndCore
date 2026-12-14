"""
Tests for the shared data-entity building blocks.
"""
import random

import pytest

import backendcore.data.form_filler as ff
from backendcore.data.caching import DataCollection
from backendcore.data.entity import Entity, FieldSet, Form
from backendcore.data.fields import CODE, NAME

TEST_DB = 'test_db'
TEST_COLLECT = 'entity_test_collect'


@pytest.fixture
def entity():
    ent = Entity(TEST_DB, TEST_COLLECT, key_fld=CODE)
    yield ent
    DataCollection.clear_collections()


def rand_code():
    return f'code{random.randint(0, 10**12)}'


def test_cache_registered_on_first_use(entity):
    DataCollection.clear_collections()
    assert not DataCollection.is_registered(TEST_COLLECT)
    entity.cache()
    assert DataCollection.is_registered(TEST_COLLECT)
    assert entity.cache() is entity.cache()


def test_cache_reregistered_after_clear(entity):
    entity.cache()
    DataCollection.clear_collections()
    assert entity.cache() is not None


def test_needs_cache_decorator(entity):
    DataCollection.clear_collections()

    @entity.needs_cache
    def uses_cache():
        return DataCollection.is_registered(TEST_COLLECT)

    assert uses_cache()


def test_crud_round_trip(entity):
    code = rand_code()
    entity.add({CODE: code, NAME: 'first'})
    try:
        assert entity.is_valid(code)
        assert code in entity.fetch_codes()
        assert entity.fetch_by_key(code)[NAME] == 'first'
        assert any(rec[CODE] == code for rec in entity.fetch_list())
        entity.update(code, {NAME: 'second'})
        assert entity.fetch_by_key(code)[NAME] == 'second'
    finally:
        entity.delete(code)
    assert not entity.is_valid(code)


FIELDS = {CODE: {ff.DISP_NAME: 'Code'}, NAME: {ff.DISP_NAME: 'Name'}}


def test_field_set():
    fs = FieldSet(FIELDS)
    assert fs.get_flds() is FIELDS
    assert set(fs.get_fld_names()) == {CODE, NAME}
    assert fs.get_disp_name(CODE) == 'Code'


FORM_FLDS = [{ff.FLD_NM: CODE, ff.QSTN: 'Code:', ff.PARAM_TYPE: ff.QUERY_STR}]


def test_form():
    form = Form(FORM_FLDS)
    assert form.get_form() is FORM_FLDS
    assert form.get_fld_names() == [CODE]
    assert form.get_form_descr()
