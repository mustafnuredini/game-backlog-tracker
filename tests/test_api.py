import pytest
import api
import sqlite3
from fastapi.testclient import TestClient
from auth import create_access_token


client = TestClient(api.app)

# Test user for authenticated requests
TEST_USER = {
    "id": 1,
    "username": "testuser",
    "email": "test@example.com",
    "hashed_password": "hashed_password",
}


def get_auth_headers(user_id=TEST_USER["id"]):
    """Generate authorization headers with a valid token for testing."""
    token = create_access_token(user_id)
    return {"Authorization": f"Bearer {token}"}


def test_create_game_success(monkeypatch):
    monkeypatch.setattr(
        api,
        "get_game_by_rawg_id",
        lambda rawg_id, user_id: None,
    )
    monkeypatch.setattr(
        api,
        "add_game",
        lambda **kwargs: 1,
    )
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.post(
        "/games",
        json={
            "rawg_id": 999999,
            "name": "Test Game",
            "released": "2025-01-01",
            "rating": 4.2,
        },
        headers=get_auth_headers(),
    )

    assert response.status_code == 201
    assert response.json()["id"] == 1
    assert response.json()["name"] == "Test Game"
    assert response.json()["status"] == "Want to Play"


def test_create_duplicate_game_returns_409(monkeypatch):
    monkeypatch.setattr(
        api,
        "get_game_by_rawg_id",
        lambda rawg_id, user_id: {"id": 1, "name": "Test Game"},
    )
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.post(
        "/games",
        json={
            "rawg_id": 999999,
            "name": "Test Game",
        },
        headers=get_auth_headers(),
    )

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "This game is already in your backlog."
    )


def test_create_game_rejects_invalid_data(monkeypatch):
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.post(
        "/games",
        json={
            "rawg_id": 999999,
            "name": "",
            "rating": 8,
        },
        headers=get_auth_headers(),
    )

    assert response.status_code == 422


def test_update_game_status_success(monkeypatch):
    monkeypatch.setattr(
        api,
        "update_game_status",
        lambda game_id, status, user_id: True,
    )
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.patch(
        "/games/1",
        json={"status": "Playing"},
        headers=get_auth_headers(),
    )

    assert response.status_code == 200
    assert response.json()["id"] == 1
    assert response.json()["status"] == "Playing"


def test_update_nonexistent_game_returns_404(monkeypatch):
    monkeypatch.setattr(
        api,
        "update_game_status",
        lambda game_id, status, user_id: False,
    )
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.patch(
        "/games/99999",
        json={"status": "Completed"},
        headers=get_auth_headers(),
    )

    assert response.status_code == 404


def test_update_game_status_rejects_invalid_status(monkeypatch):
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.patch(
        "/games/1",
        json={"status": "In Progress"},
        headers=get_auth_headers(),
    )

    assert response.status_code == 422


def test_delete_game_success(monkeypatch):
    monkeypatch.setattr(
        api,
        "delete_game",
        lambda game_id, user_id: True,
    )
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.delete("/games/1", headers=get_auth_headers())

    assert response.status_code == 200
    assert response.json()["message"] == (
        "Game 1 deleted successfully."
    )


def test_delete_nonexistent_game_returns_404(monkeypatch):
    monkeypatch.setattr(
        api,
        "delete_game",
        lambda game_id, user_id: False,
    )
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.delete("/games/99999", headers=get_auth_headers())

    assert response.status_code == 404
    assert response.json()["detail"] == (
        "Game with ID 99999 not found."
    )


def test_create_game_rejects_invalid_release_date(monkeypatch):
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.post(
        "/games",
        json={
            "rawg_id": 999999,
            "name": "Test Game",
            "released": "not-a-date",
            "rating": 4.2,
        },
        headers=get_auth_headers(),
    )

    assert response.status_code == 422


