"""
Code shared by the database drivers.
"""
import os

# With TEST_DB=1, every database name gets this prefix, so tests never
# touch the application's data. pytest turns TEST_DB on (see conftest.py).
TEST_DB = 'TEST_DB'
TEST_PREFIX = 'test_'


def testing_db() -> bool:
    """
    Is TEST_DB on? Read at each call, so it can't be cached wrongly.
    """
    return os.environ.get(TEST_DB, '').strip() == '1'


def db_name(db_nm: str) -> str:
    """
    The real name of database `db_nm`: prefixed with test_ under TEST_DB.
    """
    return TEST_PREFIX + db_nm if testing_db() else db_nm


class DeleteReturn():
    def __init__(self, count):
        self.deleted_count = count

    def del_count(self) -> int:
        return self.deleted_count

    def succeeded(self) -> bool:
        return self.deleted_count > 0


class UpdateReturn():
    def __init__(self, mod_count, match_count):
        self.modified_count = mod_count
        self.matched_count = match_count

    def mod_count(self) -> int:
        return self.modified_count

    def match_count(self) -> int:
        return self.matched_count

    def succeeded(self) -> bool:
        return self.matched_count > 0

    def updated(self) -> bool:
        return self.modified_count > 0
