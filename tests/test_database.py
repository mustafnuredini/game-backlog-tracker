import sqlite3

import pytest

from database import (
    add_game,
    get_games,
    get_game_by_id,
    get_game_by_rawg_id,
    get_game_stats,
    initialize_db,
    update_game_status,
    update_game_notes,
    update_game_details,
    delete_game,
    get_connection,
    create_user,
    get_user_by_email,
    get_user_by_id,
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
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=test_db)

    add_game(12345, "Elden Ring", db_path=test_db, user_id=alice_id)
    add_game(67890, "Baldur's Gate 3", db_path=test_db, user_id=alice_id)

    games = get_games(user_id=alice_id, db_path=test_db)

    assert len(games) == 2
    assert games[0]["name"] == "Baldur's Gate 3"
    assert games[1]["name"] == "Elden Ring"


def test_get_game_by_id(test_db):
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=test_db)

    game_id = add_game(
        12345,
        "Elden Ring",
        "2022-02-25",
        4.5,
        db_path=test_db,
        user_id=alice_id,
    )

    game = get_game_by_id(game_id, alice_id, db_path=test_db)

    assert game is not None
    assert game["id"] == game_id
    assert game["name"] == "Elden Ring"
    assert game["rawg_id"] == 12345


def test_get_nonexistent_game_by_id(test_db):
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=test_db)
    game = get_game_by_id(99999, alice_id, db_path=test_db)

    assert game is None


def test_get_game_by_id_requires_owning_user(test_db):
    """A user cannot retrieve another user's game by guessing its ID."""
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=test_db)
    bob_id = create_user("bob", "bob@example.com", "hash2", db_path=test_db)

    game_id = add_game(12345, "Elden Ring", db_path=test_db, user_id=alice_id)

    # Bob tries to access Alice's game
    game = get_game_by_id(game_id, bob_id, db_path=test_db)
    assert game is None


def test_duplicate_rawg_id_rejected_for_same_user(test_db):
    """Same user cannot add the same RAWG game twice."""
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=test_db)
    add_game(12345, "Elden Ring", db_path=test_db, user_id=alice_id)

    with pytest.raises(sqlite3.IntegrityError):
        add_game(12345, "Duplicate Elden Ring",
                 db_path=test_db, user_id=alice_id)


def test_same_rawg_id_allowed_for_null_user_id(test_db):
    """Same RAWG game can be added multiple times when user_id is NULL (unassigned)."""
    game_id_1 = add_game(12345, "Elden Ring", db_path=test_db, user_id=None)
    game_id_2 = add_game(12345, "Elden Ring Again",
                         db_path=test_db, user_id=None)

    # Both succeed with different game IDs (SQLite allows NULL in UNIQUE(rawg_id, user_id))
    assert game_id_1 != game_id_2


def test_update_game_status(test_db):
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=test_db)

    game_id = add_game(
        12345,
        "Elden Ring",
        db_path=test_db,
        user_id=alice_id,
    )

    result = update_game_status(
        game_id,
        "Playing",
        alice_id,
        db_path=test_db,
    )

    assert result is True

    games = get_games(user_id=alice_id, db_path=test_db)
    assert games[0]["status"] == "Playing"


def test_update_game_status_rejects_invalid_status(test_db):
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=test_db)
    game_id = add_game(
        12345,
        "Elden Ring",
        db_path=test_db,
        user_id=alice_id,
    )

    with pytest.raises(ValueError):
        update_game_status(
            game_id,
            "In Progress",
            alice_id,
            db_path=test_db,
        )


def test_delete_game(test_db):
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=test_db)

    game_id = add_game(12345, "Elden Ring", db_path=test_db, user_id=alice_id)

    result = delete_game(game_id, alice_id, db_path=test_db)

    assert result is True
    assert get_games(user_id=alice_id, db_path=test_db) == []


def test_update_game_status_by_other_user(test_db):
    """Bob cannot change Alice's game status; returns False and leaves it unchanged."""
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=test_db)
    bob_id = create_user("bob", "bob@example.com", "hash2", db_path=test_db)

    game_id = add_game(
        12345, "Elden Ring", db_path=test_db, user_id=alice_id,
    )

    result = update_game_status(game_id, "Playing", bob_id, db_path=test_db)

    assert result is False
    game = get_game_by_id(game_id, alice_id, db_path=test_db)
    assert game["status"] == "Want to Play"


