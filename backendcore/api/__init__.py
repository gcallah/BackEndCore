"""
Aggregate all of the api namespaces.
"""
from flask_restx import Api

from backendcore.api.sec_manager import api as sec_manager_api
from backendcore.api.text import api as text_api
from backendcore.api.user_data import api as user_data_api
from backendcore.api.user_data import ( # noqa F401
    NEW_PW,
    signup,
    EMAIL,
    FIRST_NAME,
    LAST_NAME,
    ORG,
    PW_RESET_TOK,
    SAMPLE_PASSWORD,
    SAMPLE_SIGNUP_FLDS,
    USER_ID,
    VALID_KEY,
)

api = Api(
    title='BackEndCore Test Server',
    version='1.0',
    description='An index server.',
    contact={
        'email': 'gcallah@mac.com',
        'name': 'Gene Callahan',
    },
)

api.add_namespace(sec_manager_api)
api.add_namespace(text_api)
api.add_namespace(user_data_api)


def get_api_obj():
    return api
