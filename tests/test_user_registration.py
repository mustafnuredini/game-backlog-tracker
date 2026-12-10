import pytest
import api
import sqlite3
import psycopg
from fastapi.testclient import TestClient

client = TestClient(api.app)

def test_register_user_success(monkeypatch):
    monkeypatch.setattr(
        "api.register_user",
        lambda username, email, password: 1,
    )

    response = client.post(
        "/register",
        json={
            "username": "testuser",
            "email": "test@example.com",
            "password": "password123",
        },
    )

    assert response.status_code == 201
    data = response.json()
    assert data["id"] == 1
    assert data["username"] == "testuser"
    assert data["email"] == "test@example.com"
    assert "password" not in data
    assert "hashed_password" not in data

def test_register_user_duplicate_conflict(monkeypatch):
    def mock_register_user(username, email, password):
        raise sqlite3.IntegrityError("Unique constraint failed")

    monkeypatch.setattr("api.register_user", mock_register_user)

    # Test duplicate username
    response = client.post(
        "/register",
        json={
            "username": "duplicate",
            "email": "test1@example.com",
            "password": "password123",
        },
    )
    assert response.status_code == 409

    # Test duplicate email
    response = client.post(
        "/register",
        json={
            "username": "newuser",
            "email": "duplicate@example.com",
            "password": "password123",
        },
    )
    assert response.status_code == 409
    assert response.json()["detail"] == "Username or email already exists."

def test_register_user_missing_fields():
    # Test missing password
    response = client.post(
        "/register",
        json={
            "username": "testuser",
            "email": "test@example.com",
        },
    )
    assert response.status_code == 422

def test_register_user_invalid_email():
    response = client.post(
        "/register",
        json={
            "username": "testuser",
            "email": "not-an-email",
            "password": "password123",
        },
    )

    assert response.status_code == 422

def test_register_user_short_password():
    response = client.post(
        "/register",
        json={
            "username": "testuser",
            "email": "test@example.com",
            "password": "short",
        },
    )

    assert response.status_code == 422

def test_register_user_short_username():
    response = client.post(
        "/register",
        json={
            "username": "ab",
            "email": "test@example.com",
            "password": "password123",
        },
    )

    assert response.status_code == 422
