"""
Manager of security protocols.
Each protocol has a unique name.
Attempts to add a name a second time will fail with a ValueError.
"""
import logging
import os
import threading
import time
from copy import deepcopy
from functools import wraps

from backendcore.common.constants import (  # noqa F401
    API_KEY,
    AUTH_KEY,
    CREATE,
    DELETE,
    PASS_PHRASE,
    READ,
    UPDATE,
    CODES,
)
from backendcore.common.clients import (
    get_client_db,
)
import backendcore.data.db_connect as dbc

import backendcore.security.api_key as apik
import backendcore.security.auth_key as ak
import backendcore.security.secret_hash as sh

logger = logging.getLogger(__name__)


IP_ADDRESS = 'ipAddress'
VALIDATE_USER = 'validateUser'

BAD_TYPE = 'Bad type for: '

VALIDATOR = 'validator'
IN_EFFECT = 'in_effect'

API_KEYS = 'api_keys'
PASSWORD = 'password'
PROT_NM = 'protocol_name'
SEC_COLLECT = 'security_protocols'
# Stored with a protocol, but never sent in API responses:
SECRET_FIELDS = [PASSWORD, API_KEYS, CODES]
USERS = 'users'


VALID_ACTIONS = [
    CREATE,
    READ,
    UPDATE,
    DELETE,
]

SEC_DB = get_client_db()

# The protocol cache: name -> SecProtocol. Reloaded from the DB once it
# is older than cache_seconds(), or right after this process changes a
# stored protocol, so other processes' changes show up without a restart.
# Rebound (never cleared) on reload, so readers never see it half-full.
protocols = {}
# Protocols registered in code with add() (not stored): kept on reload.
_local = {}
_loaded_at = None  # time.monotonic() of the last load; None: must load
_load_lock = threading.Lock()

PROTOCOL_CACHE_SECONDS = 'PROTOCOL_CACHE_SECONDS'
DEF_CACHE_SECONDS = 60


def cache_seconds() -> float:
    """
    How long loaded protocols are trusted before re-reading the DB:
    PROTOCOL_CACHE_SECONDS, default 60. 0 means re-read on every use.
    """
    try:
        return max(0.0, float(os.environ.get(PROTOCOL_CACHE_SECONDS,
                                             DEF_CACHE_SECONDS)))
    except ValueError:
        return DEF_CACHE_SECONDS


def _is_stale() -> bool:
    return (_loaded_at is None
            or time.monotonic() - _loaded_at >= cache_seconds())


def invalidate() -> None:
    """
    Make the next use of the protocols re-read them from the DB.
    """
    global _loaded_at
    _loaded_at = None


def _reload() -> None:
    """
    Re-read the stored protocols, keeping those registered in code.
    If the DB can't be read but an earlier load worked, keep serving
    that (until the next try, cache_seconds() later) rather than fail.
    """
    global protocols, _loaded_at
    with _load_lock:
        try:
            fresh = {}
            for protocol_json in dbc.read(SEC_DB, SEC_COLLECT, no_id=True):
                prot = protocol_from_json(protocol_json)
                fresh[prot.get_name()] = prot
        except Exception:
            if _loaded_at is None and not protocols:
                raise
            logger.exception('Could not reload security protocols: '
                             'using the ones loaded earlier.')
            _loaded_at = time.monotonic()
            return
        for name, prot in _local.items():
            fresh.setdefault(name, prot)  # the stored copy wins
        protocols = fresh
        _loaded_at = time.monotonic()


def needs_protocols(fn):
    """
    Should be used to decorate any function that directly uses the protocols.
    Functions that call functions that use the protocols don't need this
    decorator.
    """
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if _is_stale():
            _reload()
        return fn(*args, **kwargs)
    return wrapper


def is_valid_action(action: str):
    return action in VALID_ACTIONS


def _check_action(action: str) -> None:
    if not is_valid_action(action):
        raise ValueError(f'Invalid action: {action!r}; must be one of '
                         f'{VALID_ACTIONS}')


