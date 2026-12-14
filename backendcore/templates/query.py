"""
This is our interface to some template data.
"""
from backendcore.data.entity import Entity

from backendcore.templates.fields import (
    CODE,
    NAME,
)

DB = 'testDB'  # dbc.someDB
COLLECT = 'Template'

_templates = Entity(DB, COLLECT, key_fld=CODE)

needs_template_cache = _templates.needs_cache
is_valid = _templates.is_valid
fetch_list = _templates.fetch_list
fetch_dict = _templates.fetch_dict
get_choices = _templates.get_choices
fetch_codes = _templates.fetch_codes
fetch_by_key = _templates.fetch_by_key
add = _templates.add
delete = _templates.delete
update = _templates.update

TEST_CODE = 'GC'

TEST_SAMPLE = {
    CODE: TEST_CODE,
    NAME: 'Region du Callahan le Magnifique',
}


def main():
    """
    Run this as a program to see the output formats!
    """
    print("Interactive test of template data module.")
    print(f'{get_choices()=}')


if __name__ == '__main__':
    main()
