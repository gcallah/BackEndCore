from backendcore.data.form_filler import (
    DESCR, DISP_NAME
)
import backendcore.data.fields as cflds
from backendcore.data.entity import FieldSet

NAME = cflds.NAME
CODE = cflds.CODE

TEST_FLD_NM = CODE
TEST_FLD_DISP_NM = 'Sample Code'


FIELDS = {
    CODE: {
        DISP_NAME: TEST_FLD_DISP_NM,
    },
    NAME: {
        DISP_NAME: 'Sample Name',
        DESCR: 'This is the field description.'
    },
}


_fields = FieldSet(FIELDS)
get_flds = _fields.get_flds
get_fld_names = _fields.get_fld_names
get_disp_name = _fields.get_disp_name


def main():
    print(f'{get_flds()=}')


if __name__ == '__main__':
    main()