def _code_values(codes):
    """
    Codes are documented as {code_name: code}; a plain list also works.
    """
    return list(codes.values()) if isinstance(codes, dict) else list(codes)


def _hash_codes(codes):
    """
    `codes` with each code hashed (those from the DB already are).
    """
    if not codes:
        return codes
    if isinstance(codes, dict):
        return {name: sh.ensure_hashed(code, slow=False)
                for name, code in codes.items()}
    return [sh.ensure_hashed(code, slow=False) for code in codes]


class ActionChecks(object):
    """
    The defaults will mean no checks.
    """
    def __init__(self,
                 auth_key=False,
                 api_key=False,
                 valid_api_keys=None,
                 ip_address=None,
                 pass_phrase=False,
                 valid_users=None,
                 codes=None,
                 this_phrase=''):
        valid_api_keys = [] if valid_api_keys is None else valid_api_keys
        self.phrase = None
        if not isinstance(auth_key, bool):
            raise TypeError(f'{BAD_TYPE}{type(auth_key)=}')
        if not isinstance(api_key, bool):
            raise TypeError(f'{BAD_TYPE}{type(api_key)=}')
        if not isinstance(pass_phrase, bool):
            raise TypeError(f'{BAD_TYPE}{type(pass_phrase)=}')
        elif pass_phrase and this_phrase:
            # Only the hash is kept (and stored): plain text from code is
            # hashed here; values from the DB are already hashed.
            self.phrase = sh.ensure_hashed(this_phrase)
        if valid_users:
            if not isinstance(valid_users, list):
                raise TypeError(f'{BAD_TYPE}{type(valid_users)=}')
            for user in valid_users:
                if not isinstance(user, str):
                    raise TypeError(f'{BAD_TYPE}{type(user)=}')
        if valid_api_keys:
            if not isinstance(valid_api_keys, list):
                raise TypeError(f'{BAD_TYPE}{type(valid_api_keys)=}')
            for api_key_val in valid_api_keys:
                if not isinstance(api_key_val, str):
                    raise TypeError(f'{BAD_TYPE}{type(api_key_val)=}')
        if ip_address and not isinstance(ip_address, str):
            raise TypeError(f'{BAD_TYPE}{type(ip_address)=}')
        self.checks = {
            VALIDATE_USER: {
                IN_EFFECT: valid_users is not None,
                VALIDATOR: self.is_valid_user,
            },
            API_KEY: {
                IN_EFFECT: api_key,
                VALIDATOR: self.is_valid_api_key,
            },
            AUTH_KEY: {
                IN_EFFECT: auth_key,
                VALIDATOR: self.is_valid_auth_key,
            },
            PASS_PHRASE: {
                IN_EFFECT: pass_phrase,
                VALIDATOR: self.is_valid_pass_phrase,
            },
            CODES: {
                IN_EFFECT: codes is not None,
                VALIDATOR: self.is_valid_code,
            },
            # IP_ADDRESS: to be developed!
        }
        self.valid_users = valid_users
        self.valid_api_keys = [sh.ensure_hashed(k, slow=False)
                               for k in valid_api_keys]
        self.codes = _hash_codes(codes)

    def __str__(self):
        return str(self.checks)

    def to_json(self):
        json_checks = deepcopy(self.checks)
        for check in json_checks:
            json_checks[check] = json_checks[check][IN_EFFECT]
        if self.valid_users:
            json_checks[USERS] = self.valid_users
        if self.valid_api_keys:
            json_checks[API_KEYS] = self.valid_api_keys
        if self.phrase:
            json_checks[PASSWORD] = self.phrase
        # Kludge because we have two types of checks: those that store their
        # value only if they are active, and those that have a seperate value
        # to signifiy that they are active
        if self.codes:
            json_checks[CODES] = self.codes
        else:
            del json_checks[CODES]
        return json_checks

    def to_public_json(self):
        """
        Like to_json(), minus the secrets (pass phrase, API keys, codes):
        for API responses. to_json() is for storing in the DB.
        """
        json_checks = self.to_json()
        for secret in SECRET_FIELDS:
            json_checks.pop(secret, None)
        return json_checks

    def is_valid_auth_key(self, user_id: str, auth_key: str) -> bool:
        """
        Is `auth_key` this user's current, unexpired key? Missing values
        are simply not valid.
        """
        if not user_id or not auth_key:
            return False
        return ak.is_valid_key(user_id, auth_key)

    def is_valid_api_key(self, user_id: str, api_key: str) -> bool:
        return any(sh.verify_secret(api_key, stored)
                   for stored in self.valid_api_keys)

    def is_valid_pass_phrase(self, user_id: str, pass_phrase: str) -> bool:
        return sh.verify_secret(pass_phrase, self.phrase)

    def is_valid_user(self, user_id: str, user):
        """
        This method gets the user twice so the others can get it once!
        """
        valid = True  # by default all users are valid
        if self.valid_users:
            valid = user in self.valid_users
        return valid

    def is_valid_code(self, user_id: str, code: str):
        """
        This method compares the code passed to the dictionary of valid codes.
        Note that the dictionary is of the format: {code_name: code}.
        Also, we don't actually use the user_id
        """
        valid = True
        if self.codes:
            valid = any(sh.verify_secret(code, stored)
                        for stored in _code_values(self.codes))
        return valid

    def is_permitted(self, user_id: str, check_vals: dict) -> bool:
        """
        If any test fails return False.
        """
        for check, val in self.checks.items():
            if val[IN_EFFECT]:
                if check not in check_vals:
                    raise ValueError(f'Value missing for {check}')
                if not self.checks[check][VALIDATOR](user_id,
                                                     check_vals[check]):
                    logger.debug('is_permitted failing on %s', check)
                    return False
        return True

    def has_validate_user(self) -> bool:
        return self.checks[VALIDATE_USER][IN_EFFECT]