def test_update_game_notes_by_other_user(test_db):
    """Bob cannot change Alice's game notes; returns False and leaves them unchanged."""
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=test_db)
    bob_id = create_user("bob", "bob@example.com", "hash2", db_path=test_db)

    game_id = add_game(
        12345, "Elden Ring", db_path=test_db, user_id=alice_id,
    )

    result = update_game_notes(game_id, "Bob's notes", bob_id, db_path=test_db)

    assert result is False
    game = get_game_by_id(game_id, alice_id, db_path=test_db)
    assert game["notes"] == ""


def test_update_game_details_by_other_user(test_db):
    """Bob cannot change Alice's game details; returns False and leaves them unchanged."""
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=test_db)
    bob_id = create_user("bob", "bob@example.com", "hash2", db_path=test_db)

    game_id = add_game(
        3498, "Grand Theft Auto V", "2013-09-17", 4.5,
        db_path=test_db, user_id=alice_id,
    )

    result = update_game_details(
        game_id, {"name": "Bob's Game"}, bob_id, db_path=test_db,
    )

    assert result is False
    game = get_game_by_id(game_id, alice_id, db_path=test_db)
    assert game["name"] == "Grand Theft Auto V"
    assert game["rating"] == 4.5


def test_delete_game_by_other_user(test_db):
    """Bob cannot delete Alice's game; returns False and the game remains."""
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=test_db)
    bob_id = create_user("bob", "bob@example.com", "hash2", db_path=test_db)

    game_id = add_game(12345, "Elden Ring", db_path=test_db, user_id=alice_id)

    result = delete_game(game_id, bob_id, db_path=test_db)

    assert result is False
    # Verify the specific game still exists and belongs to Alice
    game = get_game_by_id(game_id, alice_id, db_path=test_db)
    assert game is not None
    assert game["name"] == "Elden Ring"


def test_delete_nonexistent_game(test_db):
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=test_db)
    result = delete_game(99999, alice_id, db_path=test_db)

    assert result is False


def test_update_game_notes(test_db):
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=test_db)
    game_id = add_game(
        12345,
        "Elden Ring",
        db_path=test_db,
        user_id=alice_id,
    )

    result = update_game_notes(
        game_id,
        "Play with friends.",
        alice_id,
        db_path=test_db,
    )

    assert result is True

    game = get_game_by_id(game_id, alice_id, db_path=test_db)
    assert game["notes"] == "Play with friends."


def test_update_nonexistent_game_notes(test_db):
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=test_db)
    result = update_game_notes(
        99999,
        "Some notes",
        alice_id,
        db_path=test_db,
    )

    assert result is False


def test_update_game_notes_empty(test_db):
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=test_db)
    game_id = add_game(
        12345,
        "Elden Ring",
        db_path=test_db,
        user_id=alice_id,
    )

    # First set some notes
    update_game_notes(game_id, "Initial notes", alice_id, db_path=test_db)

    # Then clear them
    result = update_game_notes(game_id, "", alice_id, db_path=test_db)

    assert result is True

    game = get_game_by_id(game_id, alice_id, db_path=test_db)
    assert game["notes"] == ""


def test_update_game_notes_long(test_db):
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=test_db)
    game_id = add_game(
        12345,
        "Elden Ring",
        db_path=test_db,
        user_id=alice_id,
    )

    long_notes = "a" * 2000
    result = update_game_notes(game_id, long_notes, alice_id, db_path=test_db)

    assert result is True

    game = get_game_by_id(game_id, alice_id, db_path=test_db)
    assert game["notes"] == long_notes


def test_update_game_notes_special_characters(test_db):
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=test_db)
    game_id = add_game(
        12345,
        "Elden Ring",
        db_path=test_db,
        user_id=alice_id,
    )

    special_notes = "Notes with 'quotes', \"double quotes\", & ampersand, <tags>, and 新しい"
    result = update_game_notes(
        game_id, special_notes, alice_id, db_path=test_db)

    assert result is True

    game = get_game_by_id(game_id, alice_id, db_path=test_db)
    assert game["notes"] == special_notes


def test_update_game_details_single_field(test_db):
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=test_db)
    game_id = add_game(
        3498,
        "Grand Theft Auto V",
        "2013-09-17",
        4.5,
        db_path=test_db,
        user_id=alice_id,
    )

    update_game_details(
        game_id,
        {"rating": 4.8},
        alice_id,
        db_path=test_db,
    )

    game = get_game_by_id(game_id, alice_id, db_path=test_db)

    assert game["rating"] == 4.8
    assert game["name"] == "Grand Theft Auto V"
    assert game["released"] == "2013-09-17"


