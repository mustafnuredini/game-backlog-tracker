import os
import sqlite3
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

DB_PATH = Path(__file__).resolve().parent / "games.db"


def get_connection(db_path=DB_PATH):
    database_url = os.getenv("DATABASE_URL")

    if database_url and db_path == DB_PATH:
        return psycopg.connect(
            database_url,
            row_factory=dict_row,
        )

    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def execute_query(connection, query, params=()):
    if isinstance(connection, psycopg.Connection):
        query = query.replace("?", "%s")

    return connection.execute(query, params)


def _get_games_columns(connection):
    """Get the list of columns in the games table."""
    rows = connection.execute("PRAGMA table_info(games)").fetchall()
    return [row["name"] for row in rows]


def _has_single_rawg_id_unique_index(connection):
    """Check if there's a unique index on just rawg_id (old schema)."""
    indexes = connection.execute("PRAGMA index_list(games)").fetchall()
    for idx in indexes:
        if idx["unique"] == 1:
            idx_name = idx["name"]
            info = connection.execute(
                f"PRAGMA index_info({idx_name})").fetchall()
            if len(info) == 1 and info[0]["name"] == "rawg_id":
                return True, idx_name
    return False, None


def _has_composite_rawg_user_unique_index(connection):
    """Check if there's a unique index on exactly (rawg_id, user_id)."""
    indexes = connection.execute("PRAGMA index_list(games)").fetchall()
    for idx in indexes:
        if idx["unique"] == 1:
            info = connection.execute(
                f"PRAGMA index_info({idx['name']})").fetchall()
            cols = [row["name"] for row in info]
            if set(cols) == {"rawg_id", "user_id"}:
                return True
    return False


def _migrate_games_table_sqlite(connection):
    """Migrate games table from old schema to new schema with composite unique key."""
    columns = _get_games_columns(connection)

    new_schema = """
        CREATE TABLE games_new (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            rawg_id INTEGER,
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
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            user_id INTEGER REFERENCES users(id),
            UNIQUE(rawg_id, user_id)
        )
    """

    connection.execute(new_schema)

    # Copy data with explicit column list
    cols_list = ", ".join(columns)
    insert_sql = f"INSERT INTO games_new ({cols_list}) SELECT {cols_list} FROM games"
    connection.execute(insert_sql)

    # Drop old table and rename new one
    connection.execute("DROP TABLE games")
    connection.execute("ALTER TABLE games_new RENAME TO games")


def _get_pg_unique_constraints_on_games(connection):
    """Get all unique constraints on games table with their columns.
    Returns dict: {constraint_name: set(column_names)}
    """
    from psycopg import sql

    result = connection.execute("""
        SELECT
            c.conname as constraint_name,
            array_agg(a.attname ORDER BY a.attnum) as columns
        FROM pg_constraint c
        JOIN pg_class cl ON cl.oid = c.conrelid
        JOIN pg_namespace ns ON ns.oid = cl.relnamespace
        JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = ANY(c.conkey)
        WHERE cl.relname = %s
          AND ns.nspname = current_schema()
          AND c.contype = 'u'
        GROUP BY c.conname
    """, ("games",)).fetchall()

    return {r["constraint_name"]: set(r["columns"]) for r in result}


