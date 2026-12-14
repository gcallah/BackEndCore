"""
User data endpoints.
"""
from http import HTTPStatus
import logging

from flask import request
from flask_restx import fields, Namespace, Resource
import werkzeug.exceptions as wz


import backendcore.api.common as acmn
from backendcore.api.constants import (
    CONTACT,
    FORM,
    LOGIN,
    READ,
    RESET_PW,
    SIGNUP,
    USER_DATA,
    USER_ID,
)
from backendcore.common.constants import (
    EMAIL,
    PHONE,
    AUTH_KEY,
)
from backendcore.emailer.contact import (
    ContactFormError,
    fetch_contacts,
    process_contact_form,
)
from backendcore.emailer.user_email import normalize_email
import backendcore.emailer.contact_form as ctf
from backendcore.emailer.contact_form import (
    MESSAGE,
    SUBJECT,
    PROJECT,
)
import backendcore.emailer.pw_reset as pwr
import backendcore.security.auth_key as ak
import backendcore.security.password as pw
import backendcore.security.sec_manager as sm
from backendcore.security.constants import (
    DELETE_USERS,
    READ_CONTACTS,
    READ_USERS,
)
import backendcore.security.settings as secset
import backendcore.users.login as lgn
import backendcore.users.query as uqry
import backendcore.users.signup as su

from backendcore.users.query import (
    FIRST_NAME,
    LAST_NAME,
    PASSWORD,
    ORG,
)

logger = logging.getLogger(__name__)

api = Namespace(USER_DATA, 'Data about our users.')
parser = api.parser()
parser.add_argument(ak.AUTH, location='headers')

NEW_RECIPS_KEY = 'New recipients'
PW_RESET_TOK = 'pw_reset_token'
VALID_KEY = 'valid_key'


signup_fields_dict = {
    EMAIL: fields.String,
    PASSWORD: fields.String,
    FIRST_NAME: fields.String,
    LAST_NAME: fields.String,
    ORG: fields.String,
}


if acmn.signup_requires_phone():
    signup_fields_dict[PHONE] = fields.String

signup_fields = api.model('SignUp', signup_fields_dict)

SAMPLE_PASSWORD = 'valid_password'

SAMPLE_SIGNUP_FLDS = {
    EMAIL: 'valid_email@validurl.com',
    PASSWORD: SAMPLE_PASSWORD,
    FIRST_NAME: 'George',
    LAST_NAME: 'Stephanopolous',
    ORG: 'Your Company',
}


def signup(email, passwd, fname, lname, org=None):
    """
    Little func to share with tests.
    """
    return su.signup(email, passwd, fname, lname, org=org)


@api.route(f'/{SIGNUP}')
class SignUp(Resource):
    """
    For signing up a user.
    """
    @api.expect(signup_fields)
    @api.response(HTTPStatus.OK.value, 'Success')
    @api.response(HTTPStatus.BAD_REQUEST.value, 'Email or password missing')
    @api.response(HTTPStatus.CONFLICT.value, 'User already exists')
    def post(self):
        """
        Create user and return an auth key.
        """
        args = request.get_json(silent=True) or {}
        email = args.get(EMAIL)
        password = args.get(PASSWORD)
        if not email or not password:
            raise wz.BadRequest('Email and password are required.')
        try:
            auth_key = signup(normalize_email(email), password,
                              args.get(FIRST_NAME, ''),
                              args.get(LAST_NAME, ''), args.get(ORG))
        except uqry.UserExistsError:
            raise wz.Conflict('A user with that email already exists.')
        return {AUTH_KEY: auth_key}


login_fields = api.model('Login', {
    EMAIL: fields.String,
    PASSWORD: fields.String
})


@api.route(f'/{LOGIN}')
class Login(Resource):
    """
    For user login.
    """
    @api.response(HTTPStatus.OK.value, 'Success')
    @api.response(HTTPStatus.UNAUTHORIZED.value, 'Unauthorized')
    @api.expect(login_fields)
    def post(self):
        """
        Login and return an auth key.
        """
        args = request.get_json(silent=True) or {}
        email = args.get(EMAIL) or ''
        password = args.get(PASSWORD) or ''
        if not password:
            raise wz.Unauthorized("Password cannot be blank.")
        auth_key = lgn.login(normalize_email(email), password)
        if auth_key:
            return {AUTH_KEY: auth_key}
        else:
            raise wz.Unauthorized("Your email or password is invalid.")


