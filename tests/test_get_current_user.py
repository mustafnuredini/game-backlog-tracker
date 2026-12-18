import pytest
import api
from fastapi.testclient import TestClient
from fastapi import Depends

client = TestClient(api.app)


def test_get_current_user_valid_token(monkeypatch):
    monkeypatch.setattr(
        api,
        "verify_access_token",
        lambda token: {"sub": "1"},
    )
    monkeypatch.setattr(
        api,
        "get_user_by_id",
        lambda user_id: {"id": 1, "username": "testuser",
                         "email": "test@example.com"},
    )

    @api.app.get("/test-protected-valid")
    def protected_route(current_user=Depends(api.get_current_user)):
        return current_user

    response = client.get(
        "/test-protected-valid",
        headers={"Authorization": "Bearer valid_token"},
    )

    assert response.status_code == 200
    assert response.json()["id"] == 1


def test_get_current_user_invalid_token(monkeypatch):
    monkeypatch.setattr(
        api,
        "verify_access_token",
        lambda token: None,
    )

    @api.app.get("/test-protected-invalid")
    def protected_route(current_user=Depends(api.get_current_user)):
        return current_user

    response = client.get(
        "/test-protected-invalid",
        headers={"Authorization": "Bearer invalid_token"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Could not validate credentials."


def test_get_current_user_missing_sub(monkeypatch):
    monkeypatch.setattr(
        api,
        "verify_access_token",
        lambda token: {"other": "data"},
    )

    @api.app.get("/test-protected-missing-sub")
    def protected_route(current_user=Depends(api.get_current_user)):
        return current_user

    response = client.get(
        "/test-protected-missing-sub",
        headers={"Authorization": "Bearer token_missing_sub"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Could not validate credentials."


def test_get_current_user_invalid_sub_format(monkeypatch):
    monkeypatch.setattr(
        api,
        "verify_access_token",
        lambda token: {"sub": "not-an-int"},
    )

    @api.app.get("/test-protected-invalid-sub")
    def protected_route(current_user=Depends(api.get_current_user)):
        return current_user

    response = client.get(
        "/test-protected-invalid-sub",
        headers={"Authorization": "Bearer invalid_sub"},
    )

    assert response.status_code == 401


def test_get_current_user_non_positive_id(monkeypatch):
    monkeypatch.setattr(
        api,
        "verify_access_token",
        lambda token: {"sub": "0"},
    )

    @api.app.get("/test-protected-non-positive")
    def protected_route(current_user=Depends(api.get_current_user)):
        return current_user

    response = client.get(
        "/test-protected-non-positive",
        headers={"Authorization": "Bearer zero_id"},
    )

    assert response.status_code == 401


def test_get_current_user_nonexistent_user(monkeypatch):
    monkeypatch.setattr(
        api,
        "verify_access_token",
        lambda token: {"sub": "999"},
    )
    monkeypatch.setattr(
        api,
        "get_user_by_id",
        lambda user_id: None,
    )

    @api.app.get("/test-protected-nonexistent")
    def protected_route(current_user=Depends(api.get_current_user)):
        return current_user

    response = client.get(
        "/test-protected-nonexistent",
        headers={"Authorization": "Bearer unknown_user"},
    )

    assert response.status_code == 401
