import os
import backendcore.data.db_connect as dbc

CLIENT_CODE = 'CLIENT_CODE'
# The contact form emails requests to this address; set per deployment.
SALES_EMAIL_VAR = 'SALES_EMAIL'
DB_NM = 'db'
CAT = 'CAT'
CAT_DB = 'catDB'
DMM = 'DMM'
DMM_DB = dbc.USER_DB
MFC = 'MFC'
MFC_DB = 'mfcDB'
TUG = 'TUG'
TUG_DB = 'tugDB'

client_code = None

# For tests: add codes and dbs as needed!
VALID_CODES = [CAT, DMM, MFC, TUG]
CODES_W_DB = [CAT, DMM, MFC]
VALID_DBS = [CAT_DB, DMM_DB, MFC_DB, TUG_DB]

CLIENT_TABLE = {
    CAT: {DB_NM: CAT_DB},
    DMM: {DB_NM: DMM_DB},
    MFC: {DB_NM: MFC_DB},
    TUG: {DB_NM: TUG_DB},
}


def get_client_code():
    global client_code
    if not client_code:
        client_code = os.getenv(CLIENT_CODE, DMM)
    return client_code


def get_client():
    client = CLIENT_TABLE.get(get_client_code())
    if not client:
        raise ValueError(f'Bad client code: {client_code}')
    return client


def get_client_db():
    return get_client().get(DB_NM)


def get_sales_email():
    """
    The address contact-form requests go to, from the SALES_EMAIL
    environment variable; None if it isn't set.
    Raises ValueError for a bad client code, like the other getters.
    """
    get_client()
    return os.environ.get(SALES_EMAIL_VAR) or None