TEST_ENV = 'test'
RESET_REQUESTED = ('If that email has an account, a password reset link '
                   'has been sent to it.')


@api.route(f'/{PW_RESET_TOK}/<email>')
class ReqPwReset(Resource):
    """
    Handles requests for a token to reset a user's password.
    """
    @api.response(HTTPStatus.OK.value, 'Success')
    @api.response(HTTPStatus.INTERNAL_SERVER_ERROR.value,
                  'Reset email could not be sent')
    @api.doc(params={TEST_ENV:
                     'Link to the test front end: 1 or true. Honoured only '
                     'on servers with ALLOW_TEST_RESET_URL=1. (OPTIONAL)'})
    def get(self, email):
        """
        Sends a password reset link, if `email` has an account. The answer
        is the same either way, so it can't be used to find accounts.
        """
        email = normalize_email(email)
        args = acmn.get_args_from_req(request)
        tok = pw.create_pw_reset_token(email)
        if not tok:
            logger.info('Password reset requested for an unknown email.')
            return {MESSAGE: RESET_REQUESTED}
        seconds = secset.get_pw_reset_ttl_seconds()
        # pw_reset decides whether the test front end is allowed.
        testing_env = str(args.get(TEST_ENV, '')).strip().lower() in (
            '1', 'true')
        try:
            pwr.send_pw_reset(tok, email, seconds, testing_env=testing_env)
        except ValueError:
            # Server configuration (base URL, sender, mail method): our
            # problem, not the caller's, and not theirs to see.
            logger.exception('Could not send password reset email.')
            raise wz.InternalServerError(
                'Could not send the password reset email.')
        return {MESSAGE: RESET_REQUESTED}


NEW_PW = 'new_password'


reset_pw_fields = api.model('ResetPassword', {
    USER_ID: fields.String,
    PW_RESET_TOK: fields.String,
    NEW_PW: fields.String,
})


@api.route(f'/{RESET_PW}')
class ResetPassword(Resource):
    """
    Resets a user's password.
    """
    @api.expect(reset_pw_fields)
    @api.response(HTTPStatus.OK.value, 'Success')
    @api.response(HTTPStatus.NOT_ACCEPTABLE.value, 'Not acceptable')
    def patch(self):
        """
        Resets the user's password if they have a valid token.
        """
        args = request.get_json(silent=True) or {}
        new_pw = args.get(NEW_PW) or ''
        if not new_pw:
            raise wz.NotAcceptable('New password cannot be blank.')
        try:
            pw.reset_pw(normalize_email(args.get(USER_ID) or ''),
                        args.get(PW_RESET_TOK) or '', new_pw)
        except pw.InvalidResetTokenError:
            raise wz.NotAcceptable('Invalid or expired reset token.')
        return {MESSAGE: 'Password reset.'}


@api.route(f'/{VALID_KEY}')
@api.expect(parser)
class IsValidKey(Resource):
    """
    Indicates whether the provided auth key is valid.
    """
    @api.doc(security=AUTH_KEY)
    @api.response(HTTPStatus.UNAUTHORIZED.value, 'Unauthorized')
    def get(self):
        """
        If the headers contain a valid key, responds with 200-OK;
        401-unauthorized otherwise.
        """
        auth_key = acmn.get_auth_key_from_request(request)
        if auth_key is None:
            raise wz.Unauthorized('Auth key missing from headers.')
        valid = ak.is_valid_key_only(auth_key)
        if not valid:
            raise wz.Unauthorized('Invalid or expired auth key.')
        else:
            return {AUTH_KEY: 'valid'}


