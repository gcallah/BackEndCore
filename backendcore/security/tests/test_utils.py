from datetime import datetime, timedelta, timezone

from unittest.mock import patch

import pytest

import backendcore.security.utils as utl


def test_gen_salt():
    assert isinstance(utl.gen_salt(), str)


def test_now():
    assert isinstance(utl.now(), datetime)


TEST_DATE = '2001-01-01'


@patch('backendcore.data.db_connect.time_str_from_rec',
       return_value=TEST_DATE, autospec=True)
def test_naive_dt_from_db(mock_extract_date):
    """
    This test should be improved to check the right 'sort' of
    date comes out the other end.
    """
    assert utl.naive_dt_from_db(time_part=TEST_DATE)


@pytest.mark.parametrize('stored, expected', [
    # MongoDB hands back aware UTC times with a 'Z' suffix:
    ('2026-01-15T12:00:00Z', datetime(2026, 1, 15, 12, 0)),
    # ...in summer too (no daylight-saving shift):
    ('2026-07-15T12:00:00Z', datetime(2026, 7, 15, 12, 0)),
    # SQLite hands back naive UTC times:
    ('2026-01-15T12:00:00', datetime(2026, 1, 15, 12, 0)),
    # Any other offset is converted to UTC:
    ('2026-01-15T12:00:00+05:00', datetime(2026, 1, 15, 7, 0)),
])
def test_naive_dt_from_db_is_utc(stored, expected):
    dt = utl.naive_dt_from_db(time_part=stored)
    assert dt == expected
    assert dt.tzinfo is None


def test_now_is_naive_utc():
    t = utl.now()
    assert t.tzinfo is None
    assert abs(t - datetime.now(timezone.utc).replace(tzinfo=None)) \
        < timedelta(seconds=5)
