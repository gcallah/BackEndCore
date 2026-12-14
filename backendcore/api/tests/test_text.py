from http.client import (
    FORBIDDEN,
    OK,
)

from unittest.mock import patch

import backendcore.api.endpoints as ep
import backendcore.api.text as txt
from backendcore.api.constants import (
    DELETE,
    FIELDS,
    FORM,
    MESSAGE,
    READ,
    UPDATE,
)
from backendcore.text.fields import EDITOR, TEXT_DISP_NAME

TEST_CLIENT = ep.app.test_client()

TEXT_URL = f'/{TEXT_DISP_NAME}'
SEC_MANAGER = 'backendcore.security.sec_manager2'
TEXT_QUERY = 'backendcore.text.query'
TEST_TITLE = 'About'
UPDATE_URL = f'{TEXT_URL}/{UPDATE}/{TEST_TITLE}'
DELETE_URL = f'{TEXT_URL}/{DELETE}/{TEST_TITLE}'
NEW_TEXT = {'text': 'Some new text'}


def test_text_fields():
    resp = TEST_CLIENT.get(f'{TEXT_URL}/{FIELDS}')
    assert resp.status_code == OK
    assert txt.TEXT_FIELDS in resp.json


def test_text_form():
    resp = TEST_CLIENT.get(f'{TEXT_URL}/{FORM}')
    assert resp.status_code == OK
    assert txt.TEXT_FORM in resp.json


@patch(f'{TEXT_QUERY}.fetch_dict', autospec=True, return_value={})
def test_text_read(mock_fetch_dict):
    resp = TEST_CLIENT.get(f'{TEXT_URL}/{READ}')
    assert resp.status_code == OK
    assert txt.TEXT_READ in resp.json


def test_update_without_auth_key_is_forbidden():
    """
    No auth key and no editor used to raise ValueError (a 500).
    """
    resp = TEST_CLIENT.put(UPDATE_URL, json=NEW_TEXT)
    assert resp.status_code == FORBIDDEN


def test_delete_without_auth_key_is_forbidden():
    resp = TEST_CLIENT.delete(DELETE_URL, json={})
    assert resp.status_code == FORBIDDEN


@patch(f'{SEC_MANAGER}.is_permitted', autospec=True,
       side_effect=ValueError('Value missing for auth_key'))
def test_update_missing_credentials_is_forbidden(mock_is_permitted):
    resp = TEST_CLIENT.put(UPDATE_URL, json={**NEW_TEXT, EDITOR: 'a@b.com'})
    assert resp.status_code == FORBIDDEN


@patch(f'{SEC_MANAGER}.is_permitted', autospec=True, return_value=False)
def test_update_not_permitted(mock_is_permitted):
    resp = TEST_CLIENT.put(UPDATE_URL, json={**NEW_TEXT, EDITOR: 'a@b.com'})
    assert resp.status_code == FORBIDDEN


@patch(f'{TEXT_QUERY}.update', autospec=True)
@patch(f'{SEC_MANAGER}.is_permitted', autospec=True, return_value=True)
def test_update_permitted(mock_is_permitted, mock_update):
    resp = TEST_CLIENT.put(UPDATE_URL, json={**NEW_TEXT, EDITOR: 'a@b.com'})
    assert resp.status_code == OK
    assert resp.json[MESSAGE] == txt.TEXT_UPDATED
    mock_update.assert_called_once()


@patch(f'{TEXT_QUERY}.delete', autospec=True)
@patch(f'{SEC_MANAGER}.is_permitted', autospec=True, return_value=True)
def test_delete_permitted(mock_is_permitted, mock_delete):
    resp = TEST_CLIENT.delete(DELETE_URL, json={EDITOR: 'a@b.com'})
    assert resp.status_code == OK
    assert resp.json[MESSAGE] == txt.TEXT_DELETED
    mock_delete.assert_called_once_with(TEST_TITLE)