def initialize_db(db_path=DB_PATH):
    with get_connection(db_path) as connection:

        if isinstance(connection, psycopg.Connection):
            # Check for PostgreSQL connection - handle migration if needed
            # First ensure users table exists
            connection.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id SERIAL PRIMARY KEY,
                    username TEXT UNIQUE NOT NULL,
                    email TEXT UNIQUE NOT NULL,
                    hashed_password TEXT NOT NULL,
                    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)

            from psycopg import sql

            # Check if games table exists using pg_class + pg_namespace for proper schema scoping
            games_exists = connection.execute("""
                SELECT EXISTS (
                    SELECT 1 FROM pg_class c
                    JOIN pg_namespace n ON n.oid = c.relnamespace
                    WHERE c.relname = %s AND c.relkind = 'r' AND n.nspname = current_schema()
                ) as exists_result
            """, ("games",)).fetchone()["exists_result"]

            if games_exists:
                # Get current state of unique constraints on games
                constraints = _get_pg_unique_constraints_on_games(connection)

                # Drop old rawg_id-only unique constraints
                for constraint_name, cols in constraints.items():
                    if cols == {"rawg_id"}:
                        connection.execute(
                            sql.SQL("ALTER TABLE games DROP CONSTRAINT {}").format(
                                sql.Identifier(constraint_name)
                            )
                        )

                # Add missing columns to existing table
                connection.execute("""
                    ALTER TABLE games
                    ADD COLUMN IF NOT EXISTS image_url TEXT
                """)

                connection.execute("""
                    ALTER TABLE games
                    ADD COLUMN IF NOT EXISTS user_id INTEGER REFERENCES users(id)
                """)

                # Refresh constraint state after modifications
                constraints = _get_pg_unique_constraints_on_games(connection)

                # Check if composite unique constraint already exists (by columns, not name)
                has_composite = any(cols == {"rawg_id", "user_id"}
                                    for cols in constraints.values())

                if not has_composite:
                    connection.execute("""
                        ALTER TABLE games ADD CONSTRAINT games_rawg_id_user_id_key
                        UNIQUE (rawg_id, user_id)
                    """)
            else:
                # Create games table with new schema (rawg_id nullable to allow NULL user_id semantics)
                connection.execute("""
                    CREATE TABLE IF NOT EXISTS games (
                        id SERIAL PRIMARY KEY,
                        rawg_id INTEGER,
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
                        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        user_id INTEGER REFERENCES users(id),
                        UNIQUE(rawg_id, user_id)
                    )
                """)

        else:
            # SQLite path
            # Create users table if not exists
            connection.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    email TEXT UNIQUE NOT NULL,
                    hashed_password TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Check if games table exists
            games_exists = connection.execute("""
                SELECT EXISTS (
                    SELECT 1 FROM sqlite_master WHERE type='table' AND name='games'
                )
            """).fetchone()[0]

            if games_exists:
                # Check for old single-column unique on rawg_id
                has_old_unique, old_unique_idx = _has_single_rawg_id_unique_index(
                    connection)
                # Check for composite unique index
                has_composite = _has_composite_rawg_user_unique_index(
                    connection)

                # Rebuild if old schema exists OR composite is missing
                if has_old_unique or not has_composite:
                    # Disable foreign keys during migration
                    old_fk_setting = connection.execute(
                        "PRAGMA foreign_keys").fetchone()[0]
                    connection.execute("PRAGMA foreign_keys = OFF")

                    try:
                        _migrate_games_table_sqlite(connection)
                    finally:
                        # Restore foreign keys setting
                        connection.execute(
                            f"PRAGMA foreign_keys = {'ON' if old_fk_setting else 'OFF'}")

                # Add missing columns to existing table
                columns = _get_games_columns(connection)

                if "image_url" not in columns:
                    connection.execute(
                        "ALTER TABLE games ADD COLUMN image_url TEXT"
                    )

                if "user_id" not in columns:
                    connection.execute(
                        "ALTER TABLE games ADD COLUMN user_id INTEGER REFERENCES users(id)"
                    )
            else:
                # Create games table with new schema
                connection.execute("""
                    CREATE TABLE IF NOT EXISTS games (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        rawg_id INTEGER,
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
                        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        user_id INTEGER REFERENCES users(id),
                        UNIQUE(rawg_id, user_id)
                    )
                """)


def create_user(username, email, hashed_password, db_path=DB_PATH):
    with get_connection(db_path) as connection:
        cursor = execute_query(
            connection,
            """
            INSERT INTO users (username, email, hashed_password)
            VALUES (?, ?, ?)
            RETURNING id
            """,
            (username, email, hashed_password),
        )
        return cursor.fetchone()["id"]


def get_user_by_email(email, db_path=DB_PATH):
    with get_connection(db_path) as connection:
        row = execute_query(
            connection,
            "SELECT * FROM users WHERE email = ?",
            (email,),
        ).fetchone()
        return dict(row) if row else None