class SecProtocol(object):
    """
    The defaults will mean no checks for anything.
    """
    def __init__(self,
                 name,
                 create=ActionChecks(),
                 read=ActionChecks(),
                 update=ActionChecks(),
                 delete=ActionChecks()):
        if not isinstance(name, str):
            raise TypeError(f'{BAD_TYPE}{type(name)=}')
        self.name = name
        if not isinstance(create, ActionChecks):
            raise TypeError(f'{BAD_TYPE}{type(create)=}')
        self.create = create
        if not isinstance(read, ActionChecks):
            raise TypeError(f'{BAD_TYPE}{type(read)=}')
        self.read = read
        if not isinstance(update, ActionChecks):
            raise TypeError(f'{BAD_TYPE}{type(update)=}')
        self.update = update
        if not isinstance(delete, ActionChecks):
            raise TypeError(f'{BAD_TYPE}{type(delete)=}')
        self.delete = delete

    def to_json(self):
        prot = {
            PROT_NM: self.name,
            CREATE: self.create.to_json(),
            READ: self.read.to_json(),
            UPDATE: self.update.to_json(),
            DELETE: self.delete.to_json(),
        }
        return prot

    def to_public_json(self):
        """
        Like to_json(), minus each action's secrets: for API responses.
        """
        return {
            PROT_NM: self.name,
            CREATE: self.create.to_public_json(),
            READ: self.read.to_public_json(),
            UPDATE: self.update.to_public_json(),
            DELETE: self.delete.to_public_json(),
        }

    def get_name(self):
        return self.name

    def is_permitted(self,
                     action: str,
                     user_id: str,
                     check_vals: dict,
                     ) -> bool:
        """
        Raises ValueError for an action that isn't create, read, update
        or delete: a programming error, never "permitted".
        """
        _check_action(action)
        return getattr(self, action).is_permitted(user_id, check_vals)

    def is_valid_user(self, action: str, user_id: str) -> bool:
        """
        Must pass user_id to the action twice!
        """
        _check_action(action)
        return getattr(self, action).is_valid_user(user_id, user_id)

    @needs_protocols
    def add_user(self, user_id: str, actions: list):
        if actions is None:
            actions = VALID_ACTIONS
        for action in actions:
            if is_valid_action(action):
                if self.__dict__[action].has_validate_user():
                    action_list = f'{action}.{USERS}'
                    dbc.append_to_list(SEC_DB, SEC_COLLECT,
                                       filter_fld_nm=PROT_NM,
                                       filter_fld_val=self.name,
                                       list_nm=action_list,
                                       new_list_item=user_id)
                    invalidate()
            else:
                raise ValueError(f'{action} is not a valid action')

    @needs_protocols
    def delete_user(self, user_id: str, actions: list):
        if actions is None:
            actions = VALID_ACTIONS
        for action in actions:
            if is_valid_action(action):
                if self.__dict__[action].has_validate_user():
                    action_list = f'{action}.{USERS}'
                    dbc.delete_from_list(SEC_DB, SEC_COLLECT,
                                         filter_fld_nm=PROT_NM,
                                         filter_fld_val=self.name,
                                         list_nm=action_list,
                                         new_list_item=user_id)
                    invalidate()
            else:
                raise ValueError(f'{action} is not a valid action')