@api.route(f'/<{USER_ID}>')
class User(Resource):
    """
    Delete a user if credentials are OK.
    """
    @api.doc(security=ak.AUTH)
    @api.response(HTTPStatus.OK.value, 'OK')
    @api.response(HTTPStatus.UNAUTHORIZED.value, 'Unauthorized')
    @api.expect(parser)
    @api.response(HTTPStatus.FORBIDDEN.value, 'Action not permitted')
    @api.response(HTTPStatus.NOT_FOUND.value, 'User not found')
    def delete(self, user_id):
        """
        Deletes a user. Needs either that user's own valid auth key, or a
        key that the delete_users security protocol permits to DELETE.
        401 without a known key; 403 with one that may not delete this
        user.
        """
        user_id = normalize_email(user_id)
        caller_id, auth_key = acmn.require_caller(request)
        if not ak.is_valid_key(user_id, auth_key):
            acmn.check_permitted(DELETE_USERS, sm.DELETE, caller_id,
                                 auth_key)
        try:
            uqry.delete(user_id)
        except ValueError as e:
            raise wz.NotFound(f'Error deleting user {user_id}: {e}')
        return {MESSAGE: f'User {user_id} deleted'}

    @api.doc(security=ak.AUTH)
    @api.response(HTTPStatus.OK.value, 'OK')
    @api.response(HTTPStatus.UNAUTHORIZED.value, 'Unauthorized')
    @api.response(HTTPStatus.FORBIDDEN.value, 'Action not permitted')
    @api.response(HTTPStatus.NOT_FOUND.value, 'User not found')
    def get(self, user_id):
        """
        Returns 200 if a user exists, 404 otherwise. Needs that user's own
        auth key, or one the read_users security protocol permits to READ:
        anyone else gets 403 whether or not the user exists.
        """
        user_id = normalize_email(user_id)
        caller_id, auth_key = acmn.require_caller(request)
        if caller_id != user_id:
            acmn.check_permitted(READ_USERS, sm.READ, caller_id, auth_key)
        if uqry.exists(user_id):
            return {MESSAGE: f'User {user_id} exists'}
        else:
            raise wz.NotFound(f'User {user_id} not found')


CONTACT_FLDS = api.model('Contact', {
    EMAIL: fields.String,
    SUBJECT: fields.String,
    PROJECT: fields.String,
    MESSAGE: fields.String,
})


@api.route(f'/{CONTACT}')
class Contact(Resource):
    """
    Sends an email to our contact email
    """
    @api.expect(CONTACT_FLDS)
    @api.response(HTTPStatus.OK.value, 'Success')
    @api.response(HTTPStatus.NOT_ACCEPTABLE.value, 'Not acceptable')
    def post(self):
        """
        Receives a new contact request.
        """
        json = request.get_json(silent=True) or {}
        email = json.get(EMAIL, None)
        subject = json.get(SUBJECT, None)
        project = json.get(PROJECT, None)
        message = json.get(MESSAGE, None)

        try:
            process_contact_form(email, subject, message, project)
        except ContactFormError as err:
            raise wz.NotAcceptable(f'Contact form error: {err}')
        return {CONTACT: True}


CONTACT_FORM = 'Contact Form'


@api.route(f'/{CONTACT}/{FORM}')
class ContactForm(Resource):
    """
    Get the form to make a contact request
    """
    @api.response(HTTPStatus.OK.value, 'Success')
    def get(self):
        """
        Get the form to make a contact request
        """
        return {CONTACT_FORM: ctf.get_form()}


CONTACTS = 'Contact requests'


@api.route(f'/{CONTACT}/{READ}')
@api.expect(parser)
class ContactRead(Resource):
    """
    Lists stored contact requests. Protected: the read_contacts security
    protocol must permit READ for the caller's auth key.
    """
    @api.response(HTTPStatus.OK.value, 'Success')
    @api.response(HTTPStatus.UNAUTHORIZED.value, 'Unauthorized')
    @api.response(HTTPStatus.FORBIDDEN.value, 'Action not permitted')
    def get(self):
        """
        Returns all stored contact requests, oldest first.
        """
        user_id, auth_key = acmn.require_caller(request)
        acmn.check_permitted(READ_CONTACTS, sm.READ, user_id, auth_key)
        return {CONTACTS: fetch_contacts()}
