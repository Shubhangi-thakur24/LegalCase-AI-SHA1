import asyncio
from types import SimpleNamespace

from backend.core.security import hash_password, is_strong_password, password_is_in_use, verify_password


def test_password_hashing():
    password = "TestPassword123!"
    hashed = hash_password(password)

    assert hashed != password
    assert verify_password(password, hashed)
    assert not verify_password("WrongPassword123!", hashed)


def test_password_strength_policy_matches_the_password_forms():
    assert is_strong_password("StrongPassword123!")
    assert not is_strong_password("weak")
    assert not is_strong_password("Passsssword123!")
    assert not is_strong_password("Legalcase123!")


def test_password_uniqueness_checks_existing_password_hashes():
    password = "StrongPassword123!"
    stored_hash = hash_password(password)

    class FakeResult:
        def all(self):
            return [stored_hash]

    class FakeDatabase:
        def get_bind(self):
            return SimpleNamespace(dialect=SimpleNamespace(name="sqlite"))

        async def scalars(self, _query):
            return FakeResult()

    assert asyncio.run(password_is_in_use(FakeDatabase(), password))
    assert not asyncio.run(password_is_in_use(FakeDatabase(), "AnotherStrong123!"))