def get_user_by_id(user_id, db_path=DB_PATH):
    with get_connection(db_path) as connection:
        row = execute_query(
            connection,
            "SELECT * FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        return dict(row) if row else None


def add_game(
    rawg_id,
    name,
    released=None,
    rating=None,
    image_url=None,
    db_path=DB_PATH,
    *,
    user_id=None
):
    with get_connection(db_path) as connection:
        cursor = execute_query(
            connection,
            """
            INSERT INTO games (
                rawg_id, name, released, rating, image_url, user_id
            )
            VALUES (?, ?, ?, ?, ?, ?)
            RETURNING id
            """,
            (rawg_id, name, released, rating, image_url, user_id),
        )

        return cursor.fetchone()["id"]


def get_games(user_id=None, db_path=DB_PATH):
    with get_connection(db_path) as connection:
        if user_id is not None:
            rows = execute_query(
                connection,
                """
                SELECT
                    id,
                    rawg_id,
                    name,
                    released,
                    rating,
                    image_url,
                    status,
                    notes,
                    user_id
                FROM games
                WHERE user_id = ?
                ORDER BY LOWER(name)
                """,
                (user_id,),
            ).fetchall()
        else:
            rows = execute_query(
                connection,
                """
                SELECT
                    id,
                    rawg_id,
                    name,
                    released,
                    rating,
                    image_url,
                    status,
                    notes,
                    user_id
                FROM games
                ORDER BY LOWER(name)
                """,
            ).fetchall()

        return [dict(row) for row in rows]


def get_game_by_rawg_id(rawg_id, user_id, db_path=DB_PATH):
    with get_connection(db_path) as connection:
        if user_id is None:
            row = execute_query(
                connection,
                "SELECT * FROM games WHERE rawg_id = ? AND user_id IS NULL",
                (rawg_id,),
            ).fetchone()
        else:
            row = execute_query(
                connection,
                "SELECT * FROM games WHERE rawg_id = ? AND user_id = ?",
                (rawg_id, user_id),
            ).fetchone()

        return dict(row) if row else None


def get_game_by_id(game_id, user_id, db_path=DB_PATH):
    with get_connection(db_path) as connection:
        if user_id is None:
            row = execute_query(
                connection,
                "SELECT * FROM games WHERE id = ? AND user_id IS NULL",
                (game_id,),
            ).fetchone()
        else:
            row = execute_query(
                connection,
                "SELECT * FROM games WHERE id = ? AND user_id = ?",
                (game_id, user_id),
            ).fetchone()

        return dict(row) if row else None


def get_game_stats(user_id, db_path=DB_PATH):
    with get_connection(db_path) as connection:

        total_games = connection.execute(
            "SELECT COUNT(*) AS total_games FROM games WHERE user_id = ?",
            (user_id,),
        ).fetchone()["total_games"]

        average_rating = connection.execute(
            "SELECT AVG(rating) AS average_rating FROM games WHERE user_id = ?",
            (user_id,),
        ).fetchone()["average_rating"]

        games_with_release_date = connection.execute("""
            SELECT COUNT(*) AS games_with_release_date
            FROM games
            WHERE user_id = ?
              AND released IS NOT NULL
              AND released != ''
        """, (user_id,)).fetchone()["games_with_release_date"]

        games_without_release_date = connection.execute("""
            SELECT COUNT(*) AS games_without_release_date
            FROM games
            WHERE user_id = ?
              AND (released IS NULL OR released = '')
        """, (user_id,)).fetchone()["games_without_release_date"]

        status_counts = connection.execute("""
            SELECT status, COUNT(*) AS count
            FROM games
            WHERE user_id = ?
            GROUP BY status
        """, (user_id,)).fetchall()

        release_counts = connection.execute("""
            SELECT
                SUBSTR(released, 1, 4) AS year,
                COUNT(*) AS count
            FROM games
            WHERE user_id = ?
              AND released IS NOT NULL
              AND released != ''
            GROUP BY year
            ORDER BY year
        """, (user_id,)).fetchall()

        return {
            "total_games": total_games,
            "average_rating": (
                round(average_rating, 2)
                if average_rating is not None
                else None
            ),
            "games_by_status": {
                row["status"]: row["count"]
                for row in status_counts
            },
            "release_counts": {
                row["year"]: row["count"]
                for row in release_counts
            },
            "games_with_release_date": games_with_release_date,
            "games_without_release_date": games_without_release_date,
        }


def update_game_status(game_id, status, user_id, db_path=DB_PATH):
    valid_statuses = {
        "Want to Play",
        "Playing",
        "Completed",
        "Dropped",
    }

    if status not in valid_statuses:
        raise ValueError("Invalid game status")

    with get_connection(db_path) as connection:
        cursor = execute_query(
            connection,
            """
            UPDATE games
            SET status = ?
            WHERE id = ? AND user_id = ?
            """,
            (status, game_id, user_id),
        )

        return cursor.rowcount > 0


def update_game_notes(game_id, notes, user_id, db_path=DB_PATH):
    with get_connection(db_path) as connection:
        cursor = execute_query(
            connection,
            """
            UPDATE games
            SET notes = ?
            WHERE id = ? AND user_id = ?
            """,
            (notes, game_id, user_id),
        )

        return cursor.rowcount > 0


def update_game_details(game_id, updates, user_id, db_path=DB_PATH):
    if not updates:
        return False

    allowed_fields = {
        "name",
        "released",
        "rating",
        "image_url",
        "status",
        "notes",
    }

    if "status" in updates:
        valid_statuses = {
            "Want to Play",
            "Playing",
            "Completed",
            "Dropped",
        }

        if updates["status"] not in valid_statuses:
            raise ValueError("Invalid game status")

    if not set(updates).issubset(allowed_fields):
        raise ValueError("Invalid field in updates")

    fields = ", ".join(
        f"{field} = ?" for field in updates
    )

    values = list(updates.values())
    values.append(game_id)
    values.append(user_id)

    with get_connection(db_path) as connection:
        cursor = execute_query(
            connection,
            f"""
            UPDATE games
            SET {fields}
            WHERE id = ? AND user_id = ?
            """,
            values,
        )

        return cursor.rowcount > 0


def delete_game(game_id, user_id, db_path=DB_PATH):
    with get_connection(db_path) as connection:
        cursor = execute_query(
            connection,
            "DELETE FROM games WHERE id = ? AND user_id = ?",
            (game_id, user_id),
        )

        return cursor.rowcount > 0