def test_update_game_details_multiple_fields(test_db):
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=test_db)
    game_id = add_game(
        3498,
        "Grand Theft Auto V",
        "2013-09-17",
        4.5,
        db_path=test_db,
        user_id=alice_id,
    )

    update_game_details(
        game_id,
        {"name": "GTA V", "rating": 4.9},
        alice_id,
        db_path=test_db,
    )

    game = get_game_by_id(game_id, alice_id, db_path=test_db)

    assert game["name"] == "GTA V"
    assert game["rating"] == 4.9


def test_update_game_details_game_not_found(test_db):
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=test_db)
    result = update_game_details(
        999,
        {"rating": 4.8},
        alice_id,
        db_path=test_db,
    )

    assert result is False


def test_get_game_stats(test_db):
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=test_db)
    add_game(3498, "GTA V", "2013-09-17", 4.5,
             db_path=test_db, user_id=alice_id)
    bob_id = create_user("bob", "bob@example.com", "hash2", db_path=test_db)
    add_game(3328, "The Witcher 3", "2015-05-18",
             5.0, db_path=test_db, user_id=bob_id)
    charlie_id = create_user(
        "charlie", "charlie@example.com", "hash3", db_path=test_db)
    add_game(9999, "Unreleased Game", None, None,
             db_path=test_db, user_id=charlie_id)

    stats = get_game_stats(alice_id, db_path=test_db)

    assert stats["total_games"] == 1  # Only Alice's GTA V
    assert stats["average_rating"] == 4.5
    assert stats["games_by_status"] == {
        "Want to Play": 1
    }
    assert stats["games_with_release_date"] == 1
    assert stats["games_without_release_date"] == 0


def test_get_game_stats_empty_database(test_db):
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=test_db)

    stats = get_game_stats(alice_id, db_path=test_db)

    assert stats["total_games"] == 0
    assert stats["average_rating"] is None
    assert stats["games_by_status"] == {}
    assert stats["games_with_release_date"] == 0
    assert stats["games_without_release_date"] == 0


def test_get_game_stats_release_year_isolation(test_db):
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=test_db)
    bob_id = create_user("bob", "bob@example.com",
                         "hash2", db_path=test_db)

    add_game(3498, "GTA V", "2013-09-17", 4.5,
             db_path=test_db, user_id=alice_id)
    add_game(12345, "Elden Ring", "2022-02-25", 4.5,
             db_path=test_db, user_id=alice_id)
    add_game(3328, "The Witcher 3", "2015-05-18", 5.0,
             db_path=test_db, user_id=bob_id)

    alice_stats = get_game_stats(alice_id, db_path=test_db)
    assert alice_stats["release_counts"] == {
        "2013": 1,
        "2022": 1,
    }

    bob_stats = get_game_stats(bob_id, db_path=test_db)
    assert bob_stats["release_counts"] == {
        "2015": 1,
    }


def test_get_game_stats_multiple_games(test_db):
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=test_db)
    bob_id = create_user("bob", "bob@example.com",
                         "hash2", db_path=test_db)

    add_game(3498, "GTA V", "2013-09-17", 4.5,
             db_path=test_db, user_id=alice_id)
    add_game(12345, "Elden Ring", "2022-02-25", 4.0,
             db_path=test_db, user_id=alice_id)
    add_game(67890, "Cyberpunk 2077", None, 3.5,
             db_path=test_db, user_id=alice_id)
    add_game(3328, "The Witcher 3", "2015-05-18", 5.0,
             db_path=test_db, user_id=bob_id)

    update_game_status(
        add_game(9999, "Unreleased Game", None, None,
                 db_path=test_db, user_id=alice_id),
        "Playing", alice_id, db_path=test_db,
    )

    stats = get_game_stats(alice_id, db_path=test_db)

    assert stats["total_games"] == 4
    # AVG ignores NULL ratings, so only 4.5, 4.0, 3.5 count
    assert stats["average_rating"] == round((4.5 + 4.0 + 3.5) / 3, 2)
    assert stats["games_by_status"] == {
        "Want to Play": 3,
        "Playing": 1,
    }
    assert stats["release_counts"] == {
        "2013": 1,
        "2022": 1,
    }
    assert stats["games_with_release_date"] == 2
    assert stats["games_without_release_date"] == 2


