"""
Hashing for the secrets we store: security-protocol pass phrases, API
keys and codes, and feature passwords. Only the hash is ever stored, and
checks compare in constant time.

Stored form: '<scheme>$<iterations>$<salt hex>$<hash hex>'.
- SLOW (PBKDF2-SHA256, many iterations) for secrets people choose, which
  are guessable: pass phrases and feature passwords.
- FAST (one salted SHA-256) for long random machine secrets: API keys and
  codes, where guessing is hopeless anyway and checks happen often.
The iteration count travels with each hash, so it can be raised later
without breaking stored values.
"""
import hashlib
import hmac
import os

SLOW = 'pbkdf2_sha256'
FAST = 'sha256'
SLOW_ITERATIONS = 600_000  # OWASP's recommendation for PBKDF2-SHA256
SALT_BYTES = 16
SEP = '$'


def _digest(secret: str, salt: bytes, scheme: str, iterations: int) -> str:
    data = secret.encode('utf-8')
    if scheme == SLOW:
        return hashlib.pbkdf2_hmac('sha256', data, salt, iterations).hex()
    return hashlib.sha256(salt + data).hexdigest()


def hash_secret(secret: str, slow: bool = True) -> str:
    """
    Returns the storable hash of `secret`, with a fresh random salt.
    """
    if not isinstance(secret, str):
        raise TypeError(f'Secret must be a string: {type(secret)=}')
    if not secret:
        raise ValueError('Secret cannot be empty.')
    scheme, iterations = (SLOW, SLOW_ITERATIONS) if slow else (FAST, 1)
    salt = os.urandom(SALT_BYTES)
    digest = _digest(secret, salt, scheme, iterations)
    return SEP.join([scheme, str(iterations), salt.hex(), digest])


def _parse(stored):
    """
    (scheme, iterations, salt, digest), or None if `stored` isn't a hash.
    """
    if not isinstance(stored, str):
        return None
    parts = stored.split(SEP)
    if len(parts) != 4 or parts[0] not in (SLOW, FAST):
        return None
    scheme, iterations, salt, digest = parts
    try:
        return scheme, int(iterations), bytes.fromhex(salt), digest
    except ValueError:
        return None


def is_hashed(stored) -> bool:
    """
    Is `stored` one of our hashes (rather than a legacy plain-text value)?
    """
    return _parse(stored) is not None


def ensure_hashed(value: str, slow: bool = True) -> str:
    """
    `value` hashed, unless it already is: for values that may come from
    code (plain text) or from the DB (already hashed).
    """
    return value if is_hashed(value) else hash_secret(value, slow=slow)


def verify_secret(secret, stored) -> bool:
    """
    Does `secret` match the hash `stored`? False for anything that isn't
    a non-empty string or a valid hash: plain text never matches.
    """
    if not isinstance(secret, str) or not secret:
        return False
    parsed = _parse(stored)
    if parsed is None:
        return False
    scheme, iterations, salt, digest = parsed
    return hmac.compare_digest(_digest(secret, salt, scheme, iterations),
                               digest)
