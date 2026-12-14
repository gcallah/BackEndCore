"""
Each route turns only its expected errors into 4xx responses. Anything
else (database down, server misconfigured) is a 500 that reveals no
internal details.
"""
from http.client import (
    BAD_REQUEST,
    CONFLICT,
    INTERNAL_SERVER_ERROR,
    NOT_ACCEPTABLE,
    OK,
    UNAUTHORIZED,
)
from unittest.mock import patch

import backendcore.api.endpoints as ep
import backendcore.api.user_data as ud
from backendcore.emailer.contact import ContactFormError
from backendcore.security.password import InvalidResetTokenError
from backendcore.users.query import UserExistsError

TEST_CLIENT = ep.app.test_client()
SECRET = 'mongodb://admin:hunter2@db.internal'  # must never be shown
SIGNUP_ARGS = {ep.EMAIL: 'someone@erols.com', ep.PASSWORD: 'Xyz12345!'}
RESET_ARGS = {ep.USER_ID: 'someone@erols.com', ud.PW_RESET_TOK: 'tok',
              ud.NEW_PW: 'NewPass123!'}
CONTACT_ARGS = {ep.EMAIL: 'a@b.com', ep.SUBJECT: 's', ep.MESSAGE: 'm'}


def _assert_hidden_500(resp):
    assert resp.status_code == INTERNAL_SERVER_ERROR
    assert SECRET not in resp.get_data(as_text=True)


# --- sign-up ---

def test_signup_missing_password():
    resp = TEST_CLIENT.post(ep.SIGNUP_W_NS, json={ep.EMAIL: 'x@erols.com'})
    assert resp.status_code == BAD_REQUEST


def test_signup_no_body():
    resp = TEST_CLIENT.post(ep.SIGNUP_W_NS)
    assert resp.status_code == BAD_REQUEST


@patch.object(ud, 'signup', autospec=True,
              side_effect=UserExistsError('exists'))
def test_signup_user_exists(mock_signup):
    resp = TEST_CLIENT.post(ep.SIGNUP_W_NS, json=SIGNUP_ARGS)
    assert resp.status_code == CONFLICT


@patch.object(ud, 'signup', autospec=True, side_effect=ValueError(SECRET))
def test_signup_other_value_error_not_conflict(mock_signup):
    """
    Only "user exists" is a conflict; other ValueErrors used to be too.
    """
    _assert_hidden_500(TEST_CLIENT.post(ep.SIGNUP_W_NS, json=SIGNUP_ARGS))


@patch.object(ud, 'signup', autospec=True,
              side_effect=ConnectionError(SECRET))
def test_signup_db_down(mock_signup):
    _assert_hidden_500(TEST_CLIENT.post(ep.SIGNUP_W_NS, json=SIGNUP_ARGS))


# --- login ---

def test_login_no_body():
    resp = TEST_CLIENT.post(ep.LOGIN_W_NS)
    assert resp.status_code == UNAUTHORIZED


# --- password reset ---

def test_reset_blank_password():
    args = dict(RESET_ARGS, **{ud.NEW_PW: ''})
    with patch.object(ud.pw, 'reset_pw', autospec=True) as mock_reset:
        resp = TEST_CLIENT.patch(ep.RESET_PW_W_NS, json=args)
    assert resp.status_code == NOT_ACCEPTABLE
    mock_reset.assert_not_called()


def test_reset_no_body():
    assert TEST_CLIENT.patch(ep.RESET_PW_W_NS).status_code == NOT_ACCEPTABLE


@patch.object(ud.pw, 'reset_pw', autospec=True,
              side_effect=InvalidResetTokenError('bad'))
def test_reset_bad_token(mock_reset):
    resp = TEST_CLIENT.patch(ep.RESET_PW_W_NS, json=RESET_ARGS)
    assert resp.status_code == NOT_ACCEPTABLE


@patch.object(ud.pw, 'reset_pw', autospec=True)
def test_reset_ok_normalizes_email(mock_reset):
    args = dict(RESET_ARGS, **{ep.USER_ID: 'SomeOne@Erols.com'})
    resp = TEST_CLIENT.patch(ep.RESET_PW_W_NS, json=args)
    assert resp.status_code == OK
    assert resp.json == {ud.MESSAGE: 'Password reset.'}
    mock_reset.assert_called_once_with('someone@erols.com', 'tok',
                                       'NewPass123!')


@patch.object(ud.pw, 'reset_pw', autospec=True,
              side_effect=ConnectionError(SECRET))
def test_reset_db_down(mock_reset):
    _assert_hidden_500(TEST_CLIENT.patch(ep.RESET_PW_W_NS, json=RESET_ARGS))


# --- password-reset request ---

@patch.object(ud.pwr, 'send_pw_reset', autospec=True,
              side_effect=ValueError(f'Bad URL for password reset: {SECRET}'))
@patch.object(ud.pw, 'create_pw_reset_token', autospec=True,
              return_value='tok')
def test_reset_request_misconfigured(mock_tok, mock_send):
    resp = TEST_CLIENT.get(f'{ep.PW_RESET_TOK_W_NS}/someone@erols.com')
    _assert_hidden_500(resp)


# --- contact form ---

def test_contact_missing_field():
    resp = TEST_CLIENT.post(ep.CONTACT_W_NS, json={ep.EMAIL: 'a@b.com'})
    assert resp.status_code == NOT_ACCEPTABLE


def test_contact_no_body():
    assert TEST_CLIENT.post(ep.CONTACT_W_NS).status_code == NOT_ACCEPTABLE


@patch.object(ud, 'process_contact_form', autospec=True,
              side_effect=ContactFormError('No subject provided.'))
def test_contact_form_error(mock_process):
    resp = TEST_CLIENT.post(ep.CONTACT_W_NS, json=CONTACT_ARGS)
    assert resp.status_code == NOT_ACCEPTABLE
    assert 'No subject provided.' in resp.json['message']


@patch.object(ud, 'process_contact_form', autospec=True,
              side_effect=ValueError(f'Bad client code: {SECRET}'))
def test_contact_server_error(mock_process):
    _assert_hidden_500(TEST_CLIENT.post(ep.CONTACT_W_NS, json=CONTACT_ARGS))