def test_get_game_stats_different_statuses(test_db):
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=test_db)
    bob_id = create_user("bob", "bob@example.com", "hash2", db_path=test_db)

    game1 = add_game(3498, "GTA V", db_path=test_db, user_id=alice_id)
    game2 = add_game(3328, "The Witcher 3", db_path=test_db, user_id=bob_id)

    update_game_status(game1, "Playing", alice_id, db_path=test_db)
    update_game_status(game2, "Completed", bob_id, db_path=test_db)

    alice_stats = get_game_stats(alice_id, db_path=test_db)
    assert alice_stats["games_by_status"] == {
        "Playing": 1,
    }

    bob_stats = get_game_stats(bob_id, db_path=test_db)
    assert bob_stats["games_by_status"] == {
        "Completed": 1,
    }


def test_initialize_db_creates_users_table(test_db):
    with get_connection(test_db) as conn:
        cursor = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='users'")
        assert cursor.fetchone() is not None


def test_initialize_db_called_twice_is_idempotent(test_db):
    initialize_db(test_db)  # Second time
    with get_connection(test_db) as conn:
        cursor = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='users'")
        assert cursor.fetchone() is not None


def test_users_table_columns(test_db):
    with get_connection(test_db) as conn:
        cursor = conn.execute("PRAGMA table_info(users)")
        columns = {row["name"] for row in cursor.fetchall()}
        expected = {"id", "username", "email", "hashed_password", "created_at"}
        assert expected.issubset(columns)


def test_user_insertion_requires_all_fields(test_db):
    with get_connection(test_db) as conn:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO users (username, email) VALUES (?, ?)", ("bob", "bob@example.com"))


def test_games_user_id_column_exists_and_defaults_to_null(test_db):
    with get_connection(test_db) as conn:
        cursor = conn.execute("PRAGMA table_info(games)")
        columns = {row["name"] for row in cursor.fetchall()}
        assert "user_id" in columns

    game_id = add_game(111, "Test Game", db_path=test_db)
    with get_connection(test_db) as conn:
        row = conn.execute(
            "SELECT user_id FROM games WHERE id = ?", (game_id,)).fetchone()
        assert row["user_id"] is None  # Default is NULL for unassigned games


def test_sqlite_foreign_key_enforcement(test_db):
    with get_connection(test_db) as conn:
        # Inserting a game pointing to a non-existent user should fail when foreign keys are enabled
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO games (name, rawg_id, user_id) VALUES (?, ?, ?)",
                ("Game with bad user", 99999, 99999),
            )


def test_valid_user_id_foreign_key(test_db):
    with get_connection(test_db) as conn:
        cursor = conn.execute(
            "INSERT INTO users (username, email, hashed_password) VALUES (?, ?, ?)",
            ("alice", "alice@example.com", "pass"),
        )
        user_id = cursor.lastrowid

        cursor = conn.execute(
            "INSERT INTO games (name, rawg_id, user_id) VALUES (?, ?, ?)",
            ("Alice's Game", 12345, user_id),
        )
        game_id = cursor.lastrowid

    with get_connection(test_db) as conn:
        row = conn.execute(
            "SELECT user_id FROM games WHERE id = ?", (game_id,)).fetchone()
        assert row["user_id"] == user_id


def test_get_games_per_user(test_db):
    """Test that get_games(user_id) returns only games belonging to that user."""
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=test_db)
    bob_id = create_user("bob", "bob@example.com", "hash2", db_path=test_db)

    # Alice's games
    add_game(111, "Alice's Game 1", db_path=test_db, user_id=alice_id)
    add_game(222, "Alice's Game 2", db_path=test_db, user_id=alice_id)

    # Bob's games
    add_game(333, "Bob's Game 1", db_path=test_db, user_id=bob_id)

    # Legacy game (unassigned)
    add_game(444, "Legacy Game", db_path=test_db, user_id=None)

    # Alice sees only her 2 games
    alice_games = get_games(user_id=alice_id, db_path=test_db)
    assert len(alice_games) == 2
    assert {g["name"] for g in alice_games} == {
        "Alice's Game 1", "Alice's Game 2"}

    # Bob sees only his 1 game
    bob_games = get_games(user_id=bob_id, db_path=test_db)
    assert len(bob_games) == 1
    assert bob_games[0]["name"] == "Bob's Game 1"

    # Neither sees the legacy game when querying by user_id
    assert all(g["name"] != "Legacy Game" for g in alice_games)
    assert all(g["name"] != "Legacy Game" for g in bob_games)


