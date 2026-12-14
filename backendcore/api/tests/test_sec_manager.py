from http.client import (
    FORBIDDEN,
    NOT_FOUND,
    OK,
    UNAUTHORIZED,
)

from unittest.mock import patch

import pytest

from backendcore.api.sec_manager import SEC_MANAGER_KEY
from backendcore.common.constants import AUTH
from backendcore.security.constants import MANAGE_PROTOCOLS
import backendcore.security.sec_manager as sm
from backendcore.security.sec_manager import GOOD_PROTOCOL

import backendcore.api.endpoints as ep

TEST_CLIENT = ep.app.test_client()


@pytest.fixture(autouse=True)
def keys_valid():
    """
    The faked auth keys here count as current (not expired) keys.
    """
    with patch('backendcore.security.auth_key.is_valid_key',
               autospec=True, return_value=True):
        yield


SEC_MANAGER = 'backendcore.security.sec_manager'


RETRIEVE_URL = f'{ep.SEC_MANAGER_RETRIEVE_W_NS}/a_protocol'
FETCH_ID = 'backendcore.users.query.fetch_id_by_auth_key'
ADMIN = 'admin@example.com'
ADMIN_HDR = {AUTH: 'admin key'}
SECRET_PHRASE = 'open sesame'
SECRET_API_KEY = 'api-key-123'
SECRET_CODE = 'code-456'


def _protocol_with_secrets():
    secretive = sm.ActionChecks(auth_key=True, api_key=True,
                                valid_api_keys=[SECRET_API_KEY],
                                pass_phrase=True, this_phrase=SECRET_PHRASE,
                                valid_users=[ADMIN], codes=[SECRET_CODE])
    return sm.SecProtocol('a_protocol', create=secretive, read=secretive,
                          update=secretive, delete=secretive)


def test_retrieve_protocol_no_key():
    resp = TEST_CLIENT.get(RETRIEVE_URL)
    assert resp.status_code == UNAUTHORIZED


@patch(FETCH_ID, autospec=True, return_value=None)
def test_retrieve_protocol_unknown_key(mock_fetch_id):
    resp = TEST_CLIENT.get(RETRIEVE_URL, headers={AUTH: 'garbage'})
    assert resp.status_code == UNAUTHORIZED


@patch(f"{SEC_MANAGER}.fetch_by_key", autospec=True,
       return_value=GOOD_PROTOCOL)
@patch(FETCH_ID, autospec=True, return_value=ADMIN)
@patch(f"{SEC_MANAGER}.is_permitted", autospec=True, return_value=False)
def test_retrieve_protocol_not_permitted(mock_is_permitted, mock_fetch_id,
                                         mock_fetch_by_key):
    resp = TEST_CLIENT.get(RETRIEVE_URL, headers=ADMIN_HDR)
    assert resp.status_code == FORBIDDEN
    mock_fetch_by_key.assert_not_called()


@patch(f"{SEC_MANAGER}.fetch_by_key", autospec=True,
       return_value=_protocol_with_secrets())
@patch(FETCH_ID, autospec=True, return_value=ADMIN)
@patch(f"{SEC_MANAGER}.is_permitted", autospec=True, return_value=True)
def test_retrieve_protocol(mock_is_permitted, mock_fetch_id,
                           mock_fetch_by_key):
    """
    A permitted caller gets the protocol, without its secrets.
    """
    resp = TEST_CLIENT.get(RETRIEVE_URL, headers=ADMIN_HDR)
    assert resp.status_code == OK
    mock_is_permitted.assert_called_once_with(
        MANAGE_PROTOCOLS, sm.READ, user_id=ADMIN, auth_key='admin key')
    prot = resp.json[SEC_MANAGER_KEY]
    for action in sm.VALID_ACTIONS:
        for secret in sm.SECRET_FIELDS:
            assert secret not in prot[action]
        assert prot[action][sm.USERS] == [ADMIN]
    for secret in (SECRET_PHRASE, SECRET_API_KEY, SECRET_CODE):
        assert secret not in resp.get_data(as_text=True)


