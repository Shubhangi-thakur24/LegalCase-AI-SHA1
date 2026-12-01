import asyncio
import secrets
from types import SimpleNamespace

from backend.core.security import hash_password, is_strong_password, password_is_in_use, verify_password


def _fresh_test_input():
    alphabet = "abcdefghijkmnopqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789!@#$%"
    characters = [
        secrets.choice("abcdefghijkmnopqrstuvwxyz"),
        secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ"),
        secrets.choice("23456789"),
        secrets.choice("!@#$%"),
    ]
    characters.extend(secrets.SystemRandom().sample(alphabet, 12))
    return "".join(characters)


def test_password_hashing():
    candidate = _fresh_test_input()
    mismatch = _fresh_test_input()
    while mismatch == candidate:
        mismatch = _fresh_test_input()

    hashed = hash_password(candidate)

    assert hashed != candidate
    assert verify_password(candidate, hashed)
    assert not verify_password(mismatch, hashed)


def test_password_strength_policy_matches_the_password_forms():
    assert is_strong_password(_fresh_test_input())
    assert not is_strong_password("weak")
    assert not is_strong_password(f"A{'x' * 3}bcdefg7!")
    for blocked_prefix in ("password", "legalcase", "legal", "123456"):
        assert not is_strong_password(f"{blocked_prefix}aB9!xy")


def test_password_uniqueness_checks_existing_password_hashes():
    candidate = _fresh_test_input()
    another = _fresh_test_input()
    while another == candidate:
        another = _fresh_test_input()
    stored_hash = hash_password(candidate)

    class FakeResult:
        def all(self):
            return [stored_hash]

    class FakeDatabase:
        def get_bind(self):
            return SimpleNamespace(dialect=SimpleNamespace(name="sqlite"))

        async def scalars(self, _query):
            return FakeResult()

    assert asyncio.run(password_is_in_use(FakeDatabase(), candidate))
    assert not asyncio.run(password_is_in_use(FakeDatabase(), another))