def test_get_games_returns_none_for_user_id_none(test_db):
    """A None user_id retrieves no games (scoped retrieval, no all-games escape hatch)."""
    add_game(111, "Game A", db_path=test_db, user_id=None)
    add_game(112, "Game B", db_path=test_db, user_id=None)

    games = get_games(None, db_path=test_db)

    assert games == []


def test_get_games_requires_user_id(test_db):
    """user_id is required; calling get_games without it raises TypeError."""
    with pytest.raises(TypeError):
        get_games(db_path=test_db)


# User tests
def test_create_user_success(test_db):
    """Test creating a user successfully returns the new user's ID."""
    user_id = create_user("testuser", "test@example.com",
                          "hashed_password_123", db_path=test_db)
    assert user_id is not None
    assert isinstance(user_id, int)
    assert user_id > 0


def test_create_user_returned_id_matches(test_db):
    """Test that the returned ID matches the inserted user's ID."""
    user_id = create_user("testuser", "test@example.com",
                          "hashed_password_123", db_path=test_db)

    with get_connection(test_db) as conn:
        row = conn.execute(
            "SELECT id FROM users WHERE id = ?", (user_id,)).fetchone()
        assert row is not None
        assert row["id"] == user_id


def test_get_user_by_email_existing(test_db):
    """Test retrieving an existing user by email."""
    create_user("testuser", "test@example.com",
                "hashed_password_123", db_path=test_db)

    user = get_user_by_email("test@example.com", db_path=test_db)

    assert user is not None
    assert user["username"] == "testuser"
    assert user["email"] == "test@example.com"
    assert user["hashed_password"] == "hashed_password_123"


def test_get_user_by_email_unknown_returns_none(test_db):
    """Test that unknown email returns None."""
    user = get_user_by_email("nonexistent@example.com", db_path=test_db)
    assert user is None


def test_duplicate_username_rejected(test_db):
    """Test that duplicate usernames are rejected."""
    create_user("user1", "one@example.com", "pass", db_path=test_db)

    with pytest.raises(sqlite3.IntegrityError):
        create_user("user1", "two@example.com", "pass", db_path=test_db)


def test_duplicate_email_rejected(test_db):
    """Test that duplicate emails are rejected."""
    create_user("user1", "same@example.com", "pass", db_path=test_db)

    with pytest.raises(sqlite3.IntegrityError):
        create_user("user2", "same@example.com", "pass", db_path=test_db)


def test_user_includes_hashed_password(test_db):
    """Test that returned user dict includes hashed_password field."""
    create_user("testuser", "test@example.com",
                "my_secure_hash_abc123", db_path=test_db)

    user = get_user_by_email("test@example.com", db_path=test_db)

    assert user is not None
    assert "hashed_password" in user
    assert user["hashed_password"] == "my_secure_hash_abc123"


def test_get_user_by_id_existing(test_db):
    "Test retrieving a user by id"
    user_id = create_user(
        "testuser",
        "test@example.com",
        "hashed_password_123",
        db_path=test_db,
    )

    user = get_user_by_id(user_id, db_path=test_db)

    assert user is not None
    assert user["username"] == "testuser"
    assert user["email"] == "test@example.com"
    assert user["hashed_password"] == "hashed_password_123"


def test_get_user_by_id_unknown_returns_none(test_db):
    """Test that unknown id returns None."""
    user = get_user_by_id(9999, db_path=test_db)
    assert user is None


def test_same_rawg_game_can_belong_to_different_users(test_db):
    """Same RAWG game can belong to different users."""
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=test_db)
    bob_id = create_user("bob", "bob@example.com", "hash2", db_path=test_db)

    alice_game_id = add_game(
        12345, "Elden Ring", db_path=test_db, user_id=alice_id)
    bob_game_id = add_game(12345, "Elden Ring",
                           db_path=test_db, user_id=bob_id)

    assert alice_game_id > 0
    assert bob_game_id > 0
    assert alice_game_id != bob_game_id

    alice_game = get_game_by_id(alice_game_id, alice_id, db_path=test_db)
    bob_game = get_game_by_id(bob_game_id, bob_id, db_path=test_db)

    assert alice_game["rawg_id"] == 12345
    assert alice_game["user_id"] == alice_id
    assert bob_game["rawg_id"] == 12345
    assert bob_game["user_id"] == bob_id


