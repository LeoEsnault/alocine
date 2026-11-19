import os
import sqlite3
import time
from pathlib import Path

DB_PATH = Path(os.getenv("DATABASE_PATH", Path(__file__).resolve().parents[2] / "alocine.db"))
LOCAL_USER_EMAIL = "local@alocine"
LOCAL_USER_NAME = "Utilisateur local"


def db() -> sqlite3.Connection:
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_db() -> None:
    with db() as connection:
        connection.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            created_at INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS progress (
            user_id INTEGER NOT NULL,
            media_id INTEGER NOT NULL,
            season INTEGER NOT NULL,
            episode INTEGER NOT NULL,
            position REAL NOT NULL DEFAULT 0,
            duration REAL NOT NULL DEFAULT 0,
            title TEXT NOT NULL DEFAULT '',
            episode_title TEXT NOT NULL DEFAULT '',
            poster TEXT NOT NULL DEFAULT '',
            updated_at INTEGER NOT NULL,
            PRIMARY KEY (user_id, media_id, season, episode),
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS profiles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            avatar INTEGER NOT NULL DEFAULT 0,
            created_at INTEGER NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS profile_progress (
            profile_id INTEGER NOT NULL,
            media_id INTEGER NOT NULL,
            season INTEGER NOT NULL,
            episode INTEGER NOT NULL,
            position REAL NOT NULL DEFAULT 0,
            duration REAL NOT NULL DEFAULT 0,
            title TEXT NOT NULL DEFAULT '',
            episode_title TEXT NOT NULL DEFAULT '',
            poster TEXT NOT NULL DEFAULT '',
            updated_at INTEGER NOT NULL,
            PRIMARY KEY (profile_id, media_id, season, episode),
            FOREIGN KEY (profile_id) REFERENCES profiles(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS series_settings (
            profile_id INTEGER NOT NULL,
            media_id INTEGER NOT NULL,
            trigger_seconds INTEGER NOT NULL DEFAULT 10,
            updated_at INTEGER NOT NULL,
            PRIMARY KEY (profile_id, media_id),
            FOREIGN KEY (profile_id) REFERENCES profiles(id) ON DELETE CASCADE
        );
        """)
        columns = {row[1] for row in connection.execute("PRAGMA table_info(profiles)").fetchall()}
        if "language" not in columns:
            connection.execute("ALTER TABLE profiles ADD COLUMN language TEXT NOT NULL DEFAULT 'fr'")
        if "auto_next_seconds" not in columns:
            connection.execute("ALTER TABLE profiles ADD COLUMN auto_next_seconds INTEGER NOT NULL DEFAULT 10")
        progress_columns = {row[1] for row in connection.execute("PRAGMA table_info(profile_progress)").fetchall()}
        if "completed" not in progress_columns:
            connection.execute("ALTER TABLE profile_progress ADD COLUMN completed INTEGER NOT NULL DEFAULT 0")
        if "skipped_auto" not in progress_columns:
            connection.execute("ALTER TABLE profile_progress ADD COLUMN skipped_auto INTEGER NOT NULL DEFAULT 0")
        local_user = connection.execute(
            "SELECT id FROM users WHERE email=?", (LOCAL_USER_EMAIL,)
        ).fetchone()
        if local_user:
            local_user_id = int(local_user["id"])
        else:
            cursor = connection.execute(
                "INSERT INTO users(email,name,password_hash,created_at) VALUES(?,?,?,?)",
                (LOCAL_USER_EMAIL, LOCAL_USER_NAME, "local-only", int(time.time())),
            )
            local_user_id = int(cursor.lastrowid)
        has_local_profile = connection.execute(
            "SELECT 1 FROM profiles WHERE user_id=?", (local_user_id,)
        ).fetchone()
        if not has_local_profile:
            connection.execute(
                "INSERT INTO profiles(user_id,name,avatar,created_at) VALUES(?,?,?,?)",
                (local_user_id, LOCAL_USER_NAME, 0, int(time.time())),
            )
