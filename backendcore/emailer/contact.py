"""
The contact form: store each request, then email it to sales.
"""
import logging
from datetime import datetime
from typing import Optional

import backendcore.common.time_fmts as tfmt
import backendcore.data.db_connect as dbc
from backendcore.common.clients import get_client_db, get_sales_email
from backendcore.security.utils import naive_dt_from_db

from backendcore.emailer.api_send import send_mail

logger = logging.getLogger(__name__)

CONTACT_COLLECT = 'contact_requests'

# Fields of a stored contact request:
EMAIL = 'email'
SUBJECT = 'subject'
MESSAGE = 'message'
PROJECT = 'project'
RECEIVED = 'received'  # naive UTC datetime


def add_contact_to_db(email: str,
                      subject: str,
                      message: str,
                      project: str = None,
                      ) -> Optional[str]:
    """
    Stores a contact request in the client's database.
    Returns the new record's id, or None if this client has no database.
    """
    db_nm = get_client_db()
    if not db_nm:
        logger.warning('This client has no database: contact request %r '
                       'was not stored.', subject)
        return None
    return dbc.create(db_nm, CONTACT_COLLECT, {
        EMAIL: email,
        SUBJECT: subject,
        MESSAGE: message,
        # The SQL driver can't infer a column type from None.
        PROJECT: project or '',
        RECEIVED: tfmt.now(),
    })


def fetch_contacts() -> list:
    """
    All stored contact requests, oldest first (empty if this client has
    no database). `received` comes back as an ISO 8601 UTC string ending
    in 'Z', whichever database stored it.
    """
    db_nm = get_client_db()
    if not db_nm:
        return []
    timed = []
    for contact in dbc.read(db_nm, CONTACT_COLLECT, no_id=True):
        received = None
        if contact.get(RECEIVED):
            received = naive_dt_from_db(time_rec=contact[RECEIVED])
            contact[RECEIVED] = received.isoformat() + 'Z'
        timed.append((received or datetime.min, contact))
    timed.sort(key=lambda pair: pair[0])
    return [contact for _, contact in timed]


def send_contact_email(email: str,
                       subject: str,
                       message: str,
                       project: str = None,
                       ):
    """
    Sends the information provided by the sender to the backend client's
    sales email. Returns SendGrid's status code, or None if nothing was
    sent.
    """
    to_email = get_sales_email()
    if not to_email:
        logger.warning('SALES_EMAIL is not set: contact request %r was '
                       'not emailed.', subject)
        return None
    resp = send_mail(to_emails=to_email,
                     subject=subject,
                     content=message,
                     reply_email=email)
    return resp


class ContactFormError(ValueError):
    """
    The contact form is missing a required field.
    """


def process_contact_form(email: str,
                         subject: str,
                         message: str,
                         project: str = None,
                         ) -> None:
    """
    Stores the contact request, then emails it to the client's sales
    address. Storing comes first, so a failed email doesn't lose the
    request; a failed store is logged and the email is still sent.
    Email, subject and message fields are mandatory, whereas project is
    optional.
    """
    if not email:
        raise ContactFormError("No email provided.")
    elif not subject:
        raise ContactFormError("No subject provided.")
    elif not message:
        raise ContactFormError("No message provided.")
    try:
        add_contact_to_db(email, subject, message, project)
    except Exception:
        logger.exception('Could not store contact request %r.', subject)
    send_contact_email(email, subject, message, project)