def test_to_json_keeps_secrets_for_db():
    stored = _protocol_with_secrets().to_json()
    for action in sm.VALID_ACTIONS:
        for secret in sm.SECRET_FIELDS:
            assert secret in stored[action]


@patch(f"{SEC_MANAGER}.fetch_by_key", autospec=True, return_value=None)
@patch(FETCH_ID, autospec=True, return_value=ADMIN)
@patch(f"{SEC_MANAGER}.is_permitted", autospec=True, return_value=True)
def test_retrieve_protocol_not_there(mock_is_permitted, mock_fetch_id,
                                     mock_fetch_by_key):
    """
    Do we return NOT_FOUND when a permitted caller asks for a protocol that
    does not exist?
    """
    resp = TEST_CLIENT.get(RETRIEVE_URL, headers=ADMIN_HDR)
    assert resp.status_code == NOT_FOUND


IS_PERMITTED_URL = f'{ep.SEC_MANAGER_IS_PERMITTED_W_NS}/a_protocol/read'


@patch(FETCH_ID, autospec=True, return_value=ADMIN)
@patch(f"{SEC_MANAGER}.is_permitted", autospec=True, return_value=True)
def test_security_manager_is_permitted(mock_is_permitted, mock_fetch_id):
    resp = TEST_CLIENT.get(f'{IS_PERMITTED_URL}/{ADMIN.upper()}',
                           headers=ADMIN_HDR)
    assert resp.status_code == OK
    assert resp.json[ep.IS_PERMITTED]
    mock_is_permitted.assert_called_once_with('a_protocol', 'read', ADMIN,
                                              'admin key')


@patch(FETCH_ID, autospec=True, return_value=ADMIN)
@patch(f"{SEC_MANAGER}.is_permitted", autospec=True, return_value=False)
def test_security_manager_is_not_permitted(mock_is_permitted, mock_fetch_id):
    resp = TEST_CLIENT.get(f'{IS_PERMITTED_URL}/{ADMIN}', headers=ADMIN_HDR)
    assert resp.status_code == OK
    assert not resp.json[ep.IS_PERMITTED]


@patch(FETCH_ID, autospec=True, return_value=ADMIN)
@patch('backendcore.security.sec_manager.fetch_by_key', autospec=True,
       return_value=None)
def test_is_permitted_unknown_protocol(mock_fetch_by_key, mock_fetch_id):
    """
    An unknown protocol is just "not permitted": no 406 naming it.
    """
    resp = TEST_CLIENT.get(f'{IS_PERMITTED_URL}/{ADMIN}', headers=ADMIN_HDR)
    assert resp.status_code == OK
    assert resp.json == {ep.IS_PERMITTED: False}


def test_is_permitted_needs_key():
    resp = TEST_CLIENT.get(f'{IS_PERMITTED_URL}/someone@example.com')
    assert resp.status_code == UNAUTHORIZED


@patch(FETCH_ID, autospec=True, return_value=ADMIN)
@patch(f"{SEC_MANAGER}.is_permitted", autospec=True, return_value=True)
def test_is_permitted_only_about_yourself(mock_is_permitted, mock_fetch_id):
    resp = TEST_CLIENT.get(f'{IS_PERMITTED_URL}/someone.else@example.com',
                           headers=ADMIN_HDR)
    assert resp.status_code == FORBIDDEN
    mock_is_permitted.assert_not_called()


@patch(FETCH_ID, autospec=True, return_value=ADMIN)
def test_is_permitted_invalid_action(mock_fetch_id):
    """
    An invalid action from the URL is "not permitted", not an error.
    """
    url = f'{ep.SEC_MANAGER_IS_PERMITTED_W_NS}/a_protocol/raed/{ADMIN}'
    resp = TEST_CLIENT.get(url, headers=ADMIN_HDR)
    assert resp.status_code == OK
    assert resp.json == {ep.IS_PERMITTED: False}
