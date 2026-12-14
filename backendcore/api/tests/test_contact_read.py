"""
Tests for the protected GET /UserData/contact/read endpoint.
"""
from http.client import FORBIDDEN, OK, UNAUTHORIZED
from unittest.mock import patch

import pytest

import backendcore.api.endpoints as ep
import backendcore.api.user_data as ud
from backendcore.common.constants import AUTH
from backendcore.security.constants import READ_CONTACTS
import backendcore.security.sec_manager as sm

TEST_CLIENT = ep.app.test_client()


@pytest.fixture(autouse=True)
def keys_valid():
    """
    The faked auth keys here count as current (not expired) keys.
    """
    with patch('backendcore.security.auth_key.is_valid_key',
               autospec=True, return_value=True):
        yield


URL = ep.CONTACT_READ_W_NS
SEC_MANAGER = 'backendcore.security.sec_manager'
CONTACTS = [{'email': 'visitor@example.com', 'subject': 'Hello',
             'message': 'Hi', 'project': '',
             'received': '2026-12-14T07:40:30Z'}]


def test_no_auth_key_is_unauthorized():
    resp = TEST_CLIENT.get(URL)
    assert resp.status_code == UNAUTHORIZED


@patch('backendcore.users.query.fetch_id_by_auth_key', autospec=True,
       return_value=None)
def test_unknown_auth_key_is_unauthorized(mock_fetch_id):
    resp = TEST_CLIENT.get(URL, headers={AUTH: 'garbage'})
    assert resp.status_code == UNAUTHORIZED


@patch('backendcore.users.query.fetch_id_by_auth_key', autospec=True,
       return_value='reader@example.com')
@patch(f'{SEC_MANAGER}.is_permitted', autospec=True,
       side_effect=ValueError('Unknown protocol'))
def test_missing_protocol_is_forbidden(mock_is_permitted, mock_fetch_id):
    resp = TEST_CLIENT.get(URL, headers={AUTH: 'some key'})
    assert resp.status_code == FORBIDDEN


@patch('backendcore.users.query.fetch_id_by_auth_key', autospec=True,
       return_value='reader@example.com')
@patch(f'{SEC_MANAGER}.is_permitted', autospec=True, return_value=False)
def test_not_permitted_is_forbidden(mock_is_permitted, mock_fetch_id):
    resp = TEST_CLIENT.get(URL, headers={AUTH: 'some key'})
    assert resp.status_code == FORBIDDEN


@patch('backendcore.api.user_data.fetch_contacts', autospec=True,
       return_value=CONTACTS)
@patch('backendcore.users.query.fetch_id_by_auth_key', autospec=True,
       return_value='reader@example.com')
@patch(f'{SEC_MANAGER}.is_permitted', autospec=True, return_value=True)
def test_permitted_reader_gets_contacts(mock_is_permitted, mock_fetch_id,
                                        mock_fetch_contacts):
    resp = TEST_CLIENT.get(URL, headers={AUTH: 'the key'})
    assert resp.status_code == OK
    assert resp.json == {ud.CONTACTS: CONTACTS}
    mock_fetch_id.assert_called_once_with('the key')
    mock_is_permitted.assert_called_once_with(
        READ_CONTACTS, sm.READ, user_id='reader@example.com',
        auth_key='the key')
