"""
Endpoints dealing with security.
"""
from http import HTTPStatus

import werkzeug.exceptions as wz

from flask_restx import Namespace, Resource
from flask import request

from backendcore.common.constants import AUTH
from backendcore.emailer.user_email import normalize_email
import backendcore.security.sec_manager as sm
from backendcore.security.constants import MANAGE_PROTOCOLS

from backendcore.api.constants import (
    RETRIEVE,
    IS_PERMITTED,
    SEC_MANAGER,
    SEC_MANAGER_KEY,
)
import backendcore.api.common as acmn


api = Namespace(SEC_MANAGER, 'Cyber Security info.')
parser = api.parser()
parser.add_argument(AUTH, location='headers')


@api.route(f'/{RETRIEVE}/<protocol>')
@api.expect(parser)
class RetrieveProtocol(Resource):
    @api.response(HTTPStatus.OK.value, 'Success')
    @api.response(HTTPStatus.UNAUTHORIZED.value, 'Unauthorized')
    @api.response(HTTPStatus.FORBIDDEN.value, 'Action not permitted')
    @api.response(HTTPStatus.NOT_FOUND.value, 'Protocol not found')
    def get(self, protocol):
        """
        Returns a security protocol, without its secrets (pass phrase,
        API keys, codes). The manage_protocols protocol must permit READ
        for the caller's auth key.
        """
        user_id, auth_key = acmn.require_caller(request)
        acmn.check_permitted(MANAGE_PROTOCOLS, sm.READ, user_id, auth_key)
        prot = sm.fetch_by_key(protocol)
        if not prot:
            raise wz.NotFound(f'No security protocol with {protocol=}')
        return {SEC_MANAGER_KEY: prot.to_public_json()}


@api.route(f'/{IS_PERMITTED}/<protocol>/<action>/<user>')
@api.expect(parser)
class IsPermitted(Resource):
    @api.response(HTTPStatus.OK.value, 'Success')
    @api.response(HTTPStatus.UNAUTHORIZED.value, 'Unauthorized')
    @api.response(HTTPStatus.FORBIDDEN.value, 'May only ask about yourself')
    def get(self, protocol, action, user):
        """
        Is the caller permitted `action` under `protocol`? Callers may only
        ask about themselves: `user` must be the owner of the auth key, so
        the route can't be used to learn about other accounts. An unknown
        protocol or action is simply not permitted.
        """
        caller_id, auth_key = acmn.require_caller(request)
        if normalize_email(user) != caller_id:
            raise wz.Forbidden('You may only ask about yourself.')
        try:
            permitted = sm.is_permitted(protocol, action, caller_id,
                                        auth_key)
        except ValueError:
            permitted = False
        return {IS_PERMITTED: permitted}
