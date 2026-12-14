"""
Tests for pw_rest module.
"""
from unittest.mock import patch

import pytest

import backendcore.emailer.pw_reset as pwr

BACKENDCORE_EMAILER = 'backendcore.emailer'

TEST_EMAIL = 'test@example.com'
ABRITARY_RESET_TIME = 10
FAKE_RESET_TOKEN = 'kjshjkaskashf'
BAD_METHOD = 'Bad method!'

FAKE_BASE_URL = 'https://prod.server.com'
FAKE_TEST_URL = 'https://test.server.com'


def test_is_valid_mail_method():
    for method in pwr.VALID_MAIL_METHODS:
        assert pwr.is_valid_mail_method(method)


def test_is_not_valid_mail_method():
    assert not pwr.is_valid_mail_method(BAD_METHOD)


def test_check_for_slash():
    assert pwr.check_for_slash(FAKE_BASE_URL).endswith('/')


@patch(f'{BACKENDCORE_EMAILER}.pw_reset.get_base_url',
       autospec=True, return_value=FAKE_BASE_URL)
def test_base_url_test_false(mock_get_base_url):
    assert pwr.set_base_url(False).startswith(FAKE_BASE_URL)


@patch(f'{BACKENDCORE_EMAILER}.pw_reset.get_test_url',
       autospec=True, return_value=FAKE_TEST_URL)
def test_base_url_test_true(mock_get_test_url, monkeypatch):
    monkeypatch.setenv(pwr.ALLOW_TEST_RESET_URL, '1')
    assert pwr.set_base_url(True).startswith(FAKE_TEST_URL)


@patch(f'{BACKENDCORE_EMAILER}.pw_reset.get_test_url',
       autospec=True, return_value=FAKE_TEST_URL)
@patch(f'{BACKENDCORE_EMAILER}.pw_reset.get_base_url',
       autospec=True, return_value=FAKE_BASE_URL)
def test_base_url_test_not_allowed(mock_get_base_url, mock_get_test_url,
                                   monkeypatch):
    """
    Without ALLOW_TEST_RESET_URL, a request for the test front end gets
    the real one.
    """
    monkeypatch.delenv(pwr.ALLOW_TEST_RESET_URL, raising=False)
    assert pwr.set_base_url(True).startswith(FAKE_BASE_URL)
    monkeypatch.setenv(pwr.ALLOW_TEST_RESET_URL, '0')
    assert pwr.set_base_url(True).startswith(FAKE_BASE_URL)


@patch(f'{BACKENDCORE_EMAILER}.pw_reset.get_base_url',
       autospec=True, return_value='')
def test_empty_url(mock_get_base_url):
    with pytest.raises(ValueError):
        pwr.set_base_url(True)


@patch(f'{BACKENDCORE_EMAILER}.api_send.send_mail',
       autospec=True, return_value='Not none')
def test_send_pw_reset(mock_send_mail):
    ret = pwr.send_pw_reset(FAKE_RESET_TOKEN, TEST_EMAIL, ABRITARY_RESET_TIME)
    assert ret is not None


def test_send_pw_reset_no_tok():
    with pytest.raises(ValueError):
        pwr.send_pw_reset('', TEST_EMAIL, ABRITARY_RESET_TIME)


def test_send_pw_reset_bad_method():
    with pytest.raises(ValueError):
        pwr.send_pw_reset(FAKE_RESET_TOKEN, TEST_EMAIL,
                          ABRITARY_RESET_TIME, method=BAD_METHOD)


@patch(f'{BACKENDCORE_EMAILER}.pw_reset.get_base_url',
       autospec=True, return_value=FAKE_BASE_URL)
@patch(f'{BACKENDCORE_EMAILER}.pw_reset.send_email', autospec=True)
def test_reset_link_is_encoded(mock_send_email, mock_get_base_url):
    """
    An address with '+' or '&' can't break the link or add parameters.
    """
    tricky = 'a+b&pwResetToken=evil@example.com'
    pwr.send_pw_reset(FAKE_RESET_TOKEN, tricky, ABRITARY_RESET_TIME)
    message = mock_send_email.call_args.args[1]
    assert 'id=a%2Bb%26pwResetToken%3Devil%40example.com' in message
    assert f'pwResetToken={FAKE_RESET_TOKEN}' in message
    assert message.count('pwResetToken=') == 1
