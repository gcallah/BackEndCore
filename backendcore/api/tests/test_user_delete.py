"""
Tests for DELETE /UserData/<user_id>: a user may delete themselves with
their own auth key; anyone else needs the delete_users protocol.
"""
from copy import deepcopy
from http.client import FORBIDDEN, NOT_FOUND, OK, UNAUTHORIZED
import random
from unittest.mock import patch

import pytest

import backendcore.api.endpoints as ep
from backendcore.common.constants import AUTH, AUTH_KEY
from backendcore.security.constants import DELETE_USERS
import backendcore.security.sec_manager as sm
import backendcore.users.query as usr

TEST_CLIENT = ep.app.test_client()
IS_PERMITTED = 'backendcore.security.sec_manager.is_permitted'


def _gen_email():
    return f'del{random.randint(0, 10**9)}@erols.com'


def _signup():
    """
    Signs up a new user through the API. Returns (email, auth key).
    """
    args = deepcopy(ep.SAMPLE_SIGNUP_FLDS)
    args[ep.EMAIL] = _gen_email()
    resp = TEST_CLIENT.post(ep.SIGNUP_W_NS, json=args)
    assert resp.status_code == OK
    return args[ep.EMAIL], resp.json[AUTH_KEY]


@pytest.fixture
def user():
    email, key = _signup()
    yield email, key
    if usr.exists(email):
        usr.delete(email)


other_user = user


def _delete(email, key=None):
    headers = {AUTH: key} if key is not None else {}
    return TEST_CLIENT.delete(f'/{ep.USER_DATA}/{email}', headers=headers)


def test_self_delete(user):
    email, key = user
    resp = _delete(email, key)
    assert resp.status_code == OK
    assert not usr.exists(email)


def test_self_delete_mixed_case_url(user):
    email, key = user
    resp = _delete(email.upper(), key)
    assert resp.status_code == OK
    assert not usr.exists(email)


def test_delete_without_key(user):
    email, _ = user
    resp = _delete(email)
    assert resp.status_code == UNAUTHORIZED
    assert usr.exists(email)


def test_delete_with_blank_key(user):
    email, _ = user
    resp = _delete(email, '')
    assert resp.status_code == UNAUTHORIZED
    assert usr.exists(email)


def test_delete_with_unknown_key(user):
    email, _ = user
    resp = _delete(email, 'not a real key')
    assert resp.status_code == UNAUTHORIZED
    assert usr.exists(email)


@patch('backendcore.security.sec_manager.fetch_by_key', autospec=True,
       return_value=None)
def test_delete_other_user_without_protocol(mock_fetch_by_key, user,
                                            other_user):
    """
    Another user's valid key may not delete you unless the delete_users
    protocol says so (here: no such protocol).
    """
    victim, _ = user
    _, intruder_key = other_user
    resp = _delete(victim, intruder_key)
    assert resp.status_code == FORBIDDEN
    assert usr.exists(victim)


@patch(IS_PERMITTED, autospec=True, return_value=False)
def test_delete_other_user_not_permitted(mock_is_permitted, user,
                                         other_user):
    victim, _ = user
    _, intruder_key = other_user
    resp = _delete(victim, intruder_key)
    assert resp.status_code == FORBIDDEN
    assert usr.exists(victim)


@patch(IS_PERMITTED, autospec=True, return_value=True)
def test_admin_deletes_other_user(mock_is_permitted, user, other_user):
    victim, _ = user
    admin, admin_key = other_user
    resp = _delete(victim, admin_key)
    assert resp.status_code == OK
    assert not usr.exists(victim)
    mock_is_permitted.assert_called_once_with(
        DELETE_USERS, sm.DELETE, user_id=admin, auth_key=admin_key)


@patch(IS_PERMITTED, autospec=True, return_value=True)
def test_admin_deletes_missing_user(mock_is_permitted, other_user):
    _, admin_key = other_user
    resp = _delete(_gen_email(), admin_key)
    assert resp.status_code == NOT_FOUND
