import pytest
from security import hash_password, verify_password


def test_hash_password_returns_string():
    password = "password123"
    hashed = hash_password(password)
    assert isinstance(hashed, str)


def test_hash_differs_from_password():
    password = "password123"
    hashed = hash_password(password)
    assert hashed != password


def test_hashing_same_password_produces_different_hashes():
    password = "password123"
    hash1 = hash_password(password)
    hash2 = hash_password(password)
    assert hash1 != hash2


def test_correct_password_returns_true():
    password = "password123"
    hashed = hash_password(password)
    assert verify_password(password, hashed) is True


def test_incorrect_password_returns_false():
    password = "password123"
    wrong_password = "wrongpassword"
    hashed = hash_password(password)
    assert verify_password(wrong_password, hashed) is False


def test_malformed_hash_returns_false():
    password = "password123"
    malformed_hash = "not-a-real-hash"
    assert verify_password(password, malformed_hash) is False
