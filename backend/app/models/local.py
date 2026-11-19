import time
from typing import Any

from .database import LOCAL_USER_EMAIL, db
from .errors import ProfileLimitReached, ProfileNotFound
from .schemas import ProfileRequest, ProgressRequest, SeriesSettingRequest


async def profiles() -> dict[str, Any]:
    with db() as connection:
        rows = connection.execute("SELECT id,name,avatar,language,auto_next_seconds FROM profiles ORDER BY id").fetchall()
    return {"items": [dict(row) for row in rows]}

async def create_profile(body: ProfileRequest) -> dict[str, Any]:
    with db() as connection:
        count = connection.execute("SELECT COUNT(*) FROM profiles").fetchone()[0]
        if count >= 5:
            raise ProfileLimitReached("Vous pouvez créer au maximum 5 profils")
        local_user_id = connection.execute(
            "SELECT id FROM users WHERE email=?", (LOCAL_USER_EMAIL,)
        ).fetchone()["id"]
        cursor = connection.execute("INSERT INTO profiles(user_id,name,avatar,language,auto_next_seconds,created_at) VALUES(?,?,?,?,?,?)", (local_user_id, body.name.strip(), body.avatar, body.language, body.auto_next_seconds, int(time.time())))
        profile_id = int(cursor.lastrowid)
    return {"profile": {"id": profile_id, "name": body.name.strip(), "avatar": body.avatar, "language": body.language, "auto_next_seconds": body.auto_next_seconds}}

async def update_profile(profile_id: int, body: ProfileRequest) -> dict[str, Any]:
    with db() as connection:
        cursor = connection.execute("UPDATE profiles SET name=?,avatar=?,language=?,auto_next_seconds=? WHERE id=?", (body.name.strip(), body.avatar, body.language, body.auto_next_seconds, profile_id))
        if not cursor.rowcount:
            raise ProfileNotFound("Profil introuvable")
    return {"profile": {"id": profile_id, "name": body.name.strip(), "avatar": body.avatar, "language": body.language, "auto_next_seconds": body.auto_next_seconds}}

async def save_progress(body: ProgressRequest) -> dict[str, str]:
    with db() as connection:
        profile = connection.execute("SELECT 1 FROM profiles WHERE id=?", (body.profile_id,)).fetchone()
        if not profile:
            raise ProfileNotFound("Profil introuvable")
        connection.execute("""INSERT INTO profile_progress(profile_id,media_id,season,episode,position,duration,title,episode_title,poster,updated_at,completed,skipped_auto)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(profile_id,media_id,season,episode) DO UPDATE SET
            position=excluded.position,duration=excluded.duration,title=excluded.title,episode_title=excluded.episode_title,poster=excluded.poster,updated_at=excluded.updated_at,
            completed=MAX(profile_progress.completed,excluded.completed),skipped_auto=MAX(profile_progress.skipped_auto,excluded.skipped_auto)""",
            (body.profile_id, body.media_id, body.season, body.episode, body.position, body.duration, body.title, body.episode_title, body.poster, int(time.time()), int(body.completed), int(body.skipped_auto)))
    return {"status": "saved"}

async def get_series_setting(media_id: int, profile_id: int) -> dict[str, Any]:
    with db() as connection:
        profile = connection.execute("SELECT 1 FROM profiles WHERE id=?", (profile_id,)).fetchone()
        if not profile:
            raise ProfileNotFound("Profil introuvable")
        row = connection.execute("SELECT trigger_seconds FROM series_settings WHERE profile_id=? AND media_id=?", (profile_id, media_id)).fetchone()
        profile_row = connection.execute("SELECT auto_next_seconds FROM profiles WHERE id=?", (profile_id,)).fetchone()
    return {"trigger_seconds": int(row["trigger_seconds"]) if row else int(profile_row["auto_next_seconds"]), "is_override": bool(row)}

async def save_series_setting(media_id: int, body: SeriesSettingRequest) -> dict[str, int]:
    with db() as connection:
        profile = connection.execute("SELECT 1 FROM profiles WHERE id=?", (body.profile_id,)).fetchone()
        if not profile:
            raise ProfileNotFound("Profil introuvable")
        connection.execute("""INSERT INTO series_settings(profile_id,media_id,trigger_seconds,updated_at) VALUES(?,?,?,?)
            ON CONFLICT(profile_id,media_id) DO UPDATE SET trigger_seconds=excluded.trigger_seconds,updated_at=excluded.updated_at""",
            (body.profile_id, media_id, body.trigger_seconds, int(time.time())))
    return {"trigger_seconds": body.trigger_seconds}

async def history(profile_id: int) -> dict[str, Any]:
    with db() as connection:
        profile = connection.execute("SELECT 1 FROM profiles WHERE id=?", (profile_id,)).fetchone()
        if not profile:
            raise ProfileNotFound("Profil introuvable")
        rows = connection.execute("""SELECT p.* FROM profile_progress p
            WHERE p.profile_id=? AND p.rowid=(
                SELECT latest.rowid FROM profile_progress latest
                WHERE latest.profile_id=p.profile_id AND latest.media_id=p.media_id
                ORDER BY latest.updated_at DESC, latest.rowid DESC LIMIT 1
            )
            ORDER BY p.updated_at DESC, p.rowid DESC LIMIT 100""", (profile_id,)).fetchall()
    return {"items": [dict(row) for row in rows]}

async def media_progress(media_id: int, profile_id: int) -> dict[str, Any]:
    with db() as connection:
        profile = connection.execute("SELECT 1 FROM profiles WHERE id=?", (profile_id,)).fetchone()
        if not profile:
            raise ProfileNotFound("Profil introuvable")
        row = connection.execute("SELECT * FROM profile_progress WHERE profile_id=? AND media_id=? ORDER BY updated_at DESC, rowid DESC LIMIT 1", (profile_id, media_id)).fetchone()
    return {"item": dict(row) if row else None}

async def episode_progress(media_id: int, profile_id: int, season: int) -> dict[str, Any]:
    with db() as connection:
        profile = connection.execute("SELECT 1 FROM profiles WHERE id=?", (profile_id,)).fetchone()
        if not profile:
            raise ProfileNotFound("Profil introuvable")
        rows = connection.execute("SELECT episode,position,duration,completed,skipped_auto,updated_at FROM profile_progress WHERE profile_id=? AND media_id=? AND season=? ORDER BY episode", (profile_id, media_id, season)).fetchall()
    return {"items": [dict(row) for row in rows]}
