"""
Code to send a password reset email.
"""

import logging
import os
from urllib.parse import urlencode

import backendcore.common.names as cnm
import backendcore.common.urls as urls

import backendcore.emailer.smtp_send as sm
import backendcore.emailer.api_send as am

logger = logging.getLogger(__name__)

# right now, the mail method should be SMTP or API
SMTP = 'smtp'
API = 'api'
VALID_MAIL_METHODS = [SMTP, API]
MAIL_METHOD = os.getenv('MAIL_METHOD', API)
PW_RESET_SENDER = os.getenv('PW_RESET_SENDER')
PW_RESET_SENDER_PW = os.getenv('PW_RESET_SENDER_PW')
SMTP_SERV_HOST = os.getenv('SMTP_SERV_HOST')
SMTP_USER_NAME = os.getenv('SMTP_USER_NAME')

RESET = 'reset_password'
BASE_URL = f'{urls.FRONTEND_BASE_URL}'
TEST_URL = f'{urls.TEST_FRONTEND_URL}'
PW_RES_SUBJ = f'Reset Your {cnm.OUR_NAME} password'

# The test front end may receive reset links only when the server
# allows it: never let a caller send a real user's link elsewhere.
ALLOW_TEST_RESET_URL = 'ALLOW_TEST_RESET_URL'

ID_PARAM_NAME = 'id'
TOKEN_PARAM_NAME = 'pwResetToken'


def get_base_url():
    """
    A patch location!
    """
    return BASE_URL


def get_test_url():
    """
    A patch location
    """
    return TEST_URL


def test_url_allowed() -> bool:
    """
    May reset links point at TEST_FRONTEND_URL? Only if this deployment
    sets ALLOW_TEST_RESET_URL=1 (read at each call). Off by default.
    """
    return os.environ.get(ALLOW_TEST_RESET_URL, '').strip() == '1'


def is_valid_mail_method(method):
    return method in VALID_MAIL_METHODS


def check_for_slash(base_url):
    if not base_url.endswith('/'):
        base_url += '/'
    return base_url


def set_base_url(testing_env):
    """
    The reset page's URL. `testing_env` asks for the test front end; it
    is ignored (with a warning) unless test_url_allowed().
    """
    if testing_env and not test_url_allowed():
        logger.warning('Test reset URL requested but %s is not set: '
                       'using the normal front end.', ALLOW_TEST_RESET_URL)
        testing_env = False
    if testing_env:
        base_url = get_test_url()
    else:
        base_url = get_base_url()
    if not base_url:
        raise ValueError(f'Bad URL for password reset: {base_url=}')
    base_url = check_for_slash(base_url)
    base_url += RESET
    return base_url


def send_email(user_email: str, message: str, method=MAIL_METHOD):
    if method == SMTP:
        logger.info('Sending password reset email via SMTP.')
        if not PW_RESET_SENDER_PW:
            raise ValueError('In send_pw_reset, no sender pw: '
                             + f'{PW_RESET_SENDER_PW=}')
        return sm.send_mail(smtp_serv_host=SMTP_SERV_HOST,
                            sender=PW_RESET_SENDER,
                            sender_pw=PW_RESET_SENDER_PW, subject=PW_RES_SUBJ,
                            recipients=[user_email],
                            html_body=message)
    else:
        logger.info('Sending password reset email via SendGrid.')
        return am.send_mail(to_emails=user_email, subject=PW_RES_SUBJ,
                            content=message)


def get_message(base_url: str, params: str, tok_ttl_minutes: int):
    return f"""
<p>
  Hello,
</p>

<p>
  We recently received a request to reset your account password. Follow
  the link below to reset it. The link will expire after {tok_ttl_minutes}
  minutes.
</p>

<p>
  <a href="{base_url}?{params}">
  Click here to reset your password.
  </a>
</p>

<p>
- The DataMixMaster Team
</p>
"""


def send_pw_reset(
        reset_tok: str,
        user_email: str,
        tok_ttl_seconds: int,
        method=MAIL_METHOD,
        testing_env=False,
):
    base_url = set_base_url(testing_env)
    if not reset_tok:
        raise ValueError(f'In send_pw_reset, no reset token: {reset_tok=}')
    if not is_valid_mail_method(method):
        raise ValueError(f'Bad mail method: {method}')
    tok_ttl_minutes = tok_ttl_seconds // 60
    # Encoded, so an address with '+' or '&' can't break or add params.
    params = urlencode({ID_PARAM_NAME: user_email,
                        TOKEN_PARAM_NAME: reset_tok})
    message = get_message(base_url, params, tok_ttl_minutes)
    return send_email(user_email, message, method)
