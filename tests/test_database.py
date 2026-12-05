import sqlite3

import pytest

from database import (
    add_game,
    get_games,
    get_game_by_id,
    get_game_stats,
    initialize_db,
    update_game_status,
    update_game_notes,
    update_game_details,
    delete_game,
    get_connection
)


@pytest.fixture
def test_db(tmp_path):
    db_path = tmp_path / "test_games.db"
    initialize_db(db_path)
    return db_path


def test_add_game(test_db):
    game_id = add_game(
        12345,
        "Elden Ring",
        "2022-02-25",
        4.5,
        db_path=test_db,
    )

    assert game_id == 1


def test_get_games(test_db):
    add_game(12345, "Elden Ring", db_path=test_db)
    add_game(67890, "Baldur's Gate 3", db_path=test_db)

    games = get_games(db_path=test_db)

    assert len(games) == 2
    assert games[0]["name"] == "Baldur's Gate 3"
    assert games[1]["name"] == "Elden Ring"


def test_get_game_by_id(test_db):
    game_id = add_game(
        12345,
        "Elden Ring",
        "2022-02-25",
        4.5,
        db_path=test_db,
    )

    game = get_game_by_id(game_id, db_path=test_db)

    assert game is not None
    assert game["id"] == game_id
    assert game["name"] == "Elden Ring"
    assert game["rawg_id"] == 12345


def test_get_nonexistent_game_by_id(test_db):
    game = get_game_by_id(99999, db_path=test_db)

    assert game is None


def test_duplicate_rawg_id_rejected(test_db):
    add_game(12345, "Elden Ring", db_path=test_db)

    with pytest.raises(sqlite3.IntegrityError):
        add_game(12345, "Duplicate Elden Ring", db_path=test_db)


def test_update_game_status(test_db):
    game_id = add_game(
        12345,
        "Elden Ring",
        db_path=test_db,
    )

    result = update_game_status(
        game_id,
        "Playing",
        db_path=test_db,
    )

    assert result is True

    games = get_games(db_path=test_db)
    assert games[0]["status"] == "Playing"


def test_update_game_status_rejects_invalid_status(test_db):
    game_id = add_game(
        12345,
        "Elden Ring",
        db_path=test_db,
    )

    with pytest.raises(ValueError):
        update_game_status(
            game_id,
            "In Progress",
            db_path=test_db,
        )


def test_delete_game(test_db):
    game_id = add_game(12345, "Elden Ring", db_path=test_db)

    result = delete_game(game_id, db_path=test_db)

    assert result is True
    assert get_games(db_path=test_db) == []


def test_delete_nonexistent_game(test_db):
    result = delete_game(99999, db_path=test_db)

    assert result is False


def test_update_game_notes(test_db):
    game_id = add_game(
        12345,
        "Elden Ring",
        db_path=test_db,
    )

    result = update_game_notes(
        game_id,
        "Play with friends.",
        db_path=test_db,
    )

    assert result is True

    game = get_game_by_id(game_id, db_path=test_db)
    assert game["notes"] == "Play with friends."


def test_update_nonexistent_game_notes(test_db):
    result = update_game_notes(
        99999,
        "Some notes",
        db_path=test_db,
    )

    assert result is False


def test_update_game_notes_empty(test_db):
    game_id = add_game(
        12345,
        "Elden Ring",
        db_path=test_db,
    )

    # First set some notes
    update_game_notes(game_id, "Initial notes", db_path=test_db)

    # Then clear them
    result = update_game_notes(game_id, "", db_path=test_db)

    assert result is True

    game = get_game_by_id(game_id, db_path=test_db)
    assert game["notes"] == ""


def test_update_game_notes_long(test_db):
    game_id = add_game(
        12345,
        "Elden Ring",
        db_path=test_db,
    )

    long_notes = "a" * 2000
    result = update_game_notes(game_id, long_notes, db_path=test_db)

    assert result is True

    game = get_game_by_id(game_id, db_path=test_db)
    assert game["notes"] == long_notes


def test_update_game_notes_special_characters(test_db):
    game_id = add_game(
        12345,
        "Elden Ring",
        db_path=test_db,
    )

    special_notes = "Notes with 'quotes', \"double quotes\", & ampersand, <tags>, and 新しい"
    result = update_game_notes(game_id, special_notes, db_path=test_db)

    assert result is True

    game = get_game_by_id(game_id, db_path=test_db)
    assert game["notes"] == special_notes


