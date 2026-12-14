from unittest.mock import patch

import pytest

import backendcore.common.clients as cl
import backendcore.common.valid as vld

BAD_CODE = 'Surely not a good client code'
NO_DB_CODE = 'NODB'


def test_get_client_code():
    assert cl.get_client_code() in cl.VALID_CODES


def test_get_client_db():
    for code in cl.CODES_W_DB:
        cl.client_code = code
        assert cl.get_client_db() in cl.VALID_DBS


@patch.dict(cl.CLIENT_TABLE, {NO_DB_CODE: {cl.DB_NM: None}})
def test_get_client_no_db():
    cl.client_code = NO_DB_CODE
    assert cl.get_client_db() is None


def test_get_client_db_bad_code():
    cl.client_code = BAD_CODE
    with pytest.raises(ValueError):
        cl.get_client_db()


def test_get_sales_email(monkeypatch):
    cl.client_code = cl.DMM
    monkeypatch.setenv(cl.SALES_EMAIL_VAR, 'sales@example.com')
    assert vld.is_valid_email(cl.get_sales_email())


def test_get_no_sales_email(monkeypatch):
    cl.client_code = cl.DMM
    monkeypatch.delenv(cl.SALES_EMAIL_VAR, raising=False)
    assert cl.get_sales_email() is None


def test_get_sales_email_bad_code():
    cl.client_code = BAD_CODE
    with pytest.raises(ValueError):
        cl.get_sales_email()
