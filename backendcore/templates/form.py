"""
This module provides a sample query form.
"""

import backendcore.data.form_filler as ff
from backendcore.data.entity import Form

from backendcore.templates.fields import CODE

FORM_FLDS = [
    {
        ff.FLD_NM: CODE,
        ff.QSTN: 'Sample:',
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
