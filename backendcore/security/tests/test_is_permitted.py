"""
is_permitted() answers False for every ordinary refusal and raises only
for programming errors (an action that isn't create/read/update/delete).
"""
from unittest.mock import patch

import pytest

import backendcore.security.sec_manager as sm

USER = 'checker@example.com'
VALID_KEY = 'backendcore.security.auth_key.is_valid_key'
AUTH_ONLY = sm.SecProtocol('auth_only',
                           read=sm.ActionChecks(auth_key=True))


@pytest.fixture
def auth_only():
    with patch.object(sm, 'fetch_by_key', autospec=True,
                      return_value=AUTH_ONLY):
        yield


@patch.object(sm, 'fetch_by_key', autospec=True, return_value=None)
def test_unknown_protocol_is_false(mock_fetch):
    assert sm.is_permitted('no_such_protocol', sm.READ, user_id=USER) \
        is False


@pytest.mark.parametrize('user_id, auth_key', [
    (USER, ''), (USER, None), ('', ''), (None, None),
])
def test_missing_credentials_are_false(user_id, auth_key, auth_only):
    """
    These used to raise ("Cannot fetch id without an auth-key").
    """
    assert sm.is_permitted('auth_only', sm.READ, user_id=user_id,
                           auth_key=auth_key) is False


@patch(VALID_KEY, autospec=True, return_value=False)
def test_expired_or_wrong_key_is_false(mock_valid, auth_only):
    assert not sm.is_permitted('auth_only', sm.READ, user_id=USER,
                               auth_key='old key')
    mock_valid.assert_called_once_with(USER, 'old key')


@patch(VALID_KEY, autospec=True, return_value=True)
def test_good_key_is_true(mock_valid, auth_only):
    assert sm.is_permitted('auth_only', sm.READ, user_id=USER,
                           auth_key='good key')


@pytest.mark.parametrize('action', ['raed', 'name', '', 'fly'])
def test_invalid_action_raises(action, auth_only):
    """
    An unknown action used to be *permitted* (or crash, for 'name').
    """
    with pytest.raises(ValueError):
        sm.is_permitted('auth_only', action, user_id=USER)
    with pytest.raises(ValueError):
        AUTH_ONLY.is_permitted(action, USER, {})
    with pytest.raises(ValueError):
        AUTH_ONLY.is_valid_user(action, USER)


@patch.object(sm, 'fetch_by_key', autospec=True, return_value=None)
def test_is_valid_user_unknown_protocol_is_false(mock_fetch):
    assert not sm.is_valid_user('no_such_protocol', sm.READ, USER)
