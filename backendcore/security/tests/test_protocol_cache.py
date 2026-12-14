"""
The protocol cache picks up changes without a server restart.
"""
from copy import deepcopy
import random
from unittest.mock import patch

import pytest

import backendcore.data.db_connect as dbc
import backendcore.security.sec_manager as sm

USER = 'cache-tester@example.com'


def _protocol(name):
    return sm.SecProtocol(name, read=sm.ActionChecks(valid_users=[USER]))


@pytest.fixture
def name():
    """
    A unique protocol name, removed from the DB and cache afterwards.
    """
    nm = f'cache_test_{random.randint(0, 10**9)}'
    yield nm
    dbc.delete(sm.SEC_DB, sm.SEC_COLLECT, {sm.PROT_NM: nm})
    sm._local.pop(nm, None)
    sm.invalidate()


def _store_elsewhere(name):
    """
    Stores a protocol the way another server process would: straight to
    the DB, without this process knowing.
    """
    dbc.create(sm.SEC_DB, sm.SEC_COLLECT, _protocol(name).to_json())


def test_other_process_change_seen_after_ttl(name, monkeypatch):
    monkeypatch.setenv(sm.PROTOCOL_CACHE_SECONDS, '60')
    sm.refresh_all()
    _store_elsewhere(name)
    assert sm.fetch_by_key(name) is None  # still within the 60 seconds
    later = sm._loaded_at + 61
    with patch.object(sm.time, 'monotonic', return_value=later):
        assert sm.fetch_by_key(name) is not None


def test_ttl_zero_always_rereads(name, monkeypatch):
    monkeypatch.setenv(sm.PROTOCOL_CACHE_SECONDS, '0')
    sm.refresh_all()
    _store_elsewhere(name)
    assert sm.fetch_by_key(name) is not None


def test_add_to_db_seen_at_once(name, monkeypatch):
    monkeypatch.setenv(sm.PROTOCOL_CACHE_SECONDS, '3600')
    sm.refresh_all()
    sm.add_to_db(_protocol(name))
    assert sm.fetch_by_key(name) is not None


def test_add_user_seen_at_once(name, monkeypatch):
    monkeypatch.setenv(sm.PROTOCOL_CACHE_SECONDS, '3600')
    sm.add_to_db(_protocol(name))
    new_user = 'newcomer@example.com'
    assert not sm.is_valid_user(name, sm.READ, new_user)
    sm.add_user_to_protocol(name, new_user, [sm.READ])
    assert sm.is_valid_user(name, sm.READ, new_user)  # no refresh_all()
    sm.delete_user_from_protocol(name, new_user, [sm.READ])
    assert not sm.is_valid_user(name, sm.READ, new_user)


def test_code_registered_protocol_survives_reload(name):
    sm.add(_protocol(name))
    sm.refresh_all()
    assert sm.exists(name)


def test_stored_copy_wins_over_code(name):
    sm.add(_protocol(name))
    stored = deepcopy(_protocol(name))
    stored.read = sm.ActionChecks(valid_users=['someone.else@example.com'])
    dbc.create(sm.SEC_DB, sm.SEC_COLLECT, stored.to_json())
    sm.refresh_all()
    assert sm.is_valid_user(name, sm.READ, 'someone.else@example.com')


def test_db_down_keeps_last_good_set(name):
    sm.add_to_db(_protocol(name))
    sm.refresh_all()
    with patch.object(sm.dbc, 'read', side_effect=ConnectionError('down')):
        sm.invalidate()
        assert sm.fetch_by_key(name) is not None  # served from before


def test_db_down_on_first_load_raises(monkeypatch):
    monkeypatch.setattr(sm, 'protocols', {})
    monkeypatch.setattr(sm, '_loaded_at', None)
    with patch.object(sm.dbc, 'read', side_effect=ConnectionError('down')):
        with pytest.raises(ConnectionError):
            sm.fetch_by_key('anything')
    sm.invalidate()


@pytest.mark.parametrize('raw, seconds', [
    (None, 60), ('5', 5), ('0', 0), ('-3', 0), ('soon', 60),
])
def test_cache_seconds(raw, seconds, monkeypatch):
    if raw is None:
        monkeypatch.delenv(sm.PROTOCOL_CACHE_SECONDS, raising=False)
    else:
        monkeypatch.setenv(sm.PROTOCOL_CACHE_SECONDS, raw)
    assert sm.cache_seconds() == seconds