def test_same_user_cannot_add_same_rawg_game_twice(test_db):
    """Same user cannot add the same RAWG game twice."""
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=test_db)

    add_game(12345, "Elden Ring", db_path=test_db, user_id=alice_id)

    with pytest.raises(sqlite3.IntegrityError):
        add_game(12345, "Elden Ring Duplicate",
                 db_path=test_db, user_id=alice_id)


def test_existing_unassigned_games_preserved_on_reinitialize(test_db):
    """Existing unassigned games are preserved when initialize_db is called again."""
    # Insert a game with user_id NULL (unassigned)
    game_id = add_game(12345, "Unassigned Game", db_path=test_db, user_id=None)

    initialize_db(test_db)

    game = get_game_by_id(game_id, None, db_path=test_db)
    assert game is not None
    assert game["id"] == game_id
    assert game["name"] == "Unassigned Game"
    assert game["user_id"] is None  # user_id remains NULL


def test_game_with_null_rawg_id_survives_migration(tmp_path):
    """Test: Existing game with rawg_id = NULL survives migration unchanged."""
    db_path = tmp_path / "test_null_rawg.db"

    # Create old schema DB with a NULL rawg_id row
    with sqlite3.connect(db_path) as conn:
        conn.execute("""
            CREATE TABLE games (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                rawg_id INTEGER UNIQUE,
                name TEXT NOT NULL,
                released TEXT,
                rating REAL,
                image_url TEXT,
                status TEXT NOT NULL DEFAULT 'Want to Play'
                    CHECK (
                        status IN (
                            'Want to Play',
                            'Playing',
                            'Completed',
                            'Dropped'
                        )
                    ),
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        # Insert game with NULL rawg_id (no rawg_id column specified = NULL)
        conn.execute(
            "INSERT INTO games (id, name, status) VALUES (1, 'Unknown Game', 'Playing')"
        )
        conn.commit()

    # Verify original state: rawg_id is NULL
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM games WHERE id = 1").fetchone()
        assert row is not None
        assert row["name"] == "Unknown Game"
        assert row["rawg_id"] is None

    # Run migration
    initialize_db(db_path)

    # Verify row survives with NULL rawg_id unchanged
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM games WHERE id = 1").fetchone()
        assert row is not None
        assert row["id"] == 1  # ID preserved
        assert row["name"] == "Unknown Game"
        assert row["rawg_id"] is None  # rawg_id still NULL
        assert row["status"] == "Playing"

        # Verify composite unique index exists
        indexes = conn.execute("PRAGMA index_list(games)").fetchall()
        composite_found = False
        for idx in indexes:
            if idx["unique"] == 1:
                info = conn.execute(
                    f"PRAGMA index_info({idx['name']})").fetchall()
                cols = [row["name"] for row in info]
                if set(cols) == {"rawg_id", "user_id"}:
                    composite_found = True
                    break
        assert composite_found


def test_database_with_composite_constraint_initialized_repeatedly(tmp_path):
    """Test: Database with new composite constraint can be initialized repeatedly safely."""
    db_path = tmp_path / "test_repeated.db"

    # Fresh DB initialization - creates tables with composite constraint
    initialize_db(db_path)

    # Add a game
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=db_path)
    game_id = add_game(12345, "Test Game", db_path=db_path, user_id=alice_id)

    # Run initialize_db multiple more times
    for i in range(3):
        initialize_db(db_path)

        # Game should still exist with same ID
        game = get_game_by_id(game_id, alice_id, db_path=db_path)
        assert game is not None
        assert game["id"] == game_id
        assert game["name"] == "Test Game"

        # Constraint should still work
        with pytest.raises(sqlite3.IntegrityError):
            add_game(12345, f"Duplicate {i}",
                     db_path=db_path, user_id=alice_id)


def test_database_without_old_or_new_constraint_gets_composite(tmp_path):
    """Test: DB with no unique constraint on games gets composite constraint added."""
    db_path = tmp_path / "test_no_constraint.db"

    # Create a games table WITHOUT any unique constraint
    with sqlite3.connect(db_path) as conn:
        conn.execute("""
            CREATE TABLE games (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                rawg_id INTEGER,
                name TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Want to Play',
                notes TEXT DEFAULT ''
            )
        """)
        conn.execute(
            "INSERT INTO games (id, rawg_id, name, status) VALUES (1, 111, 'Game A', 'Playing')"
        )
        conn.execute(
            "INSERT INTO games (id, rawg_id, name, status) VALUES (2, 222, 'Game B', 'Want to Play')"
        )
        conn.commit()

    # Verify no unique constraint exists before migration
    with get_connection(db_path) as conn:
        indexes = conn.execute("PRAGMA index_list(games)").fetchall()
        rawg_id_unique = any(
            idx["unique"] == 1
            for idx in indexes
            if any(row["name"] == "rawg_id" for row in conn.execute(
                f"PRAGMA index_info({idx['name']})"
            ).fetchall())
        )
        assert not rawg_id_unique, "Should start with no rawg_id unique constraint"

    # Run initialize_db
    initialize_db(db_path)

    # Verify composite constraint now exists
    with get_connection(db_path) as conn:
        indexes = conn.execute("PRAGMA index_list(games)").fetchall()
        composite_found = False
        for idx in indexes:
            if idx["unique"] == 1:
                info = conn.execute(
                    f"PRAGMA index_info({idx['name']})").fetchall()
                cols = [row["name"] for row in info]
                if set(cols) == {"rawg_id", "user_id"}:
                    composite_found = True
                    break
        assert composite_found, "Composite constraint should be added"

        # Verify both rows survived
        rows = list(conn.execute("SELECT * FROM games").fetchall())
        assert len(rows) == 2
        assert {r["name"] for r in rows} == {"Game A", "Game B"}


# Tests for get_game_by_rawg_id scoping
def test_get_game_by_rawg_id_finds_user_game(test_db):
    """Alice can find her game by RAWG ID."""
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=test_db)
    add_game(12345, "Elden Ring", db_path=test_db, user_id=alice_id)

    game = get_game_by_rawg_id(12345, alice_id, db_path=test_db)

    assert game is not None
    assert game["name"] == "Elden Ring"
    assert game["user_id"] == alice_id


def test_get_game_by_rawg_id_different_user_returns_none(test_db):
    """Bob gets None when looking up Alice's game."""
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=test_db)
    bob_id = create_user("bob", "bob@example.com", "hash2", db_path=test_db)
    add_game(12345, "Elden Ring", db_path=test_db, user_id=alice_id)

    game = get_game_by_rawg_id(12345, bob_id, db_path=test_db)

    assert game is None


