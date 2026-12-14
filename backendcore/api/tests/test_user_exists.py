"""
GET /UserData/<user_id> (does this account exist?) is not an open
oracle: you may ask about yourself, or about others only with the
read_users protocol. Also: expired keys and the valid_key message.
"""
from copy import deepcopy
from http.client import FORBIDDEN, NOT_FOUND, OK, UNAUTHORIZED
import random
from unittest.mock import patch

import pytest

import backendcore.api.endpoints as ep
from backendcore.common.constants import AUTH, AUTH_KEY
from backendcore.security.constants import READ_USERS
import backendcore.security.sec_manager as sm
import backendcore.users.query as usr

TEST_CLIENT = ep.app.test_client()
IS_PERMITTED = 'backendcore.security.sec_manager.is_permitted'


def _signup():
    args = deepcopy(ep.SAMPLE_SIGNUP_FLDS)
    args[ep.EMAIL] = f'exists{random.randint(0, 10**9)}@erols.com'
    resp = TEST_CLIENT.post(ep.SIGNUP_W_NS, json=args)
    assert resp.status_code == OK
    return args[ep.EMAIL], resp.json[AUTH_KEY]


@pytest.fixture
def user():
    email, key = _signup()
    yield email, key
    usr.delete(email)


other_user = user


def _get(email, key=None):
    headers = {AUTH: key} if key is not None else {}
    return TEST_CLIENT.get(f'/{ep.USER_DATA}/{email}', headers=headers)


def test_ask_about_yourself(user):
    email, key = user
    assert _get(email.upper(), key).status_code == OK


def test_no_key(user):
    email, _ = user
    assert _get(email).status_code == UNAUTHORIZED


def test_expired_key(user):
    email, key = user
    with patch('backendcore.security.auth_key.is_key_expired',
               autospec=True, return_value=True):
        assert _get(email, key).status_code == UNAUTHORIZED


@patch('backendcore.security.sec_manager.fetch_by_key', autospec=True,
       return_value=None)
def test_others_same_answer_exists_or_not(mock_fetch_by_key, user,
                                          other_user):
    """
    Without read_users, asking about a real account and a made-up one
    gives the same 403.
    """
    real, _ = user
    _, key = other_user
    real_resp = _get(real, key)
    fake_resp = _get('nobody-at-all@erols.com', key)
    assert real_resp.status_code == fake_resp.status_code == FORBIDDEN
    assert real_resp.json == fake_resp.json


@patch(IS_PERMITTED, autospec=True, return_value=True)
def test_admin_can_ask(mock_is_permitted, user, other_user):
    real, _ = user
    admin, key = other_user
    assert _get(real, key).status_code == OK
    assert _get('nobody-at-all@erols.com', key).status_code == NOT_FOUND
    mock_is_permitted.assert_called_with(READ_USERS, sm.READ,
                                         user_id=admin, auth_key=key)


def test_valid_key_does_not_echo_key():
    bad_key = 'not-a-real-key-12345'
    resp = TEST_CLIENT.get(ep.VALID_KEY_W_NS, headers={AUTH: bad_key})
    assert resp.status_code == UNAUTHORIZED
    assert bad_key not in resp.get_data(as_text=True)


def test_valid_key_expired(user):
    _, key = user
    with patch('backendcore.security.auth_key.is_key_expired',
               autospec=True, return_value=True):
        resp = TEST_CLIENT.get(ep.VALID_KEY_W_NS, headers={AUTH: key})
    assert resp.status_code == UNAUTHORIZED


def test_valid_key_good(user):
    _, key = user
    resp = TEST_CLIENT.get(ep.VALID_KEY_W_NS, headers={AUTH: key})
    assert resp.status_code == OK