def test_create_game_handles_database_duplicate(monkeypatch):
    def raise_integrity_error(**kwargs):
        raise sqlite3.IntegrityError("UNIQUE constraint failed")

    monkeypatch.setattr(
        api,
        "get_game_by_rawg_id",
        lambda rawg_id, user_id: None,
    )
    monkeypatch.setattr(
        api,
        "add_game",
        raise_integrity_error,
    )
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.post(
        "/games",
        json={
            "rawg_id": 999999,
            "name": "Test Game",
            "released": "2025-01-01",
            "rating": 4.2,
        },
        headers=get_auth_headers(),
    )

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "This game is already in your backlog."
    )


def test_list_games_returns_all_games(monkeypatch):
    sample_games = [
        {"id": 1, "name": "Elden Ring", "status": "Playing"},
        {"id": 2, "name": "Minecraft", "status": "Completed"},
    ]

    monkeypatch.setattr("api.get_games", lambda user_id: sample_games)
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.get("/games", headers=get_auth_headers())

    assert response.status_code == 200
    assert response.json()["total"] == 2
    assert response.json()["limit"] == 10
    assert response.json()["offset"] == 0
    assert response.json()["games"] == sample_games


def test_list_games_filters_by_status(monkeypatch):
    sample_games = [
        {"id": 1, "name": "Elden Ring", "status": "Playing"},
        {"id": 2, "name": "Minecraft", "status": "Completed"},
    ]

    monkeypatch.setattr("api.get_games", lambda user_id: sample_games)
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.get("/games?status=Playing", headers=get_auth_headers())

    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["games"] == [
        {"id": 1, "name": "Elden Ring", "status": "Playing"}
    ]


def test_list_games_filters_by_status_case_insensitive(monkeypatch):
    sample_games = [
        {"id": 1, "name": "Elden Ring", "status": "Playing"},
        {"id": 2, "name": "Minecraft", "status": "Completed"},
    ]

    monkeypatch.setattr("api.get_games", lambda user_id: sample_games)
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.get("/games?status=playing", headers=get_auth_headers())

    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert len(response.json()["games"]) == 1
    assert response.json()["games"][0]["name"] == "Elden Ring"


def test_list_games_returns_empty_list_when_no_games_match(monkeypatch):
    sample_games = [
        {"id": 1, "name": "Elden Ring", "status": "Playing"},
        {"id": 2, "name": "Minecraft", "status": "Completed"},
    ]

    monkeypatch.setattr("api.get_games", lambda user_id: sample_games)
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.get("/games?status=Dropped", headers=get_auth_headers())

    assert response.status_code == 200
    assert response.json()["total"] == 0
    assert response.json()["games"] == []


def test_list_games_rejects_invalid_status(monkeypatch):
    sample_games = [
        {"id": 1, "name": "Elden Ring", "status": "Playing"},
        {"id": 2, "name": "Minecraft", "status": "Completed"},
    ]

    monkeypatch.setattr("api.get_games", lambda user_id: sample_games)
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.get("/games?status=banana", headers=get_auth_headers())

    assert response.status_code == 422
    assert response.json()["detail"] == "Invalid status: banana"


def test_list_games_respects_limit_and_offset(monkeypatch):
    sample_games = [
        {"id": 1, "name": "Elden Ring", "status": "Playing"},
        {"id": 2, "name": "Minecraft", "status": "Completed"},
        {"id": 3, "name": "Cyberpunk 2077", "status": "Playing"},
        {"id": 4, "name": "Baldur's Gate 3", "status": "Want to Play"},
    ]

    monkeypatch.setattr("api.get_games", lambda user_id: sample_games)
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.get(
        "/games?sort_by=id&limit=2&offset=1", headers=get_auth_headers())

    assert response.status_code == 200
    assert response.json()["total"] == 4
    assert response.json()["limit"] == 2
    assert response.json()["offset"] == 1
    assert response.json()["games"] == [
        {"id": 2, "name": "Minecraft", "status": "Completed"},
        {"id": 3, "name": "Cyberpunk 2077", "status": "Playing"},
    ]


def test_list_games_uses_default_limit(monkeypatch):
    sample_games = [
        {"id": i, "name": f"Game {i}", "status": "Playing"}
        for i in range(1, 13)
    ]

    monkeypatch.setattr("api.get_games", lambda user_id: sample_games)
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.get("/games?sort_by=id", headers=get_auth_headers())

    assert response.status_code == 200
    assert response.json()["total"] == 12
    assert response.json()["limit"] == 10
    assert response.json()["offset"] == 0
    assert len(response.json()["games"]) == 10
    assert response.json()["games"][0]["name"] == "Game 1"
    assert response.json()["games"][-1]["name"] == "Game 10"


