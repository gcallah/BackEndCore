"""
Protocol pass phrases, API keys and codes, and feature passwords are
stored only as hashes; legacy plain-text records still work and can be
migrated.
"""
import random

import backendcore.data.db_connect as dbc
import backendcore.security.feature_password as ftpw
import backendcore.security.sec_manager as sm
import backendcore.security.secret_hash as sh

PHRASE = 'open sesame, please'
API_KEY = 'api-key-0123456789abcdef'
CODE = 'code-424242'


def _secretive_checks():
    return sm.ActionChecks(pass_phrase=True, this_phrase=PHRASE,
                           api_key=True, valid_api_keys=[API_KEY],
                           codes={'door': CODE})


def _assert_checks_work(checks):
    assert checks.is_valid_pass_phrase('u', PHRASE)
    assert not checks.is_valid_pass_phrase('u', PHRASE + '!')
    assert checks.is_valid_api_key('u', API_KEY)
    assert not checks.is_valid_api_key('u', 'some-other-key-012345')
    assert checks.is_valid_code('u', CODE)
    assert not checks.is_valid_code('u', 'code-0')


def test_protocol_secrets_stored_hashed():
    stored = _secretive_checks().to_json()
    for secret in (PHRASE, API_KEY, CODE):
        assert secret not in str(stored)
    assert sh.is_hashed(stored[sm.PASSWORD])
    assert all(sh.is_hashed(k) for k in stored[sm.API_KEYS])
    assert all(sh.is_hashed(c) for c in stored[sm.CODES].values())


def test_protocol_checks():
    _assert_checks_work(_secretive_checks())


def test_reloaded_protocol_not_double_hashed():
    """
    A protocol read back from the DB keeps its hashes as they are.
    """
    stored = _secretive_checks().to_json()
    reloaded = sm.checks_from_json(stored)
    assert reloaded.to_json() == stored
    _assert_checks_work(reloaded)


def test_legacy_plain_text_protocol_still_works():
    legacy = {sm.PASS_PHRASE: True, sm.PASSWORD: PHRASE,
              sm.API_KEY: True, sm.API_KEYS: [API_KEY],
              sm.CODES: {'door': CODE}}
    _assert_checks_work(sm.checks_from_json(legacy))


def test_no_phrase_never_matches():
    checks = sm.ActionChecks(pass_phrase=True, this_phrase='')
    assert not checks.is_valid_pass_phrase('u', '')


def test_protocol_migration():
    name = f'legacy_protocol_{random.randint(0, 10**9)}'
    dbc.create(sm.SEC_DB, sm.SEC_COLLECT, {
        sm.PROT_NM: name,
        sm.READ: {sm.PASS_PHRASE: True, sm.PASSWORD: PHRASE,
                  sm.API_KEY: True, sm.API_KEYS: [API_KEY],
                  sm.CODES: {'door': CODE}},
    })
    try:
        assert sm.hash_stored_secrets() >= 1
        raw = dbc.read_one(sm.SEC_DB, sm.SEC_COLLECT, {sm.PROT_NM: name})
        for secret in (PHRASE, API_KEY, CODE):
            assert secret not in str(raw)
        _assert_checks_work(sm.checks_from_json(raw[sm.READ]))
        assert sm.hash_stored_secrets() == 0  # nothing left to do
    finally:
        dbc.delete(sm.SEC_DB, sm.SEC_COLLECT, {sm.PROT_NM: name})
        sm.protocols.clear()


def _user():
    return f'ftpw{random.randint(0, 10**9)}@erols.com'


def test_feature_password_stored_hashed():
    user = _user()
    pw = 'A long feature password'
    _id = ftpw.add_password(pw, user)
    try:
        raw = dbc.read_one(ftpw.FT_PW_DB, ftpw.FT_PW_COLLECTION,
                           {ftpw.USER: user})
        assert raw[ftpw.PSWD] != pw and sh.is_hashed(raw[ftpw.PSWD])
        assert ftpw.phrase_ok(ftpw.ADD_DSRC, pw, user)
        assert not ftpw.phrase_ok(ftpw.ADD_DSRC, pw, _user())
    finally:
        ftpw.del_password_by_id(_id)


def test_feature_password_migration():
    user = _user()
    pw = 'A legacy plain-text password'
    dbc.create(ftpw.FT_PW_DB, ftpw.FT_PW_COLLECTION,
               {ftpw.PSWD: pw, ftpw.USER: user, ftpw.FEATURE: ftpw.ADD_DSRC})
    try:
        assert not ftpw.phrase_ok(ftpw.ADD_DSRC, pw, user)  # plain: refused
        assert ftpw.hash_stored_passwords() >= 1
        raw = dbc.read_one(ftpw.FT_PW_DB, ftpw.FT_PW_COLLECTION,
                           {ftpw.USER: user})
        assert sh.is_hashed(raw[ftpw.PSWD])
        assert ftpw.phrase_ok(ftpw.ADD_DSRC, pw, user)
        assert ftpw.hash_stored_passwords() == 0
    finally:
        dbc.delete_many(ftpw.FT_PW_DB, ftpw.FT_PW_COLLECTION,
                        {ftpw.USER: user})
