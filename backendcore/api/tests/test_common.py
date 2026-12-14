
"""
Tests for api_common.py.
"""
import pytest
from unittest.mock import patch

import backendcore.api.common as acmn

TEST_KEY = 'some key'
TEST_ID = 'iVince0318'


class Request(object):
    def __init__(self):
        self.headers = {acmn.AUTH: TEST_KEY}
        self.json = {acmn.EMAIL: TEST_ID}


REQUEST = Request()


def test_make_md_link():
    assert acmn.make_md_link('text', 'url') == '[text](url)'


def test_get_args_from_str():
    args = acmn.get_args_from_str('arg1=val1&arg2=val2')
    assert args['arg1'] == 'val1'
    assert args['arg2'] == 'val2'


def test_bad_args_from_str():
    with pytest.raises(ValueError):
        acmn.get_args_from_str('arg1&arg2')


def test_list_from_sep_args():
    assert acmn.list_from_sep_args('1,2,3') == ['1', '2', '3']


def test_list_from_sep_args_diff_sep():
    assert acmn.list_from_sep_args('1/2/3', sep='/') == ['1', '2', '3']


def test_get_auth_key_and_user():
    (auth_key, user_id) = acmn.get_auth_key_and_user(REQUEST)
    assert auth_key == TEST_KEY
    assert user_id == TEST_ID


FETCH_ID = 'backendcore.users.query.fetch_id_by_auth_key'


def _real_request(**kwargs):
    """
    A real Flask request (the fake above lacks get_json).
    """
    import backendcore.api.endpoints as ep
    return ep.app.test_request_context('/', **kwargs)


def test_get_auth_key_and_user_no_body_no_key():
    """
    Used to crash: reading .json without a JSON body, then looking up a
    user by a missing key.
    """
    with _real_request(method='GET') as ctx:
        assert acmn.get_auth_key_and_user(ctx.request) == (None, None)


def test_get_auth_key_and_user_not_json():
    with _real_request(method='POST', data='hello',
                       content_type='text/plain') as ctx:
        assert acmn.get_auth_key_and_user(ctx.request) == (None, None)


def test_get_auth_key_and_user_from_key():
    with patch(FETCH_ID, autospec=True, return_value=TEST_ID) as mock_fetch:
        with _real_request(method='GET',
                           headers={acmn.AUTH: TEST_KEY}) as ctx:
            assert acmn.get_auth_key_and_user(ctx.request) == (TEST_KEY,
                                                               TEST_ID)
    mock_fetch.assert_called_once_with(TEST_KEY)


@pytest.mark.parametrize('body', [
    {acmn.USER_ID: TEST_ID},
    {acmn.EMAIL: TEST_ID},
    {acmn.USER_ID: TEST_ID, acmn.EMAIL: 'other@example.com'},
])
def test_get_auth_key_and_user_from_body(body):
    with patch(FETCH_ID, autospec=True) as mock_fetch:
        with _real_request(method='PUT', json=body,
                           headers={acmn.AUTH: TEST_KEY}) as ctx:
            assert acmn.get_auth_key_and_user(ctx.request) == (TEST_KEY,
                                                               TEST_ID)
    mock_fetch.assert_not_called()