def test_list_games_rejects_invalid_pagination_values(monkeypatch):
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    invalid_requests = [
        "/games?limit=0",
        "/games?limit=101",
        "/games?offset=-1",
    ]

    for url in invalid_requests:
        response = client.get(url, headers=get_auth_headers())

        assert response.status_code == 422


def test_list_games_sorts_by_name_ascending(monkeypatch):
    sample_games = [
        {"id": 1, "name": "Elden Ring", "status": "Playing"},
        {"id": 2, "name": "Minecraft", "status": "Completed"},
        {"id": 3, "name": "Cyberpunk 2077", "status": "Playing"},
    ]

    monkeypatch.setattr("api.get_games", lambda user_id: sample_games)
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.get(
        "/games?sort_by=name&sort_order=asc", headers=get_auth_headers())

    assert response.status_code == 200

    games = response.json()["games"]

    assert [game["name"] for game in games] == [
        "Cyberpunk 2077",
        "Elden Ring",
        "Minecraft",
    ]


def test_list_games_sorts_by_name_descending(monkeypatch):
    sample_games = [
        {"id": 1, "name": "Elden Ring", "status": "Playing"},
        {"id": 2, "name": "Minecraft", "status": "Completed"},
        {"id": 3, "name": "Cyberpunk 2077", "status": "Playing"},
    ]

    monkeypatch.setattr("api.get_games", lambda user_id: sample_games)
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.get(
        "/games?sort_by=name&sort_order=desc", headers=get_auth_headers())

    assert response.status_code == 200

    games = response.json()["games"]

    assert [game["name"] for game in games] == [
        "Minecraft",
        "Elden Ring",
        "Cyberpunk 2077",
    ]


def test_list_games_sorts_by_rating_ascending(monkeypatch):
    sample_games = [
        {"id": 1, "name": "Elden Ring", "rating": 4.5, "status": "Playing"},
        {"id": 2, "name": "Minecraft", "rating": 3.8, "status": "Completed"},
        {"id": 3, "name": "Cyberpunk 2077", "rating": 4.2, "status": "Playing"},
    ]

    monkeypatch.setattr("api.get_games", lambda user_id: sample_games)
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.get(
        "/games?sort_by=rating&sort_order=asc", headers=get_auth_headers())

    assert response.status_code == 200

    games = response.json()["games"]

    assert [game["rating"] for game in games] == [
        3.8,
        4.2,
        4.5,
    ]


def test_list_games_rejects_invalid_sort_field(monkeypatch):
    sample_games = [
        {"id": 1, "name": "Elden Ring", "rating": 4.5, "status": "Playing"},
    ]

    monkeypatch.setattr("api.get_games", lambda user_id: sample_games)
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.get("/games?sort_by=release_date",
                          headers=get_auth_headers())

    assert response.status_code == 422


def test_list_games_rejects_invalid_sort_order(monkeypatch):
    sample_games = [
        {"id": 1, "name": "Elden Ring", "rating": 4.5, "status": "Playing"},
    ]

    monkeypatch.setattr("api.get_games", lambda user_id: sample_games)
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.get("/games?sort_order=random",
                          headers=get_auth_headers())

    assert response.status_code == 422


def test_list_games_places_unrated_games_last(monkeypatch):
    sample_games = [
        {"id": 1, "name": "Elden Ring", "rating": 4.5, "status": "Playing"},
        {"id": 2, "name": "Unknown Game", "rating": None, "status": "Playing"},
        {"id": 3, "name": "Minecraft", "rating": 3.8, "status": "Completed"},
    ]

    monkeypatch.setattr("api.get_games", lambda user_id: sample_games)
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.get(
        "/games?sort_by=rating&sort_order=asc", headers=get_auth_headers())

    assert response.status_code == 200

    games = response.json()["games"]

    assert [game["name"] for game in games] == [
        "Minecraft",
        "Elden Ring",
        "Unknown Game",
    ]


