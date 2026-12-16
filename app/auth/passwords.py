"""Argon2 password hashing and constant-work unknown-user verification."""

from functools import lru_cache

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

_hasher = PasswordHasher(time_cost=2, memory_cost=19_456, parallelism=1)


def hash_password(password: str) -> str:
    """Hash a password with Argon2id."""
    return _hasher.hash(password)


def verify_password(password: str, encoded_hash: str) -> bool:
    """Verify a password, returning false for wrong passwords or invalid hashes."""
    try:
        return _hasher.verify(encoded_hash, password)
    except (VerifyMismatchError, InvalidHashError, VerificationError):
        return False


@lru_cache(maxsize=1)
def dummy_password_hash() -> str:
    """Create one non-user hash to equalize unknown-username login work."""
    return hash_password("not-a-real-account-password")
