# Copyright 2021 API MixMaster LLC. All rights reserved.
"""
Tests password.py
"""
from datetime import datetime, timedelta
from unittest import mock
import os

import pytest

from backendcore.common.hashing import hash_str_and_salt
import backendcore.users.query as uqry
from backendcore.security.settings import PW_RESET_TOK_TTL

import backendcore.security.password as pwd


@pytest.fixture(scope='function')
def temp_user():
    LISTS_IN_DB = os.environ.get('LISTS_IN_DB')
    NO_LISTS_REASON = os.environ.get('NO_LISTS_REASON')
    if LISTS_IN_DB == '0' or not LISTS_IN_DB:
        pytest.skip(NO_LISTS_REASON)

    try:
        uqry.delete(uqry.TEST_EMAIL)
    except Exception:
        print('User was not already in DB')
    uqry.create_test_user()
    user = uqry.fetch_by_key(uqry.TEST_EMAIL)
    yield user
    uqry.delete(uqry.TEST_EMAIL)


def test_check_password(temp_user):
    """
    Tests that we can correctly validate a user's password.
    """
    assert pwd.correct_pw(temp_user.get(uqry.EMAIL),
                          uqry.TEST_PASSWORD)


def test_correct_password_no_user():
    email = 'no_user_has_this_email@koukoudata.com'
    assert not pwd.correct_pw(email, 'some password')


def test_req_pw_reset_token(temp_user):
    """
    Tests that we properly create a password reset token.
    """
    token = pwd.create_pw_reset_token(uqry.TEST_EMAIL)
    print(f'{token=}')
    updated_user = uqry.fetch_by_key(uqry.TEST_EMAIL)
    assert updated_user[uqry.PW_RES_TOK]


def test_reset_pw(temp_user):
    """
    Tests that we reset a password in the correct circumstances.
    A test like this should never mention salts and so forth!
    """
    email = uqry.TEST_EMAIL
    token = pwd.create_pw_reset_token(email)
    pwd.reset_pw(email, token, 'new pw')
    assert pwd.correct_pw(email, 'new pw')


def test_reset_wrong_token(temp_user):
    """
    Tests that we do not change the user's password if the token is
    invalid.
    """
    temp_user.get(uqry.PASSWORD)
    email = uqry.TEST_EMAIL
    pwd.create_pw_reset_token(email)
    with pytest.raises(ValueError):
        pwd.reset_pw(email=email, token="incorrect", new_pw='new pw')


@pytest.mark.skip('This test is way too complicated.')
def test_expired_pw_reset_tok(temp_user):
    """
    Test that we raise an error if the user's password reset token has expired.
    """
    temp_user[uqry.PASSWORD]
    token = pwd.create_pw_reset_token(uqry.TEST_EMAIL)
    # TODO: The security package should not raise HTTP exceptions.
    # with (pytest.raises(wz.Unauthorized),
    with (pytest.raises(ValueError),
          mock.patch('backendcore.security.utils.now') as mock_now):
        user = uqry.fetch_by_key(uqry.TEST_EMAIL)
        mock_now.return_value = (user[uqry.PW_RES_TOK_ISS_TIME]
                                 + PW_RESET_TOK_TTL
                                 + timedelta(minutes=1))
        pwd.reset_pw(email=uqry.TEST_EMAIL, token=token, new_pw='new pw')
    assert not pwd.correct_pw(user[uqry.EMAIL], 'new pw')


# Reset-token expiry, without a database: the user record is mocked.
RESET_TOKEN = 'a-reset-token'
RESET_SALT = 'some-salt'
ISSUED = datetime(2026, 1, 15, 12, 0)  # naive UTC, as stored


def _user_with_reset_tok():
    return {
        uqry.PW_RES_TOK: hash_str_and_salt(RESET_TOKEN, RESET_SALT),
        uqry.PW_RES_SALT: RESET_SALT,
        # As MongoDB returns it: aware UTC, 'Z' suffix.
        uqry.PW_RES_TOK_ISS_TIME: ISSUED.isoformat() + 'Z',
    }


@pytest.mark.parametrize('elapsed, valid', [
    (PW_RESET_TOK_TTL - timedelta(minutes=1), True),
    (PW_RESET_TOK_TTL + timedelta(minutes=1), False),
])
def test_reset_tok_expiry_uses_utc(elapsed, valid):
    """
    The issue time and `now` must both be UTC: comparing with local time
    moved the expiry by the server's UTC offset.
    """
    with mock.patch.object(uqry, 'fetch_by_key', autospec=True,
                           return_value=_user_with_reset_tok()), \
         mock.patch('backendcore.data.db_connect.time_str_from_rec',
                    autospec=True, side_effect=lambda rec: rec), \
         mock.patch('backendcore.security.utils.now', autospec=True,
                    return_value=ISSUED + elapsed):
        assert pwd.is_valid_reset_tok('a@b.com', RESET_TOKEN) is valid


def test_reset_tok_wrong_token():
    with mock.patch.object(uqry, 'fetch_by_key', autospec=True,
                           return_value=_user_with_reset_tok()), \
         mock.patch('backendcore.data.db_connect.time_str_from_rec',
                    autospec=True, side_effect=lambda rec: rec), \
         mock.patch('backendcore.security.utils.now', autospec=True,
                    return_value=ISSUED):
        assert not pwd.is_valid_reset_tok('a@b.com', 'not-the-token')


def test_reset_pw_blank_password():
    with pytest.raises(ValueError):
        pwd.reset_pw('anyone@example.com', 'tok', '')


def test_reset_pw_bad_token():
    with mock.patch.object(pwd, 'is_valid_reset_tok', return_value=False):
        with pytest.raises(pwd.InvalidResetTokenError):
            pwd.reset_pw('anyone@example.com', 'tok', 'NewPass123!')


def test_reset_tok_invalid_when_none_requested():
    """
    A user who never asked for a reset has blank token fields: that is
    an invalid token, not a crash parsing the blank issue time.
    """
    user = {uqry.PW_RES_TOK: '', uqry.PW_RES_SALT: '',
            uqry.PW_RES_TOK_ISS_TIME: ''}
    with mock.patch.object(uqry, 'fetch_by_key', return_value=user):
        assert not pwd.is_valid_reset_tok('anyone@example.com', 'tok')
        with pytest.raises(pwd.InvalidResetTokenError):
            pwd.reset_pw('anyone@example.com', 'tok', 'NewPass123!')