def test_list_games_places_unrated_games_last_descending(monkeypatch):
    sample_games = [
        {"id": 1, "name": "Elden Ring", "rating": 4.5, "status": "Playing"},
        {"id": 2, "name": "Unknown Game", "rating": None, "status": "Playing"},
        {"id": 3, "name": "Minecraft", "rating": 3.8, "status": "Completed"},
    ]

    monkeypatch.setattr("api.get_games", lambda user_id: sample_games)
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.get(
        "/games?sort_by=rating&sort_order=desc", headers=get_auth_headers())

    assert response.status_code == 200

    games = response.json()["games"]

    assert [game["name"] for game in games] == [
        "Elden Ring",
        "Minecraft",
        "Unknown Game",
    ]


def test_list_games_searches_by_name(monkeypatch):
    monkeypatch.setattr(
        "api.get_games",
        lambda user_id: [
            {"id": 1, "name": "Elden Ring", "rating": 4.5, "status": "Playing"},
            {"id": 2, "name": "The Witcher 3", "rating": 4.8, "status": "Completed"},
            {"id": 3, "name": "Elden Ring Nightreign",
                "rating": 4.0, "status": "Want to Play"},
        ],
    )
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.get("/games?search=ELDEN", headers=get_auth_headers())

    assert response.status_code == 200
    data = response.json()

    assert data["total"] == 2
    assert len(data["games"]) == 2
    assert all("elden" in game["name"].lower() for game in data["games"])


def test_list_games_search_returns_no_matches(monkeypatch):
    monkeypatch.setattr("api.get_games", lambda user_id: [
        {"id": 1, "name": "Elden Ring", "rating": 4.5, "status": "Playing"},
    ])
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.get("/games?search=minecraft",
                          headers=get_auth_headers())

    assert response.status_code == 200
    assert response.json()["total"] == 0
    assert response.json()["games"] == []


def test_list_games_combines_search_and_status(monkeypatch):
    monkeypatch.setattr("api.get_games", lambda user_id: [
        {"id": 1, "name": "Elden Ring", "rating": 4.5, "status": "Playing"},
        {"id": 2, "name": "Elden Ring Nightreign",
            "rating": 4.0, "status": "Want to Play"},
        {"id": 3, "name": "The Witcher 3", "rating": 4.8, "status": "Playing"},
    ])
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.get(
        "/games?search=elden&status=Playing", headers=get_auth_headers())

    assert response.status_code == 200
    data = response.json()

    assert data["total"] == 1
    assert data["games"][0]["name"] == "Elden Ring"


def test_get_game_by_id_returns_game(monkeypatch):
    monkeypatch.setattr(
        "api.get_game_by_id",
        lambda game_id, user_id: {
            "id": 1,
            "rawg_id": 3498,
            "name": "Grand Theft Auto V",
            "released": "2013-09-17",
            "rating": 4.5,
            "status": "Playing",
            "notes": "",
        },
    )
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.get("/games/1", headers=get_auth_headers())

    assert response.status_code == 200
    assert response.json()["id"] == 1
    assert response.json()["name"] == "Grand Theft Auto V"
    assert response.json()["status"] == "Playing"


def test_get_game_by_id_returns_404(monkeypatch):
    monkeypatch.setattr(
        "api.get_game_by_id",
        lambda game_id, user_id: None,
    )
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.get("/games/999999", headers=get_auth_headers())

    assert response.status_code == 404
    assert response.json()["detail"] == "Game with ID 999999 not found."


def test_update_game_notes(monkeypatch):
    monkeypatch.setattr(
        "api.update_game_notes",
        lambda game_id, notes, user_id: True,
    )
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.patch(
        "/games/1/notes",
        json={"notes": "Play with friends."},
        headers=get_auth_headers(),
    )

    assert response.status_code == 200
    assert response.json()["id"] == 1
    assert response.json()["notes"] == "Play with friends."
    assert response.json()["message"] == "Game notes updated successfully."


