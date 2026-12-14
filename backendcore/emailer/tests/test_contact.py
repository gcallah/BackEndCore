from unittest.mock import patch

import backendcore.emailer.contact as ct

TEST_EMAIL = 'tester@test.com'
TEST_SUBJECT = 'fake subject'
TEST_MESSAGE = 'fake message'
TEST_PROJECT = 'fake project'


@patch('backendcore.emailer.contact.send_contact_email', autospec=True,
       return_val='Not none')
def test_process_contact_form(mock_email):
    # Empty test, TODO
    ct.process_contact_form(TEST_EMAIL, TEST_SUBJECT, TEST_MESSAGE,
                            TEST_PROJECT)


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
