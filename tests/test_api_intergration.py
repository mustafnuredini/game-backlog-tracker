import pytest
from fastapi.testclient import TestClient
import jwt
from datetime import datetime, timedelta, timezone
from auth import create_access_token, JWT_SECRET_KEY

import api
import database


@pytest.fixture
def test_client(tmp_path, monkeypatch):
    db_path = tmp_path / "test_games.db"

    database.initialize_db(db_path)

    # Create a test user for the integration tests
    test_user_id = database.create_user(
        "testuser", "test@example.com", "hash1", db_path=db_path
    )

    # Mock get_user_by_id for auth
    def mock_get_user(user_id, db_path=db_path):
        return database.get_user_by_id(user_id, db_path=db_path)

    monkeypatch.setattr(api, "get_user_by_id", mock_get_user)

    # Connect the API to the temporary test database.
    monkeypatch.setattr(
        api,
        "get_games",
        lambda user_id: database.get_games(user_id, db_path=db_path),
    )
    monkeypatch.setattr(
        api,
        "get_game_by_rawg_id",
        lambda rawg_id, user_id: database.get_game_by_rawg_id(
            rawg_id, user_id, db_path=db_path
        ),
    )
    monkeypatch.setattr(
        api,
        "add_game",
        lambda **kwargs: database.add_game(**kwargs, db_path=db_path),
    )
    monkeypatch.setattr(
        api,
        "update_game_status",
        lambda game_id, status, user_id: database.update_game_status(
            game_id, status, user_id, db_path=db_path
        ),
    )
    monkeypatch.setattr(
        api,
        "delete_game",
        lambda game_id, user_id: database.delete_game(
            game_id, user_id, db_path=db_path
        ),
    )
    monkeypatch.setattr(
        api,
        "get_game_stats",
        lambda user_id: database.get_game_stats(user_id, db_path=db_path),
    )
    monkeypatch.setattr(
        api,
        "get_game_by_id",
        lambda game_id, user_id: database.get_game_by_id(
            game_id, user_id, db_path=db_path
        ),
    )

    return TestClient(api.app), test_user_id


def get_auth_headers(test_user_id):
    """Generate authorization headers with a valid token for testing."""
    token = create_access_token(test_user_id)
    return {"Authorization": f"Bearer {token}"}


def test_complete_game_lifecycle(test_client):
    client, test_user_id = test_client
    auth_headers = get_auth_headers(test_user_id)

    # 1. Create a game.
    create_response = client.post(
        "/games",
        json={
            "rawg_id": 987654,
            "name": "Integration Test Game",
            "released": "2025-01-01",
            "rating": 4.5,
        },
        headers=auth_headers,
    )

    assert create_response.status_code == 201
    game_id = create_response.json()["id"]

    # 2. Retrieve the game.
    list_response = client.get("/games", headers=auth_headers)

    assert list_response.status_code == 200
    assert list_response.json()["total"] == 1
    assert len(list_response.json()["games"]) == 1
    assert list_response.json()["games"][0]["name"] == (
        "Integration Test Game"
    )

    # 3. Update its status.
    update_response = client.patch(
        f"/games/{game_id}",
        json={"status": "Playing"},
        headers=auth_headers,
    )

    assert update_response.status_code == 200

    updated_games = client.get("/games", headers=auth_headers).json()
    assert updated_games["games"][0]["status"] == "Playing"

    # 4. Delete the game.
    delete_response = client.delete(
        f"/games/{game_id}",
        headers=auth_headers,
    )

    assert delete_response.status_code == 200
    assert client.get("/games", headers=auth_headers).json()["games"] == []


