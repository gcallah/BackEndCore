"""
This is our interface to our text data.
We never expect our users to add or delete texts,
so we make no provisions for that.
"""
import backendcore.common.time_fmts as tfmt
from backendcore.data.entity import Entity

from backendcore.text.fields import (
    EDITOR,
    LAST_EDIT,
    TEXT,
    TITLE,
)

DB = 'textDB'
COLLECT = 'dmmText'
CACHE_NM = COLLECT

_texts = Entity(DB, COLLECT, key_fld=TITLE, sort_fld=TITLE,
                cache_nm=CACHE_NM)

needs_text_cache = _texts.needs_cache
is_valid = _texts.is_valid
fetch_list = _texts.fetch_list
fetch_dict = _texts.fetch_dict
fetch_codes = _texts.fetch_codes
fetch_by_key = _texts.fetch_by_key
add = _texts.add
delete = _texts.delete

TEST_TITLE = 'Some Title'

TEST_TEXT = {
    TITLE: TEST_TITLE,
    TEXT: 'Here are our submission guidelines',
}


def update(title, text, editor, upsert=False):
    """
    Replace a text, stamping who edited it and when.
    """
    update_dict = {
        TEXT: text,
        LAST_EDIT: str(tfmt.today()),
        EDITOR: editor,
    }
    return _texts.update(title, update_dict, upsert=upsert)


def main():
    """
    Run this as a program to see the output formats!
    """
    print("Interactive test of text data module.")
    print(f'{fetch_list()=}')
    print(f'{fetch_codes()=}')


if __name__ == '__main__':
    main()