def is_permitted(prot_name, action, user_id: str = '', auth_key: str = '',
                 api_key: str = '', phrase: str = '', code: str = None):
    """
    May this caller perform `action` under protocol `prot_name`?
    Any ordinary refusal is False: an unknown protocol, a missing user,
    or missing or wrong credentials. Only a programming error raises:
    ValueError for an action that isn't create, read, update or delete.
    """
    _check_action(action)
    prot = fetch_by_key(prot_name)
    if not prot:
        logger.warning('Permission refused: unknown security protocol %r.',
                       prot_name)
        return False
    check_vals = {}
    if not user_id and auth_key:
        user_id = ak.fetch_user_id_by_key(auth_key)
    check_vals[API_KEY] = api_key
    check_vals[AUTH_KEY] = auth_key
    check_vals[CODES] = code
    check_vals[PASS_PHRASE] = phrase
    check_vals[VALIDATE_USER] = user_id
    return prot.is_permitted(action, user_id, check_vals)


@needs_protocols
def fetch_by_key(prot_name: str):
    ret = protocols.get(prot_name, None)
    return ret


def is_valid_user(prot_name: str, action: str, user: str):
    """
    Is `user` on the protocol's user list for `action`? False for an
    unknown protocol (it used to be True).
    """
    prot = fetch_by_key(prot_name)
    if not prot:
        return False
    return prot.is_valid_user(action, user)


@needs_protocols
def add(protocol):
    """
    Registers a protocol in this process only (use add_to_db() to store
    one). It survives reloads from the DB.
    """
    if not isinstance(protocol, SecProtocol):
        raise TypeError(f'Invalid type for protocol: {type=}')
    name = protocol.get_name()
    if name in protocols:
        raise ValueError(f"Can't add duplicate name to protocols: {name=}")
    _local[name] = protocol
    protocols[name] = protocol


@needs_protocols
def exists(name):
    return name in protocols


@needs_protocols
def delete(name):
    """
    Removes a protocol from this process's cache. A stored protocol comes
    back on the next reload: delete it from the DB to remove it for good.
    """
    if name in protocols:
        _local.pop(name, None)
        del protocols[name]
    else:
        raise ValueError(f'Attempt to delete non-existent protocol: {name=}')


def checks_from_json(check_json):
    """
    Takes the output from the db for the check and turns it into a check
    object.
    """
    if not check_json:
        return ActionChecks()
    return ActionChecks(api_key=check_json.get(API_KEY, False),
                        auth_key=check_json.get(AUTH_KEY, False),
                        pass_phrase=check_json.get(PASS_PHRASE, False),
                        valid_api_keys=check_json.get(API_KEYS, []),
                        valid_users=check_json.get(USERS, None),
                        ip_address=check_json.get(IP_ADDRESS, None),
                        this_phrase=check_json.get(PASSWORD, None),
                        codes=check_json.get(CODES, None))


