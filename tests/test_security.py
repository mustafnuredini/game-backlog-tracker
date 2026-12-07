import pytest
from security import hash_password, verify_password, register_user
from database import initialize_db, get_connection, execute_query


@pytest.fixture
def temp_db(tmp_path):
    db_path = tmp_path / "test_games.db"
    initialize_db(db_path)
    return db_path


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


def test_register_user(temp_db):
    username = "testuser"
    email = "test@example.com"
    password = "secretpassword"

    user_id = register_user(username, email, password, db_path=temp_db)
    assert isinstance(user_id, int)

    # Verify storage
    with get_connection(temp_db) as conn:
        user = execute_query(
            conn, "SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        assert user is not None
        assert user["username"] == username
        assert user["email"] == email
        # Ensure password is hashed and not plaintext
        assert user["hashed_password"] != password
        assert user["hashed_password"].startswith("$argon2")

        # Verify hash can be verified
        assert verify_password(password, user["hashed_password"]) is True
        assert verify_password(
            "wrongpassword", user["hashed_password"]) is False
