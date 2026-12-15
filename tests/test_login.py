import pytest
import api
from fastapi.testclient import TestClient

client = TestClient(api.app)


def test_login_success(monkeypatch):
    monkeypatch.setattr(
        "api.get_user_by_email",
        lambda email: {
            "id": 1,
            "username": "testuser",
            "email": email,
            "hashed_password": "hashed_password",
        },
    )
    monkeypatch.setattr(
        "api.verify_password",
        lambda password, hashed: True,
    )
    monkeypatch.setattr(
        "api.create_access_token",
        lambda user_id: "mock_access_token",
    )

    response = client.post(
        "/login",
        json={
            "email": "test@example.com",
            "password": "password123",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["access_token"] == "mock_access_token"


def test_login_invalid_email(monkeypatch):
    monkeypatch.setattr(
        "api.get_user_by_email",
        lambda email: None,
    )

    response = client.post(
        "/login",
        json={
            "email": "nonexistent@example.com",
            "password": "password123",
        },
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password."


def test_login_invalid_password(monkeypatch):
    monkeypatch.setattr(
        "api.get_user_by_email",
        lambda email: {
            "id": 1,
            "username": "testuser",
            "email": email,
            "hashed_password": "hashed_password",
        },
    )
    monkeypatch.setattr(
        "api.verify_password",
        lambda password, hashed: False,
    )

    response = client.post(
        "/login",
        json={
            "email": "test@example.com",
            "password": "wrongpassword",
        },
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password."


def test_login_missing_email():
    response = client.post(
        "/login",
        json={
            "password": "password123",
        },
    )

    assert response.status_code == 422


def test_login_missing_password():
    response = client.post(
        "/login",
        json={
            "email": "test@example.com",
        },
    )

    assert response.status_code == 422


def test_login_invalid_email_format():
    response = client.post(
        "/login",
        json={
            "email": "not-an-email",
            "password": "password123",
        },
    )

    assert response.status_code == 422


def test_login_response_does_not_expose_sensitive_info(monkeypatch):
    monkeypatch.setattr(
        "api.get_user_by_email",
        lambda email: {
            "id": 1,
            "username": "testuser",
            "email": email,
            "hashed_password": "hashed_password",
        },
    )
    monkeypatch.setattr(
        "api.verify_password",
        lambda password, hashed: True,
    )
    monkeypatch.setattr(
        "api.create_access_token",
        lambda user_id: "mock_access_token",
    )

    response = client.post(
        "/login",
        json={
            "email": "test@example.com",
            "password": "password123",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["access_token"] == "mock_access_token"
    assert "password" not in data
    assert "hashed_password" not in data