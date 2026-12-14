import random
from datetime import datetime
import pytest
from unittest.mock import Mock, patch

import backendcore.data.db_connect as dbc
import backendcore.emailer.contact as ct
from backendcore.common.clients import get_client_db

TEST_EMAIL = 'tester@test.com'
TEST_SUBJECT = 'fake subject'
TEST_MESSAGE = 'fake message'
TEST_PROJECT = 'fake project'


@patch('backendcore.emailer.contact.add_contact_to_db', autospec=True)
@patch('backendcore.emailer.contact.send_contact_email', autospec=True)
def test_process_contact_form(mock_email, mock_store):
    ct.process_contact_form(TEST_EMAIL, TEST_SUBJECT, TEST_MESSAGE,
                            TEST_PROJECT)
    mock_store.assert_called_once_with(TEST_EMAIL, TEST_SUBJECT,
                                       TEST_MESSAGE, TEST_PROJECT)
    mock_email.assert_called_once_with(TEST_EMAIL, TEST_SUBJECT,
                                       TEST_MESSAGE, TEST_PROJECT)


@patch('backendcore.emailer.contact.send_mail', autospec=True)
@patch('backendcore.emailer.contact.get_sales_email', autospec=True,
       return_value=None)
def test_send_contact_email_no_sales_email(mock_sales, mock_send):
    """
    With no SALES_EMAIL, skip the send instead of mailing to None.
    """
    assert ct.send_contact_email(TEST_EMAIL, TEST_SUBJECT,
                                 TEST_MESSAGE) is None
    mock_send.assert_not_called()


@patch('backendcore.emailer.contact.send_mail', autospec=True,
       return_value=202)
@patch('backendcore.emailer.contact.get_sales_email', autospec=True,
       return_value='sales@example.com')
def test_send_contact_email(mock_sales, mock_send):
    assert ct.send_contact_email(TEST_EMAIL, TEST_SUBJECT,
                                 TEST_MESSAGE) == 202
    mock_send.assert_called_once_with(to_emails='sales@example.com',
                                      subject=TEST_SUBJECT,
                                      content=TEST_MESSAGE,
                                      reply_email=TEST_EMAIL)


def _unique_subject():
    return f'contact test {random.randint(0, 10**12)}'


def _delete_contacts(subject):
    dbc.delete_many(get_client_db(), ct.CONTACT_COLLECT,
                    {ct.SUBJECT: subject})


def test_add_contact_to_db_stores_request():
    subject = _unique_subject()
    try:
        assert ct.add_contact_to_db(TEST_EMAIL, subject, TEST_MESSAGE,
                                    TEST_PROJECT)
        stored = [c for c in ct.fetch_contacts()
                  if c[ct.SUBJECT] == subject]
        assert len(stored) == 1
        assert stored[0][ct.EMAIL] == TEST_EMAIL
        assert stored[0][ct.MESSAGE] == TEST_MESSAGE
        assert stored[0][ct.PROJECT] == TEST_PROJECT
        # The same form from MongoDB or SQL: an ISO UTC string.
        assert stored[0][ct.RECEIVED].endswith('Z')
        datetime.fromisoformat(stored[0][ct.RECEIVED].replace('Z', ''))
    finally:
        _delete_contacts(subject)


def test_add_contact_to_db_without_project():
    subject = _unique_subject()
    try:
        assert ct.add_contact_to_db(TEST_EMAIL, subject, TEST_MESSAGE)
        stored = [c for c in ct.fetch_contacts()
                  if c[ct.SUBJECT] == subject]
        assert stored[0][ct.PROJECT] == ''
    finally:
        _delete_contacts(subject)


@patch('backendcore.data.db_connect.create', autospec=True)
@patch('backendcore.emailer.contact.get_client_db', autospec=True,
       return_value=None)
def test_add_contact_to_db_no_client_db(mock_db, mock_create):
    assert ct.add_contact_to_db(TEST_EMAIL, TEST_SUBJECT,
                                TEST_MESSAGE) is None
    mock_create.assert_not_called()
    assert ct.fetch_contacts() == []


def test_process_contact_form_stores_before_emailing():
    calls = Mock()
    with patch.object(ct, 'add_contact_to_db', autospec=True,
                      side_effect=lambda *a: calls.store()), \
         patch.object(ct, 'send_contact_email', autospec=True,
                      side_effect=lambda *a: calls.send()):
        ct.process_contact_form(TEST_EMAIL, TEST_SUBJECT, TEST_MESSAGE)
    assert [c[0] for c in calls.mock_calls] == ['store', 'send']


@patch('backendcore.emailer.contact.send_contact_email', autospec=True)
@patch('backendcore.emailer.contact.add_contact_to_db', autospec=True,
       side_effect=ConnectionError('database down'))
def test_process_contact_form_emails_when_store_fails(mock_store,
                                                      mock_send):
    ct.process_contact_form(TEST_EMAIL, TEST_SUBJECT, TEST_MESSAGE)
    mock_send.assert_called_once()


def test_fetch_contacts_oldest_first():
    subjects = [_unique_subject() for _ in range(3)]
    try:
        for subject in subjects:
            ct.add_contact_to_db(TEST_EMAIL, subject, TEST_MESSAGE)
        mine = [c[ct.SUBJECT] for c in ct.fetch_contacts()
                if c[ct.SUBJECT] in subjects]
        assert mine == subjects
    finally:
        for subject in subjects:
            _delete_contacts(subject)


@pytest.mark.parametrize('email, subject, message', [
    ('', 's', 'm'), ('a@b.com', '', 'm'), ('a@b.com', 's', ''),
])
def test_process_contact_form_missing_field(email, subject, message):
    with pytest.raises(ct.ContactFormError):
        ct.process_contact_form(email, subject, message)
