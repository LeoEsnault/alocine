import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

with tempfile.TemporaryDirectory() as directory:
    with patch.dict(os.environ, {"DATABASE_PATH": os.path.join(directory, "test.db")}):
        from app.models import database
        from app.models.errors import ProfileNotFound
        from app.presenters import local


class HistoryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        db_patch = patch.object(database, "DB_PATH", Path(self.directory.name) / "test.db")
        db_patch.start()
        self.addCleanup(db_patch.stop)
        database.init_db()

    async def test_history_is_profile_scoped_and_has_one_entry_per_media(self):
        with database.db() as connection:
            profile_id = connection.execute("SELECT id FROM profiles").fetchone()[0]
            user_id = connection.execute("SELECT id FROM users").fetchone()[0]
            other_profile = connection.execute(
                "INSERT INTO profiles(user_id,name,avatar,created_at) VALUES(?,?,?,?)",
                (user_id, "Autre", 0, 0),
            ).lastrowid
            connection.executemany(
                """INSERT INTO profile_progress
                (profile_id,media_id,season,episode,position,duration,title,updated_at)
                VALUES(?,?,?,?,?,?,?,?)""",
                [
                    (profile_id, 10, 1, 1, 10, 100, "Série", 100),
                    (profile_id, 10, 1, 2, 20, 100, "Série", 100),
                    (profile_id, 20, 1, 1, 30, 100, "Film", 101),
                    (other_profile, 30, 1, 1, 40, 100, "Autre", 102),
                ],
            )
        history = await local.history(profile_id=profile_id)
        self.assertEqual([item["media_id"] for item in history["items"]], [20, 10])
        self.assertEqual(history["items"][1]["episode"], 2)
        media = await local.media_progress(10, profile_id=profile_id)
        self.assertEqual(media["item"]["episode"], 2)
        self.assertEqual([item["media_id"] for item in (await local.history(profile_id=other_profile))["items"]], [30])

    async def test_invalid_profile_is_reported(self):
        with self.assertRaises(ProfileNotFound) as error:
            await local.history(profile_id=999)
        self.assertEqual(str(error.exception), "Profil introuvable")
