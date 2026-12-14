"""
Loaded by every pytest run (pytest.ini at the repo root makes sure).
Turns on TEST_DB before any test module imports a database driver, so
tests use test_<name> databases and never the application's own data,
even when pytest is run directly rather than through make.
"""
import os

from backendcore.data.databases.common import TEST_DB

os.environ[TEST_DB] = '1'