def test_update_game_details_single_field(test_db):
    game_id = add_game(
        3498,
        "Grand Theft Auto V",
        "2013-09-17",
        4.5,
        db_path=test_db,
    )

    update_game_details(
        game_id,
        {"rating": 4.8},
        db_path=test_db,
    )

    game = get_game_by_id(game_id, db_path=test_db)

    assert game["rating"] == 4.8
    assert game["name"] == "Grand Theft Auto V"
    assert game["released"] == "2013-09-17"


def test_update_game_details_multiple_fields(test_db):
    game_id = add_game(
        3498,
        "Grand Theft Auto V",
        "2013-09-17",
        4.5,
        db_path=test_db,
    )

    update_game_details(
        game_id,
        {"name": "GTA V", "rating": 4.9},
        db_path=test_db,
    )

    game = get_game_by_id(game_id, db_path=test_db)

    assert game["name"] == "GTA V"
    assert game["rating"] == 4.9


def test_update_game_details_game_not_found(test_db):
    result = update_game_details(
        999,
        {"rating": 4.8},
        db_path=test_db,
    )

    assert result is False


def test_get_game_stats(test_db):
    add_game(3498, "GTA V", "2013-09-17", 4.5, db_path=test_db)
    add_game(3328, "The Witcher 3", "2015-05-18", 5.0, db_path=test_db)
    add_game(9999, "Unreleased Game", None, None, db_path=test_db)

    stats = get_game_stats(db_path=test_db)

    assert stats["total_games"] == 3
    assert stats["average_rating"] == 4.75
    assert stats["games_by_status"] == {
        "Want to Play": 3
    }
    assert stats["games_with_release_date"] == 2
    assert stats["games_without_release_date"] == 1


def test_get_game_stats_empty_database(test_db):
    stats = get_game_stats(db_path=test_db)

    assert stats["total_games"] == 0
    assert stats["average_rating"] is None
    assert stats["games_by_status"] == {}
    assert stats["games_with_release_date"] == 0
    assert stats["games_without_release_date"] == 0


def test_get_game_stats_different_statuses(test_db):
    game1 = add_game(3498, "GTA V", db_path=test_db)
    game2 = add_game(3328, "The Witcher 3", db_path=test_db)

    update_game_status(game1, "Playing", db_path=test_db)
    update_game_status(game2, "Completed", db_path=test_db)

    stats = get_game_stats(db_path=test_db)

    assert stats["games_by_status"] == {
        "Playing": 1,
        "Completed": 1,
    }


def test_initialize_db_creates_users_table(test_db):
    with get_connection(test_db) as conn:
        cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='users'")
        assert cursor.fetchone() is not None


def test_initialize_db_called_twice_is_idempotent(test_db):
    initialize_db(test_db)  # Second time
    with get_connection(test_db) as conn:
        cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='users'")
        assert cursor.fetchone() is not None


def test_users_table_columns(test_db):
    with get_connection(test_db) as conn:
        cursor = conn.execute("PRAGMA table_info(users)")
        columns = {row["name"] for row in cursor.fetchall()}
        expected = {"id", "username", "email", "hashed_password", "created_at"}
        assert expected.issubset(columns)


def test_duplicate_username_rejected(test_db):
    with get_connection(test_db) as conn:
        conn.execute("INSERT INTO users (username, email, hashed_password) VALUES (?, ?, ?)", ("alice", "alice@example.com", "pass"))
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("INSERT INTO users (username, email, hashed_password) VALUES (?, ?, ?)", ("alice", "bob@example.com", "pass"))


def test_duplicate_email_rejected(test_db):
    with get_connection(test_db) as conn:
        conn.execute("INSERT INTO users (username, email, hashed_password) VALUES (?, ?, ?)", ("alice", "alice@example.com", "pass"))
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("INSERT INTO users (username, email, hashed_password) VALUES (?, ?, ?)", ("bob", "alice@example.com", "pass"))


def test_user_insertion_requires_all_fields(test_db):
    with get_connection(test_db) as conn:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("INSERT INTO users (username, email) VALUES (?, ?)", ("bob", "bob@example.com"))