def test_update_game_notes_not_found(monkeypatch):
    monkeypatch.setattr(
        "api.update_game_notes",
        lambda game_id, notes, user_id: False,
    )
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.patch(
        "/games/999999/notes",
        json={"notes": "Test notes"},
        headers=get_auth_headers(),
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Game with ID 999999 not found."


def test_update_game_notes_too_long(monkeypatch):
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.patch(
        "/games/1/notes",
        json={"notes": "a" * 2001},
        headers=get_auth_headers(),
    )

    assert response.status_code == 422


def test_update_game_notes_empty(monkeypatch):
    monkeypatch.setattr(
        "api.update_game_notes",
        lambda game_id, notes, user_id: True,
    )
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.patch(
        "/games/1/notes",
        json={"notes": ""},
        headers=get_auth_headers(),
    )

    assert response.status_code == 200
    assert response.json()["notes"] == ""


def test_update_game_notes_long(monkeypatch):
    monkeypatch.setattr(
        "api.update_game_notes",
        lambda game_id, notes, user_id: True,
    )
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    long_notes = "a" * 2000
    response = client.patch(
        "/games/1/notes",
        json={"notes": long_notes},
        headers=get_auth_headers(),
    )

    assert response.status_code == 200
    assert response.json()["notes"] == long_notes


def test_update_game_notes_special_characters(monkeypatch):
    monkeypatch.setattr(
        "api.update_game_notes",
        lambda game_id, notes, user_id: True,
    )
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    special_notes = "Notes with 'quotes', \"double quotes\", & ampersand, <tags>, and 新しい"
    response = client.patch(
        "/games/1/notes",
        json={"notes": special_notes},
        headers=get_auth_headers(),
    )

    assert response.status_code == 200
    assert response.json()["notes"] == special_notes


def test_update_game_details_rating_only(monkeypatch):
    game = {
        "id": 1,
        "rawg_id": 3498,
        "name": "Grand Theft Auto V",
        "released": "2013-09-17",
        "rating": 4.9,
        "status": "Playing",
        "notes": "",
    }

    monkeypatch.setattr(
        "api.update_game_details",
        lambda game_id, updates, user_id: True,
    )
    monkeypatch.setattr(
        "api.get_game_by_id",
        lambda game_id, user_id: game,
    )
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.patch(
        "/games/1/details",
        json={"rating": 4.9},
        headers=get_auth_headers(),
    )

    assert response.status_code == 200
    assert response.json()["game"]["rating"] == 4.9


def test_update_game_details_multiple_fields(monkeypatch):
    game = {
        "id": 1,
        "rawg_id": 3498,
        "name": "GTA V",
        "released": "2013-09-17",
        "rating": 4.9,
        "status": "Playing",
        "notes": "",
    }

    def mock_update(game_id, updates, user_id):
        game.update(updates)
        return True

    monkeypatch.setattr("api.update_game_details", mock_update)
    monkeypatch.setattr(
        "api.get_game_by_id",
        lambda game_id, user_id: game,
    )
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.patch(
        "/games/1/details",
        json={
            "name": "GTA V",
            "rating": 4.9,
        },
        headers=get_auth_headers(),
    )

    assert response.status_code == 200
    assert response.json()["game"]["name"] == "GTA V"
    assert response.json()["game"]["rating"] == 4.9


def test_update_game_details_not_found(monkeypatch):
    monkeypatch.setattr(
        "api.update_game_details",
        lambda game_id, updates, user_id: False,
    )
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.patch(
        "/games/999/details",
        json={"rating": 4.8},
        headers=get_auth_headers(),
    )

    assert response.status_code == 404


def test_update_game_details_empty_request(monkeypatch):
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.patch(
        "/games/1/details",
        json={},
        headers=get_auth_headers(),
    )

    assert response.status_code == 422


def test_update_game_details_blank_name(monkeypatch):
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.patch(
        "/games/1/details",
        json={"name": "   "},
        headers=get_auth_headers(),
    )

    assert response.status_code == 422


def test_update_game_details_clear_rating(monkeypatch):
    game = {
        "id": 1,
        "rawg_id": 3498,
        "name": "Grand Theft Auto V",
        "released": "2013-09-17",
        "rating": None,
        "status": "Playing",
        "notes": "",
    }

    def mock_update(game_id, updates, user_id):
        game.update(updates)
        return True

    monkeypatch.setattr("api.update_game_details", mock_update)
    monkeypatch.setattr(
        "api.get_game_by_id",
        lambda game_id, user_id: game,
    )
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.patch(
        "/games/1/details",
        json={"rating": None},
        headers=get_auth_headers(),
    )

    assert response.status_code == 200
    assert response.json()["game"]["rating"] is None


def test_list_games_sort_by_released_ascending(monkeypatch):
    games = [
        {"id": 1, "name": "Game A", "released": "2023-01-01",
            "rating": 4.0, "status": "Playing"},
        {"id": 2, "name": "Game B", "released": "2020-01-01",
            "rating": 4.5, "status": "Playing"},
        {"id": 3, "name": "Game C", "released": None,
            "rating": 3.5, "status": "Playing"},
    ]

    monkeypatch.setattr("api.get_games", lambda user_id: games)
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.get(
        "/games?sort_by=released&sort_order=asc", headers=get_auth_headers())

    assert response.status_code == 200

    results = response.json()["games"]

    assert results[0]["name"] == "Game B"
    assert results[1]["name"] == "Game A"
    assert results[2]["name"] == "Game C"


def test_list_games_sort_by_released_descending(monkeypatch):
    games = [
        {"id": 1, "name": "Game A", "released": "2023-01-01",
            "rating": 4.0, "status": "Playing"},
        {"id": 2, "name": "Game B", "released": "2020-01-01",
            "rating": 4.5, "status": "Playing"},
        {"id": 3, "name": "Game C", "released": None,
            "rating": 3.5, "status": "Playing"},
    ]

    monkeypatch.setattr("api.get_games", lambda user_id: games)
    monkeypatch.setattr(
        "api.get_user_by_id",
        lambda user_id: TEST_USER,
    )

    response = client.get(
        "/games?sort_by=released&sort_order=desc", headers=get_auth_headers())

    assert response.status_code == 200

    results = response.json()["games"]

    assert results[0]["name"] == "Game A"
    assert results[1]["name"] == "Game B"
    assert results[2]["name"] == "Game C"


def test_get_game_stats(monkeypatch):
    expected_stats = {
        "total_games": 10,
        "average_rating": 4.25,
        "games_by_status": {
            "Want to Play": 4,
            "Playing": 3,
            "Completed": 2,
            "Dropped": 1,
        },
        "games_with_release_date": 8,
        "games_without_release_date": 2,
    }

    monkeypatch.setattr(
        "api.get_game_stats",
        lambda user_id: expected_stats,
    )

    response = client.get("/games/stats", headers=get_auth_headers())

    assert response.status_code == 200
    assert response.json() == expected_stats


def test_search_games_success(monkeypatch):
    def mock_get(*args, **kwargs):
        class MockResponse:
            def raise_for_status(self):
                pass

            def json(self):
                return {
                    "results": [
                        {
                            "id": 123,
                            "name": "Elden Ring",
                            "released": "2022-02-25",
                            "rating": 4.5,
                            "background_image": "https://example.com/elden-ring.jpg",
                        }
                    ]
                }

        return MockResponse()

    monkeypatch.setattr(api.requests, "get", mock_get)

    response = client.get("/games/search?query=elden%20ring")

    assert response.status_code == 200

    games = response.json()

    assert len(games) == 1
    assert games[0]["rawg_id"] == 123
    assert games[0]["name"] == "Elden Ring"
    assert games[0]["rating"] == 4.5
    assert games[0]["image_url"] == "https://example.com/elden-ring.jpg"


def test_search_games_api_error(monkeypatch):
    def mock_get(*args, **kwargs):
        raise api.requests.exceptions.ConnectionError(
            "Connection failed"
        )

    monkeypatch.setattr(api.requests, "get", mock_get)

    response = client.get("/games/search?query=elden%20ring")

    assert response.status_code == 502
    assert response.json()["detail"] == "Could not connect to RAWG."
