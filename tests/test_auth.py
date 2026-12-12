from datetime import datetime, timedelta, timezone

import jwt

from auth import JWT_SECRET_KEY, create_access_token, verify_access_token


def test_token_creation_returns_string():
    user_id = 1
    token = create_access_token(user_id)
    assert isinstance(token, str)


def test_decoded_token_returns_correct_sub():
    user_id = 42
    token = create_access_token(user_id)
    decoded = jwt.decode(token, JWT_SECRET_KEY, algorithms=["HS256"])
    assert decoded["sub"] == str(user_id)


def test_token_contains_exp_claim():
    user_id = 1
    token = create_access_token(user_id)
    decoded = jwt.decode(token, JWT_SECRET_KEY, algorithms=["HS256"])
    assert "exp" in decoded


def test_token_contains_iat_claim():
    user_id = 1
    token = create_access_token(user_id)
    decoded = jwt.decode(token, JWT_SECRET_KEY, algorithms=["HS256"])
    assert "iat" in decoded


def test_token_expires_after_approximately_30_minutes():
    user_id = 1
    before = datetime.now(timezone.utc)
    token = create_access_token(user_id)
    after = datetime.now(timezone.utc)
    decoded = jwt.decode(token, JWT_SECRET_KEY, algorithms=["HS256"])
    exp = datetime.fromtimestamp(decoded["exp"], tz=timezone.utc)
    # exp should be ~30 minutes after creation
    expected_min = before + timedelta(minutes=29)
    expected_max = after + timedelta(minutes=31)
    assert expected_min <= exp <= expected_max


def test_valid_token_returns_decoded_payload():
    user_id = 1
    token = create_access_token(user_id)
    decoded = verify_access_token(token)
    assert decoded is not None
    assert decoded["sub"] == str(user_id)


def test_expired_token_returns_none():
    payload = {
        "sub": "1",
        "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
    }
    token = jwt.encode(payload, JWT_SECRET_KEY, algorithm="HS256")
    assert verify_access_token(token) is None


def test_invalid_signature_returns_none():
    forged = jwt.encode(
        {"sub": "1"},
        "wrong-secret",
        algorithm="HS256",
    )
    assert verify_access_token(forged) is None


def test_malformed_token_returns_none():
    assert verify_access_token("not-a-real-token") is None
