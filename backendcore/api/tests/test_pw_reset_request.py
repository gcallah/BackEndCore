"""
GET /UserData/pw_reset_token/<email>: a caller's ?test= must not redirect
a real user's reset link unless the server allows it.
"""
from http.client import OK
from unittest.mock import patch

import pytest

import backendcore.api.endpoints as ep
import backendcore.api.user_data as ud
import backendcore.emailer.pw_reset as pwr

TEST_CLIENT = ep.app.test_client()
REAL_SITE = 'https://real.example.com/'
TEST_SITE = 'https://test.example.com/'
EMAIL = 'someone@erols.com'


def _sent_link(query: str = '') -> str:
    """
    Requests a reset and returns the body of the email that went out.
    """
    with patch.object(ud.pw, 'create_pw_reset_token', autospec=True,
                      return_value='tok'), \
         patch.object(pwr, 'get_base_url', return_value=REAL_SITE), \
         patch.object(pwr, 'get_test_url', return_value=TEST_SITE), \
         patch.object(pwr, 'send_email', autospec=True) as mock_send:
        resp = TEST_CLIENT.get(f'{ep.PW_RESET_TOK_W_NS}/{EMAIL}{query}')
    assert resp.status_code == OK
    return mock_send.call_args.args[1]


@pytest.mark.parametrize('query', ['', '?test=1', '?test=true'])
def test_test_link_refused_by_default(query, monkeypatch):
    monkeypatch.delenv(pwr.ALLOW_TEST_RESET_URL, raising=False)
    message = _sent_link(query)
    assert REAL_SITE in message
    assert TEST_SITE not in message


@pytest.mark.parametrize('query, site', [
    ('?test=1', TEST_SITE), ('?test=TRUE', TEST_SITE),
    ('', REAL_SITE), ('?test=0', REAL_SITE), ('?test=false', REAL_SITE),
])
def test_test_link_when_server_allows(query, site, monkeypatch):
    monkeypatch.setenv(pwr.ALLOW_TEST_RESET_URL, '1')
    assert site in _sent_link(query)
