"""
Contains methods that otherwise have no home.

All times here are naive datetimes in UTC: that is how we store them,
and comparing them with anything else (local time, another zone) shifts
every expiry check by the UTC offset.
"""
import string
import secrets

from datetime import datetime, timezone

import backendcore.common.time_fmts as tfmt
import backendcore.data.db_connect as dbc

SALT_LEN = 256


def gen_salt() -> str:
    alphanum = string.ascii_letters + string.digits
    return ''.join(secrets.choice(alphanum) for _ in range(SALT_LEN))


def now() -> datetime:
    """
    Generates "now" as a naive datetime in UTC.
    """
    return tfmt.now()


def naive_dt_from_db(time_rec=None, time_part=None) -> datetime:
    """
    Turn a stored timestamp into a naive UTC datetime.
    MongoDB hands back an aware UTC time ('...Z'); SQLite a naive UTC
    one. Both come out the same way, comparable with `now()`.
    """
    if not time_part:
        time_part = dbc.time_str_from_rec(time_rec)
    if time_part is None:
        raise ValueError(f'Invalid time record: {time_rec}')
    issue_time = tfmt.iso_time_from_js_time(time_part)
    if issue_time.tzinfo is not None:
        issue_time = issue_time.astimezone(timezone.utc)
    return issue_time.replace(tzinfo=None)
