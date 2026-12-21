"""Tests for database schema migration (games table rawg_id UNIQUE -> UNIQUE(rawg_id, user_id))."""
import sqlite3

import pytest

from database import (
    add_game,
    get_games,
    get_game_by_id,
    initialize_db,
    create_user,
    get_connection,
)


def create_old_schema_db(db_path):
    """Create a database with the old games schema (rawg_id UNIQUE, no user_id)."""
    with sqlite3.connect(db_path) as conn:
        conn.execute("""
            CREATE TABLE users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                email TEXT UNIQUE NOT NULL,
                hashed_password TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        # Old games schema: rawg_id was UNIQUE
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
        # Insert test data
        conn.execute("""
            INSERT INTO games (id, rawg_id, name, released, rating, image_url, status, notes, created_at)
            VALUES (1, 12345, 'Elden Ring', '2022-02-25', 4.5, 'https://example.com/elden.jpg', 'Playing', 'Test notes', datetime('now'))
        """)
        conn.commit()


def test_migrate_preserves_existing_game_data(tmp_path):
    """Test 1-4: Migration preserves game with all fields intact."""
    db_path = tmp_path / "test_migrate.db"
    create_old_schema_db(db_path)

    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM games WHERE id = 1").fetchone()
        assert row is not None
        assert row["name"] == "Elden Ring"
        assert row["rawg_id"] == 12345
        assert row["status"] == "Playing"
        assert row["notes"] == "Test notes"
        assert row["image_url"] == "https://example.com/elden.jpg"

    initialize_db(db_path)

    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM games WHERE id = 1").fetchone()
        assert row is not None
        assert row["id"] == 1  # ID preserved
        assert row["name"] == "Elden Ring"
        assert row["rawg_id"] == 12345
        assert row["status"] == "Playing"
        assert row["notes"] == "Test notes"
        assert row["image_url"] == "https://example.com/elden.jpg"
        assert row["user_id"] is None  # NULL for unassigned


def test_migrate_allows_same_rawg_for_different_users(tmp_path):
    """Test 5: After migration, same rawg_id can belong to different users."""
    db_path = tmp_path / "test_migrate.db"
    create_old_schema_db(db_path)

    initialize_db(db_path)

    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=db_path)
    bob_id = create_user("bob", "bob@example.com", "hash2", db_path=db_path)

    # Add a new game that's NOT in old data
    alice_game_id = add_game(
        99999, "New Game", db_path=db_path, user_id=alice_id)
    bob_game_id = add_game(99999, "New Game", db_path=db_path, user_id=bob_id)

    assert alice_game_id > 0
    assert bob_game_id > 0
    assert alice_game_id != bob_game_id

    alice_game = get_game_by_id(alice_game_id, alice_id, db_path=db_path)
    bob_game = get_game_by_id(bob_game_id, bob_id, db_path=db_path)

    assert alice_game["rawg_id"] == 99999
    assert alice_game["user_id"] == alice_id
    assert bob_game["rawg_id"] == 99999
    assert bob_game["user_id"] == bob_id


def test_migrate_old_unassigned_game_coexists_with_user_games(tmp_path):
    """Test: Old unassigned game (user_id=NULL) can coexist with user-assigned games."""
    db_path = tmp_path / "test_migrate.db"
    create_old_schema_db(db_path)

    initialize_db(db_path)

    # Old game with rawg_id=12345, user_id=NULL exists
    # Alice should be able to add the same rawg_id with her user_id
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=db_path)

    alice_game_id = add_game(12345, "Elden Ring (Alice)",
                             db_path=db_path, user_id=alice_id)
    assert alice_game_id > 0

    # Bob can also add it
    bob_id = create_user("bob", "bob@example.com", "hash2", db_path=db_path)
    bob_game_id = add_game(12345, "Elden Ring (Bob)",
                           db_path=db_path, user_id=bob_id)
    assert bob_game_id > 0


def test_migrate_same_user_cannot_add_same_rawg_twice(tmp_path):
    """Test 6: Same user cannot add same rawg_id twice."""
    db_path = tmp_path / "test_migrate.db"
    create_old_schema_db(db_path)

    initialize_db(db_path)

    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=db_path)

    # Alice adds a new game (rawg_id not in old data)
    add_game(11111, "Alice's Game", db_path=db_path, user_id=alice_id)

    # Alice cannot add the same rawg_id twice
    with pytest.raises(sqlite3.IntegrityError):
        add_game(11111, "Alice's Duplicate", db_path=db_path, user_id=alice_id)


def test_migrate_idempotent(tmp_path):
    """Test 7: Running initialize_db multiple times is safe."""
    db_path = tmp_path / "test_migrate.db"
    create_old_schema_db(db_path)

    initialize_db(db_path)
    # Get initial count using direct SQL (pre-migration games have user_id=NULL)
    with get_connection(db_path) as conn:
        initial_count = len(conn.execute("SELECT * FROM games").fetchall())

    # Run again
    initialize_db(db_path)

    # Row count should be the same
    with get_connection(db_path) as conn:
        assert len(conn.execute("SELECT * FROM games").fetchall()) == initial_count

    # New constraint should still work
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=db_path)
    add_game(11111, "Test", db_path=db_path, user_id=alice_id)

    with pytest.raises(sqlite3.IntegrityError):
        add_game(11111, "Duplicate for Alice",
                 db_path=db_path, user_id=alice_id)


def test_fresh_db_initializes_correctly(tmp_path):
    """Test: Fresh database (no old schema) initializes without issues."""
    db_path = tmp_path / "test_fresh.db"

    initialize_db(db_path)

    # Users table should exist
    with get_connection(db_path) as conn:
        result = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='users'"
        ).fetchone()
        assert result is not None

        result = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='games'"
        ).fetchone()
        assert result is not None

    # Can add user and game
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=db_path)
    game_id = add_game(12345, "Elden Ring", db_path=db_path, user_id=alice_id)

    assert alice_id > 0
    assert game_id > 0


def test_migrate_multiple_games_preserved(tmp_path):
    """Test: Multiple games are all preserved during migration."""
    db_path = tmp_path / "test_migrate.db"

    create_old_schema_db(db_path)

    # Add more games
    with sqlite3.connect(db_path) as conn:
        conn.execute("""
            INSERT INTO games (rawg_id, name, status)
            VALUES (67890, 'The Witcher 3', 'Want to Play')
        """)
        conn.execute("""
            INSERT INTO games (rawg_id, name, status)
            VALUES (54321, 'Cyberpunk 2077', 'Completed')
        """)
        conn.commit()

    # Count games before migration using direct SQL (pre-migration schema has no user_id)
    with get_connection(db_path) as conn:
        initial_count = len(conn.execute("SELECT * FROM games").fetchall())
    assert initial_count == 3

    initialize_db(db_path)

    # After migration, games still have user_id=NULL, so use get_games with a user_id
    # to get empty list, then verify directly via get_connection
    alice_id = create_user("alice", "alice@example.com", "hash1", db_path=db_path)
    # Alice has no games (old games are unassigned)
    alice_games = get_games(user_id=alice_id, db_path=db_path)
    assert alice_games == []

    # Verify original games still exist via direct query
    with get_connection(db_path) as conn:
        rows = list(conn.execute("SELECT * FROM games").fetchall())
        assert len(rows) == 3

    names = {g["name"] for g in rows}
    assert names == {"Elden Ring", "The Witcher 3", "Cyberpunk 2077"}


def test_migrate_unassigned_games_preserved(tmp_path):
    """Test: Games with NULL user_id (unassigned) are preserved."""
    db_path = tmp_path / "test_migrate.db"

    create_old_schema_db(db_path)

    # Old games already have NULL user_id by default
    initialize_db(db_path)

    game = get_game_by_id(1, None, db_path=db_path)
    assert game is not None
    assert game["user_id"] is None  # Unassigned


def test_migrate_old_single_column_rawg_id_unique_index_removed(tmp_path):
    """Test: Old single-column UNIQUE index on rawg_id is removed after migration."""
    db_path = tmp_path / "test_migrate.db"
    create_old_schema_db(db_path)

    # Before migration, there should be a unique index on rawg_id only
    with get_connection(db_path) as conn:
        indexes = conn.execute("PRAGMA index_list(games)").fetchall()
        rawg_id_unique_idx = None
        for idx in indexes:
            if idx["unique"] == 1:
                info = conn.execute(
                    f"PRAGMA index_info({idx['name']})").fetchall()
                if len(info) == 1 and info[0]["name"] == "rawg_id":
                    rawg_id_unique_idx = idx["name"]
        assert rawg_id_unique_idx is not None, "Expected old schema to have unique index on rawg_id"

    initialize_db(db_path)

    # After migration, the single-column rawg_id unique index should be gone
    with get_connection(db_path) as conn:
        indexes = conn.execute("PRAGMA index_list(games)").fetchall()
        for idx in indexes:
            if idx["unique"] == 1:
                info = conn.execute(
                    f"PRAGMA index_info({idx['name']})").fetchall()
                cols = [row["name"] for row in info]
                # No unique index should have exactly just 'rawg_id'
                assert cols != [
                    "rawg_id"], f"Old unique index still exists: {idx['name']}"


def test_migrate_null_rawg_id_preserved(tmp_path):
    """Test: Legacy rows with NULL rawg_id are preserved unchanged during migration."""
    db_path = tmp_path / "test_migrate.db"

    # Create old schema DB with a NULL rawg_id row
    with sqlite3.connect(db_path) as conn:
        conn.execute("""
            CREATE TABLE users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                email TEXT UNIQUE NOT NULL,
                hashed_password TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        # Old games schema: rawg_id was UNIQUE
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
        # Insert game with NULL rawg_id using explicit NULL
        conn.execute(
            "INSERT INTO games (id, name, status) VALUES (1, 'Unknown Game', 'Playing')"
        )
        conn.commit()

    # Verify original state
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM games WHERE id = 1").fetchone()
        assert row is not None
        assert row["name"] == "Unknown Game"
        assert row["rawg_id"] is None  # Original has NULL rawg_id

    # Run migration
    initialize_db(db_path)

    # Verify preservation
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM games WHERE id = 1").fetchone()
        assert row is not None
        assert row["id"] == 1  # ID preserved
        assert row["name"] == "Unknown Game"
        assert row["rawg_id"] is None  # rawg_id still NULL
        assert row["status"] == "Playing"

    # Run initialize_db again - should be safe
    initialize_db(db_path)

    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM games WHERE id = 1").fetchone()
        assert row is not None
        assert row["id"] == 1
        assert row["rawg_id"] is None


def test_fresh_db_gets_composite_constraint(tmp_path):
    """Test: Fresh database (no old schema) gets the composite unique constraint."""
    db_path = tmp_path / "test_fresh.db"

    initialize_db(db_path)

    # Verify composite unique index exists on fresh DB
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
        assert composite_found, "Fresh DB should have composite unique index"

    # Verify the constraints work: same user can't add same rawg_id twice
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=db_path)
    add_game(12345, "Game 1", db_path=db_path, user_id=alice_id)

    with pytest.raises(sqlite3.IntegrityError):
        add_game(12345, "Game 2", db_path=db_path, user_id=alice_id)