def protocol_from_json(protocol_json):
    """
    Takes the output from the db and turns it into a protocol object.
    There is only one key in the main json: it is the name of the protocol.
    """
    protocol_name = protocol_json[PROT_NM]
    create_checks = checks_from_json(protocol_json.get(CREATE))
    read_checks = checks_from_json(protocol_json.get(READ))
    update_checks = checks_from_json(protocol_json.get(UPDATE))
    delete_checks = checks_from_json(protocol_json.get(DELETE))
    return SecProtocol(protocol_name,
                       create=create_checks,
                       read=read_checks,
                       update=update_checks,
                       delete=delete_checks)


def fetch_all() -> None:
    """
    Loads the security protocols from the DB, if they aren't loaded or
    are older than cache_seconds().
    """
    if _is_stale():
        _reload()


def hash_stored_secrets() -> int:
    """
    One-off migration: rewrites stored protocols whose pass phrase, API
    keys or codes are still plain text, so only hashes are stored.
    Safe to run repeatedly. Returns how many protocols it rewrote.
    """
    rewritten = 0
    for stored in dbc.read(SEC_DB, SEC_COLLECT, no_id=True):
        hashed = protocol_from_json(stored).to_json()
        changes = {action: hashed[action] for action in VALID_ACTIONS
                   if hashed[action] != stored.get(action)}
        if changes:
            dbc.update(SEC_DB, SEC_COLLECT, {PROT_NM: stored[PROT_NM]},
                       changes)
            rewritten += 1
    invalidate()  # so the next use reloads them
    return rewritten


def refresh_all() -> None:
    """
    Re-reads the protocols from the DB now.
    """
    _reload()


@needs_protocols
def add_to_db(protocol):
    ret = None
    try:
        ret = dbc.create(SEC_DB, SEC_COLLECT, protocol.to_json())
    except Exception:
        logger.exception('Could not add security protocol to the DB.')
    invalidate()  # so this process sees it at once
    return ret


def add_user_to_protocol(
    protocol_name: str,
    user_id: str,
    actions: list = None,
):
    """
    Adds a user to the specified actions of a given protocol.
    If no actions are provided, they are added to all actions.
    """
    prot = fetch_by_key(protocol_name)
    if prot is None:
        raise ValueError(f'Could not find {protocol_name} protocol')
    return prot.add_user(user_id, actions)


def delete_user_from_protocol(
    protocol_name: str,
    user_id: str,
    actions: list = None,
):
    """
    Deletes a user from the specified actions of a given protocol.
    If no actions are provided, they are deleted from all actions.
    """
    prot = fetch_by_key(protocol_name)
    if prot is None:
        raise ValueError(f'Could not find {protocol_name} protocol')
    return prot.delete_user(user_id, actions)


# for API testing:
GOOD_IP_ADDRESS = '127.0.0.1'
TEST_EMAIL = 'test@mac.com'
GOOD_VALID_USERS = [TEST_EMAIL, 'kris@smack.com']
TEST_NAME = 'test name'
TEST_PHRASE = 'test phrase'
TEST_CODE = 'test code'
TEST_CODES = {TEST_CODE: 'some event name'}

GOOD_SEC_CHECKS = ActionChecks(auth_key=True,
                               api_key=True,
                               pass_phrase=True,
                               this_phrase=TEST_PHRASE,
                               ip_address=False,
                               valid_users=GOOD_VALID_USERS,
                               valid_api_keys=[apik.TEST_KEY])

NO_USERS_SEC_CHECKS = ActionChecks(auth_key=True,
                                   pass_phrase=True,
                                   this_phrase=TEST_PHRASE,
                                   ip_address=GOOD_IP_ADDRESS)

GOOD_PROTOCOL = SecProtocol(TEST_NAME,
                            create=GOOD_SEC_CHECKS,
                            read=GOOD_SEC_CHECKS,
                            update=GOOD_SEC_CHECKS,
                            delete=GOOD_SEC_CHECKS)


def main():
    create = ActionChecks(valid_users=['test@example.com'],
                          auth_key=True)
    sp = SecProtocol('test protocol', create=create)
    print(f'{sp=}')
    print(f'{TEST_PHRASE=}')


if __name__ == '__main__':
    main()
