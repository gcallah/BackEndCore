"""
Authorize user to update a resource.
Will connect to our db to authenticate...
for now we just have a single OK phrase,
since we just have a single use case.
"""
from backendcore.common.constants import CREATE_DATE
import backendcore.common.time_fmts as tfmt
import backendcore.data.db_connect as dbc
import backendcore.security.secret_hash as sh

from backendcore.security.constants import (
    ADD_DSRC,
)

MIN_PHRASE_LEN = 12
TEST_GOOD_PHRASE = 'Come on, Beanie!'
FT_PW_COLLECTION = 'auth_keys'
PSWD = 'key'
USER = 'user'
EXPIRE_DATE = 'expire_date'
FEATURE = 'feature'

FEATURES = [ADD_DSRC]  # just one as of now

FT_PW_DB = dbc.USER_DB  # in case we ever move it!


def fetch_by_password(password: str, user_id: str):
    """
    Fetch `user_id`'s record whose password is `password`, or None.
    Only hashes are stored, so this checks each of the user's records.
    """
    for rec in dbc.read(FT_PW_DB, FT_PW_COLLECTION,
                        filters={USER: user_id}):
        if sh.verify_secret(password, rec.get(PSWD)):
            return rec
    return None


def is_valid_password(password):
    """
    Capture our requirements here.
    """
    if not isinstance(password, str):
        return False
    if len(password) < MIN_PHRASE_LEN:
        return False
    return True


def is_valid_feature(feature):
    return feature in FEATURES


def del_password_by_id(_id: str):
    return dbc.delete_by_id(FT_PW_DB, FT_PW_COLLECTION, _id)


def add_password(password: str, user: str,
                 expire_date=None, feature=ADD_DSRC):
    """
    Add a password and return the object id, or
    None if we fail.
    """
    if not is_valid_password(password):
        return None
    # we may want to validate user exists, but we need to think it
    # through carefully!
    if not is_valid_feature(feature):
        return None
    return dbc.create(FT_PW_DB,
                      FT_PW_COLLECTION,
                      {PSWD: sh.hash_secret(password),
                       USER: user,
                       CREATE_DATE:
                       tfmt.get_today(),
                       EXPIRE_DATE: None,
                       FEATURE: feature})


def password_exists(password: str, user_id: str):
    """
    Is this password already in the user DB?
    Returns True is so, else False.
    """
    return fetch_by_password(password, user_id) is not None


def phrase_ok(feature, phrase, user_id):
    # In the future, we will handle this differently.
    # So don't eliminate it and call `password_exists` instead!
    return password_exists(phrase, user_id)


def hash_stored_passwords() -> int:
    """
    One-off migration: replaces feature passwords still stored as plain
    text with their hashes. Safe to run repeatedly. Returns how many it
    rewrote.
    """
    rewritten = 0
    for rec in dbc.read(FT_PW_DB, FT_PW_COLLECTION):
        plain = rec.get(PSWD)
        if isinstance(plain, str) and plain and not sh.is_hashed(plain):
            dbc.update(FT_PW_DB, FT_PW_COLLECTION,
                       {PSWD: plain, USER: rec.get(USER)},
                       {PSWD: sh.hash_secret(plain)})
            rewritten += 1
    return rewritten