def test_duplicate_game_is_rejected(test_client):
    client, test_user_id = test_client
    auth_headers = get_auth_headers(test_user_id)

    game_data = {
        "rawg_id": 987654,
        "name": "Integration Test Game",
        "released": "2025-01-01",
        "rating": 4.5,
    }

    first_response = client.post(
        "/games",
        json=game_data,
        headers=auth_headers,
    )

    second_response = client.post(
        "/games",
        json=game_data,
        headers=auth_headers,
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 409

    games = client.get("/games", headers=auth_headers).json()
    assert games["total"] == 1
    assert len(games["games"]) == 1


def test_get_game_stats_integration(test_client):
    client, test_user_id = test_client
    auth_headers = get_auth_headers(test_user_id)

    client.post(
        "/games",
        json={
            "rawg_id": 3498,
            "name": "Grand Theft Auto V",
            "released": "2013-09-17",
            "rating": 4.5,
        },
        headers=auth_headers,
    )

    client.post(
        "/games",
        json={
            "rawg_id": 3328,
            "name": "The Witcher 3",
            "released": "2015-05-18",
            "rating": 5.0,
        },
        headers=auth_headers,
    )

    response = client.get("/games/stats", headers=auth_headers)

    assert response.status_code == 200

    stats = response.json()

    assert stats["total_games"] == 2
    assert stats["average_rating"] == 4.75
    assert stats["games_by_status"] == {
        "Want to Play": 2
    }
    assert stats["games_with_release_date"] == 2
    assert stats["games_without_release_date"] == 0


def test_get_game_stats_scoped_to_requesting_user(test_client, tmp_path, monkeypatch):
    """Alice's stats must not include Bob's games."""
    test_client, _ = test_client
    db_path = tmp_path / "stats_scope.db"
    database.initialize_db(db_path)
    alice_id = database.create_user(
        "alice", "alice@example.com", "hash1", db_path=db_path)
    bob_id = database.create_user(
        "bob", "bob@example.com", "hash2", db_path=db_path)

    database.add_game(3498, "GTA V", "2013-09-17", 4.5,
                      db_path=db_path, user_id=alice_id)
    database.add_game(3328, "The Witcher 3", "2015-05-18",
                      5.0, db_path=db_path, user_id=bob_id)

    monkeypatch.setattr(api, "get_user_by_id", lambda user_id: database.get_user_by_id(
        user_id, db_path=db_path))
    monkeypatch.setattr(api, "get_game_stats", lambda user_id: database.get_game_stats(
        user_id, db_path=db_path))

    alice_headers = get_auth_headers(alice_id)
    bob_headers = get_auth_headers(bob_id)

    alice_stats = test_client.get("/games/stats", headers=alice_headers).json()
    bob_stats = test_client.get("/games/stats", headers=bob_headers).json()

    assert alice_stats["total_games"] == 1
    assert alice_stats["average_rating"] == 4.5
    assert alice_stats["games_by_status"] == {"Want to Play": 1}

    assert bob_stats["total_games"] == 1
    assert bob_stats["average_rating"] == 5.0
    assert bob_stats["games_by_status"] == {"Want to Play": 1}


def test_get_game_stats_returns_empty_stats_for_user_with_no_games(test_client, tmp_path, monkeypatch):
    """A user with no games gets valid empty statistics."""
    test_client, _ = test_client
    db_path = tmp_path / "empty_stats.db"
    database.initialize_db(db_path)
    alice_id = database.create_user(
        "alice", "alice@example.com", "hash1", db_path=db_path)
    bob_id = database.create_user(
        "bob", "bob@example.com", "hash2", db_path=db_path)

    # Only Bob has games; Alice has none.
    database.add_game(3498, "GTA V", "2013-09-17", 4.5,
                      db_path=db_path, user_id=bob_id)

    monkeypatch.setattr(api, "get_user_by_id", lambda user_id: database.get_user_by_id(
        user_id, db_path=db_path))
    monkeypatch.setattr(api, "get_game_stats", lambda user_id: database.get_game_stats(
        user_id, db_path=db_path))

    alice_headers = get_auth_headers(alice_id)
    alice_stats = test_client.get("/games/stats", headers=alice_headers).json()

    assert alice_stats["total_games"] == 0
    assert alice_stats["average_rating"] is None
    assert alice_stats["games_by_status"] == {}
    assert alice_stats["games_with_release_date"] == 0
    assert alice_stats["games_without_release_date"] == 0


def test_user_cannot_retrieve_another_users_game(test_client, tmp_path, monkeypatch):
    """Alice cannot fetch Bob's individual game by guessing its ID."""
    client, _ = test_client
    db_path = tmp_path / "cross_user_game.db"
    database.initialize_db(db_path)

    alice_id = database.create_user(
        "alice", "alice@example.com", "hash1", db_path=db_path)
    bob_id = database.create_user(
        "bob", "bob@example.com", "hash2", db_path=db_path)

    bob_game_id = database.add_game(
        12345, "Bob's Game", db_path=db_path, user_id=bob_id)

    monkeypatch.setattr(api, "get_user_by_id",
                        lambda user_id: database.get_user_by_id(
                            user_id, db_path=db_path))
    monkeypatch.setattr(api, "get_game_by_id",
                        lambda game_id, user_id: database.get_game_by_id(
                            game_id, user_id, db_path=db_path))

    alice_headers = get_auth_headers(alice_id)

    response = client.get(
        f"/games/{bob_game_id}", headers=alice_headers)

    assert response.status_code == 404


def test_user_cannot_update_another_users_game(test_client, tmp_path, monkeypatch):
    """Alice cannot change Bob's game status."""
    client, _ = test_client
    db_path = tmp_path / "cross_user_update.db"
    database.initialize_db(db_path)

    alice_id = database.create_user(
        "alice", "alice@example.com", "hash1", db_path=db_path)
    bob_id = database.create_user(
        "bob", "bob@example.com", "hash2", db_path=db_path)

    bob_game_id = database.add_game(
        12345, "Bob's Game", db_path=db_path, user_id=bob_id)

    monkeypatch.setattr(api, "get_user_by_id",
                        lambda user_id: database.get_user_by_id(
                            user_id, db_path=db_path))
    monkeypatch.setattr(api, "update_game_status",
                        lambda game_id, status, user_id: database.update_game_status(
                            game_id, status, user_id, db_path=db_path))

    alice_headers = get_auth_headers(alice_id)

    response = client.patch(
        f"/games/{bob_game_id}",
        json={"status": "Completed"},
        headers=alice_headers,
    )

    assert response.status_code == 404


def test_user_cannot_delete_another_users_game(test_client, tmp_path, monkeypatch):
    """Alice cannot delete Bob's game."""
    client, _ = test_client
    db_path = tmp_path / "cross_user_delete.db"
    database.initialize_db(db_path)

    alice_id = database.create_user(
        "alice", "alice@example.com", "hash1", db_path=db_path)
    bob_id = database.create_user(
        "bob", "bob@example.com", "hash2", db_path=db_path)

    bob_game_id = database.add_game(
        12345, "Bob's Game", db_path=db_path, user_id=bob_id)

    monkeypatch.setattr(api, "get_user_by_id",
                        lambda user_id: database.get_user_by_id(
                            user_id, db_path=db_path))
    monkeypatch.setattr(api, "delete_game",
                        lambda game_id, user_id: database.delete_game(
                            game_id, user_id, db_path=db_path))

    alice_headers = get_auth_headers(alice_id)

    response = client.delete(f"/games/{bob_game_id}", headers=alice_headers)

    assert response.status_code == 404
    # Bob's game still exists.
    assert database.get_game_by_id(
        bob_game_id, bob_id, db_path=db_path) is not None


def test_unauthenticated_requests_are_rejected(test_client):
    """Requests without a bearer token get 401."""
    client, _ = test_client

    for path, method in [("/games", "get"), (f"/games/1", "get"),
                         (f"/games/1", "patch"), (f"/games/1", "delete")]:
        response = getattr(client, method)(path)

        assert response.status_code == 401, f"{method.upper()} {path} should be rejected"


def test_invalid_token_is_rejected(test_client):
    """Requests with an invalid bearer token get 401."""
    client, _ = test_client
    bad_headers = {"Authorization": "Bearer invalid.token.value"}

    response = client.get("/games", headers=bad_headers)

    assert response.status_code == 401


def test_bob_can_access_own_game_while_alice_cannot(test_client, tmp_path, monkeypatch):
    """Verify that access is correctly scoped: Bob can see his, Alice can't see Bob's."""
    client, _ = test_client
    db_path = tmp_path / "access_scope.db"
    database.initialize_db(db_path)

    alice_id = database.create_user(
        "alice", "alice@example.com", "hash1", db_path=db_path)
    bob_id = database.create_user(
        "bob", "bob@example.com", "hash2", db_path=db_path)

    bob_game_id = database.add_game(
        12345, "Bob's Game", db_path=db_path, user_id=bob_id)

    # Mock all necessary functions for this specific test DB
    monkeypatch.setattr(api, "get_user_by_id",
                        lambda user_id: database.get_user_by_id(
                            user_id, db_path=db_path))
    monkeypatch.setattr(api, "get_game_by_id",
                        lambda game_id, user_id: database.get_game_by_id(
                            game_id, user_id, db_path=db_path))

    alice_headers = get_auth_headers(alice_id)
    bob_headers = get_auth_headers(bob_id)

    # Alice gets 404
    assert client.get(f"/games/{bob_game_id}",
                      headers=alice_headers).status_code == 404

    # Bob gets 200
    bob_resp = client.get(f"/games/{bob_game_id}", headers=bob_headers)
    assert bob_resp.status_code == 200
    assert bob_resp.json()["name"] == "Bob's Game"


def test_user_cannot_update_notes_or_details_of_another_users_game(test_client, tmp_path, monkeypatch):
    """Alice cannot change Bob's game notes or details."""
    client, _ = test_client
    db_path = tmp_path / "cross_user_mutations.db"
    database.initialize_db(db_path)

    alice_id = database.create_user(
        "alice", "alice@example.com", "hash1", db_path=db_path)
    bob_id = database.create_user(
        "bob", "bob@example.com", "hash2", db_path=db_path)

    bob_game_id = database.add_game(
        12345, "Bob's Game", db_path=db_path, user_id=bob_id)

    monkeypatch.setattr(api, "get_user_by_id",
                        lambda user_id: database.get_user_by_id(
                            user_id, db_path=db_path))
    monkeypatch.setattr(api, "update_game_notes",
                        lambda game_id, notes, user_id: database.update_game_notes(
                            game_id, notes, user_id, db_path=db_path))
    monkeypatch.setattr(api, "update_game_details",
                        lambda game_id, updates, user_id: database.update_game_details(
                            game_id, updates, user_id, db_path=db_path))

    alice_headers = get_auth_headers(alice_id)

    # Try updating notes
    assert client.patch(
        f"/games/{bob_game_id}/notes",
        json={"notes": "Hacked!"},
        headers=alice_headers,
    ).status_code == 404

    # Try updating details
    assert client.patch(
        f"/games/{bob_game_id}/details",
        json={"name": "Hacked Name"},
        headers=alice_headers,
    ).status_code == 404


def test_expired_token_is_rejected(test_client):
    """Requests with an expired bearer token get 401."""
    client, _ = test_client

    # Create a token that expired 10 minutes ago
    expired_time = datetime.now(timezone.utc) - timedelta(minutes=10)
    payload = {
        "sub": "1",
        "iat": expired_time - timedelta(minutes=30),
        "exp": expired_time,
    }
    expired_token = jwt.encode(payload, JWT_SECRET_KEY, algorithm="HS256")

    headers = {"Authorization": f"Bearer {expired_token}"}
    response = client.get("/games", headers=headers)

    assert response.status_code == 401
    assert response.json()["detail"] == "Could not validate credentials."