def test_get_game_by_rawg_id_different_users_same_rawg_id(test_db):
    """Alice and Bob can each find their own copy of the same RAWG game."""
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=test_db)
    bob_id = create_user("bob", "bob@example.com", "hash2", db_path=test_db)

    add_game(12345, "Elden Ring", db_path=test_db, user_id=alice_id)
    add_game(12345, "Elden Ring", db_path=test_db, user_id=bob_id)

    alice_game = get_game_by_rawg_id(12345, alice_id, db_path=test_db)
    bob_game = get_game_by_rawg_id(12345, bob_id, db_path=test_db)

    assert alice_game is not None
    assert alice_game["user_id"] == alice_id
    assert bob_game is not None
    assert bob_game["user_id"] == bob_id
    assert alice_game["id"] != bob_game["id"]


def test_get_game_by_rawg_id_nonexistent_returns_none(test_db):
    """A lookup for a nonexistent RAWG ID returns None."""
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=test_db)

    game = get_game_by_rawg_id(999999, alice_id, db_path=test_db)

    assert game is None


def test_get_game_by_rawg_id_none_user_id_finds_unassigned(test_db):
    """A None user ID only finds unassigned games."""
    # Insert an unassigned game
    add_game(111, "Unassigned Game", db_path=test_db, user_id=None)

    # Alice's games
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=test_db)
    add_game(222, "Alice's Game", db_path=test_db, user_id=alice_id)

    # Lookup with None user_id should find the unassigned game
    game = get_game_by_rawg_id(111, None, db_path=test_db)

    assert game is not None
    assert game["name"] == "Unassigned Game"
    assert game["user_id"] is None

    # But Alice should not see this game when using her user_id
    alice_game = get_game_by_rawg_id(111, alice_id, db_path=test_db)
    assert alice_game is None
