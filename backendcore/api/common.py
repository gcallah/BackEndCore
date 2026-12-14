"""
Common functions for API handling.
"""
from os import getenv

import werkzeug.exceptions as wz

from backendcore.api.constants import (
    USER_ID,
)

from backendcore.common.constants import (
    AUTH_KEY,
    AUTH,
)

import backendcore.security.auth_key as ak
import backendcore.security.sec_manager as sm
from backendcore.security.constants import NOT_PERMITTED
import backendcore.users.query as uqry

GET_FROM_JSON = ['POST', 'PUT', 'PATCH']

EMAIL = 'email'
PARAM_SEP = '&'
KEY_VAL_SEP = '='
KEY = 0
VAL = 1


def make_md_link(text: str, url: str):
    return f'[{text}]({url})'


def list_from_sep_args(args, sep=','):
    """
    Return a list from some (comma?) separated args.
    """
    return args.split(sep)


def get_args_from_req(request) -> dict:
    """
    Gets the relevant args from the request.
    If the request method is GET, we get the args from the url parameters.
    If the request method is in GET_FROM_JSON,
    we get the args from the request body.
    """
    if request.method == 'GET':
        args = request.args.to_dict()
    elif request.method in GET_FROM_JSON:
        args = request.json
    else:
        raise TypeError(f"Method {request.method} not allowed.")
    return args


def get_args_from_str(param_str: str):
    """
    Split up an HTML-style param string into a dict.
    """
    args = {}
    try:
        params = param_str.split(PARAM_SEP)
        for param in params:
            key_val = param.split(KEY_VAL_SEP)
            args[key_val[KEY]] = key_val[VAL]
    except (AttributeError, IndexError) as err:
        raise ValueError(f'Bad param string: {param_str=}; {err=}')
    return args


def get_auth_key_from_request(request) -> str:
    """
    Gets the auth key from the request's header.
    """
    auth_key = request.headers.get(AUTH_KEY, None)
    if auth_key is None:
        auth_key = request.headers.get(AUTH, None)
    return auth_key


def _json_body(request) -> dict:
    """
    The request's JSON body as a dict; {} if it has none (or not JSON).
    """
    get_json = getattr(request, 'get_json', None)
    body = (get_json(silent=True) if get_json
            else getattr(request, 'json', None))
    return body if isinstance(body, dict) else {}


def get_auth_key_and_user(request):
    """
    Returns (auth_key, user_id): the auth key from the headers, and the
    user named in the JSON body (user_id, else email), else the key's
    owner. Either may be None; a missing body or key is not an error.
    A user named in the body is only a claim: check it against the key
    (sec_manager.is_permitted() does).
    """
    auth_key = get_auth_key_from_request(request)
    body = _json_body(request)
    user_id = body.get(USER_ID) or body.get(EMAIL)
    if not user_id and auth_key:
        user_id = uqry.fetch_id_by_auth_key(auth_key)
    return auth_key, user_id or None


REQ_EMAIL = 'REQ_EMAIL'


def signup_requires_phone():
    """
    Checks if the current server requires a phone number for signup
    """
    req_phone = getenv(REQ_EMAIL, None)
    return req_phone is not None


def get_req_headers(request):
    return dict(request.headers)


def user_from_auth_key(request):
    """
    Returns (user_id, auth_key) from the request's auth-key header.
    Either may be None. Safe for requests without a JSON body.
    """
    auth_key = get_auth_key_from_request(request)
    user_id = uqry.fetch_id_by_auth_key(auth_key) if auth_key else None
    return user_id, auth_key


def require_caller(request):
    """
    Returns (user_id, auth_key) for the caller of a protected route.
    Raises Unauthorized (401) when the auth key is missing, expired, or
    belongs to no user: only a known caller gets as far as a protocol
    check (403).
    Otherwise, a protocol action left with no checks would let any
    non-empty header through.
    """
    user_id, auth_key = user_from_auth_key(request)
    if not auth_key:
        raise wz.Unauthorized('Auth key missing from headers.')
    if not user_id or not ak.is_valid_key(user_id, auth_key):
        raise wz.Unauthorized('Invalid or expired auth key.')
    return user_id, auth_key


def check_permitted(protocol: str, action: str, user_id, auth_key) -> None:
    """
    Raise Forbidden unless security protocol `protocol` permits `action`.
    (A protocol that isn't set up permits nothing.)
    """
    permitted = sm.is_permitted(protocol, action, user_id=user_id,
                                auth_key=auth_key)
    if not permitted:
        raise wz.Forbidden(NOT_PERMITTED)
