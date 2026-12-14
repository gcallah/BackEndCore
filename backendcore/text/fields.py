from backendcore.data.form_filler import (
    # DESCR,
    DISP_NAME,
)
import backendcore.data.fields as cflds
from backendcore.data.entity import FieldSet

EDITOR = 'Editor'
EDITOR_DISP_NAME = EDITOR
LAST_EDIT = 'last_edit'
LAST_EDIT_DISP_NAME = 'Last Edit Date'
TITLE = 'title'
TITLE_DISP_NAME = 'Title'
TEXT = 'text'
TEXT_DISP_NAME = 'Text'

TEST_FLD_NM = TITLE
TEST_FLD_DISP_NM = TITLE_DISP_NAME


FIELDS = {
    TITLE: {
        DISP_NAME: TITLE_DISP_NAME,
    },
    TEXT: {
        DISP_NAME: TEXT_DISP_NAME,
        cflds.MARKDOWN: 1,
    },
    EDITOR: {
        DISP_NAME: EDITOR_DISP_NAME,
    },
    LAST_EDIT: {
        DISP_NAME: LAST_EDIT_DISP_NAME,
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
