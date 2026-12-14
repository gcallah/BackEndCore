"""
Tests for secret_hash: only hashes are stored, and checks are exact.
"""
import pytest

import backendcore.security.secret_hash as sh

SECRET = 'Come on, Beanie!'


@pytest.mark.parametrize('slow', [True, False])
def test_round_trip(slow):
    stored = sh.hash_secret(SECRET, slow=slow)
    assert SECRET not in stored
    assert sh.is_hashed(stored)
    assert sh.verify_secret(SECRET, stored)
    assert not sh.verify_secret(SECRET + '!', stored)


def test_slow_and_fast_schemes():
    assert sh.hash_secret(SECRET).startswith(f'{sh.SLOW}$600000$')
    assert sh.hash_secret(SECRET, slow=False).startswith(f'{sh.FAST}$1$')


def test_salted():
    assert sh.hash_secret(SECRET) != sh.hash_secret(SECRET)


def test_plain_text_never_matches():
    assert not sh.is_hashed(SECRET)
    assert not sh.verify_secret(SECRET, SECRET)


@pytest.mark.parametrize('bad', [None, '', 123])
def test_bad_secrets_never_match(bad):
    assert not sh.verify_secret(bad, sh.hash_secret(SECRET))


def test_tampered_hash():
    scheme, its, salt, digest = sh.hash_secret(SECRET).split('$')
    flipped = ('0' if digest[0] != '0' else '1') + digest[1:]
    tampered = '$'.join([scheme, its, salt, flipped])
    assert not sh.verify_secret(SECRET, tampered)
    assert not sh.is_hashed(f'md5${its}${salt}${digest}')
    assert not sh.is_hashed(f'{scheme}$lots${salt}${digest}')


def test_ensure_hashed_is_idempotent():
    stored = sh.ensure_hashed(SECRET)
    assert sh.ensure_hashed(stored) == stored


def test_empty_secret_refused():
    with pytest.raises(ValueError):
        sh.hash_secret('')
    with pytest.raises(TypeError):
        sh.hash_secret(None)
