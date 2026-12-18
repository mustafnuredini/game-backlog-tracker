import pytest
import api
from auth import create_access_token
from fastapi.testclient import TestClient

client = TestClient(api.app)

MOCK_USER = {
    "id": 1,
    "username": "testuser",
    "email": "test@example.com",
    "hashed_password": "hashed_password",
}


def test_auth_me_returns_authenticated_user(monkeypatch):
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: MOCK_USER,
    )

    token = create_access_token(1)
    response = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == 1
    assert data["username"] == "testuser"
    assert data["email"] == "test@example.com"


def test_auth_me_invalid_token_returns_401():
    response = client.get(
        "/auth/me",
        headers={"Authorization": "Bearer not-a-real-token"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Could not validate credentials."


def test_auth_me_missing_token_returns_401():
    response = client.get("/auth/me")

    assert response.status_code == 401


def test_auth_me_does_not_expose_password_hash(monkeypatch):
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: MOCK_USER,
    )

    token = create_access_token(1)
    response = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert "hashed_password" not in data
    assert "password" not in data
