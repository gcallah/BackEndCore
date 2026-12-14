"""
This module provides a sample query form.
"""

import backendcore.data.form_filler as ff
from backendcore.data.entity import Form

from backendcore.text.fields import (
    TITLE,
    TITLE_DISP_NAME,
    TEXT,
    TEXT_DISP_NAME,
)

FORM_FLDS = [
    {
        ff.FLD_NM: TITLE,
        ff.QSTN: TITLE_DISP_NAME,
        ff.PARAM_TYPE: ff.QUERY_STR,
    },
    {
        ff.FLD_NM: TEXT,
        ff.QSTN: TEXT_DISP_NAME,
        ff.PARAM_TYPE: ff.QUERY_STR,
    },
]


_form = Form(FORM_FLDS)
get_form = _form.get_form
get_form_descr = _form.get_form_descr  # For Swagger!
get_fld_names = _form.get_fld_names


def main():
    print(f'Form: {get_form()=}')
    print(f'Form: {get_form_descr()=}')
    print(f'Field names: {get_fld_names()=}')


if __name__ == "__main__":
    main()