def test_already_correct_db_not_rebuilt(tmp_path):
    """Test: Database with correct composite constraint is not rebuilt."""
    db_path = tmp_path / "test_correct.db"

    # Create DB with correct schema from the start
    initialize_db(db_path)

    # Add a game - this will be in the table
    alice_id = create_user("alice", "alice@example.com",
                           "hash1", db_path=db_path)
    game_id = add_game(12345, "Test Game", db_path=db_path, user_id=alice_id)

    # Create a secondary index on status to track table identity
    with get_connection(db_path) as conn:
        conn.execute("CREATE INDEX idx_games_status ON games(status)")

    # Get the sqlite_master entry for the index before the second init
    with get_connection(db_path) as conn:
        index_entry = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type='index' AND name='idx_games_status'"
        ).fetchone()
        original_index_sql = index_entry["sql"]

    # Run initialize_db again - should NOT rebuild the table
    # If it did rebuild, the index would be dropped
    initialize_db(db_path)

    # Verify the index still exists (proves table wasn't rebuilt)
    with get_connection(db_path) as conn:
        index_entry = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type='index' AND name='idx_games_status'"
        ).fetchone()
        assert index_entry is not None, "Index should still exist if table wasn't rebuilt"

        # Verify the row count is unchanged
        row = conn.execute("SELECT * FROM games WHERE id = 1").fetchone()
        assert row is not None
        assert row["id"] == game_id
        assert row["name"] == "Test Game"

        # Verify composite unique index still exists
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
        assert composite_found, "Composite constraint should still exist"


def test_migrate_has_no_foreign_key_violations(tmp_path):
    """Test: PRAGMA foreign_key_check returns no violations after migration."""
    db_path = tmp_path / "test_fk.db"

    # Create old schema DB (without user_id column, like the original schema)
    with sqlite3.connect(db_path) as conn:
        conn.execute("""
            CREATE TABLE users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                email TEXT UNIQUE NOT NULL,
                hashed_password TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute("""
            CREATE TABLE games (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                rawg_id INTEGER UNIQUE,
                name TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Want to Play'
            )
        """)
        conn.commit()

    # Run migration
    initialize_db(db_path)

    # Check for foreign key violations after migration
    with get_connection(db_path) as conn:
        violations = conn.execute("PRAGMA foreign_key_check").fetchall()
        assert len(
            violations) == 0, f"Foreign key violations found: {violations}"

    # Also verify FK enforcement works with newly created user_id
    alice_id = create_user("alice", "alice@test.com", "hash", db_path=db_path)
    add_game(12345, "Test Game 2", db_path=db_path, user_id=alice_id)

    with get_connection(db_path) as conn:
        # This should fail due to FK constraint
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO games (name, rawg_id, user_id) VALUES (?, ?, ?)", ("Bad FK", 999, 99999))
