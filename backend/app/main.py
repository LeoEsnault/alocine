import asyncio
import ipaddress
import os
import random
import re
import sqlite3
import time
from pathlib import Path
from typing import Any, Literal
from urllib.parse import quote, urlsplit

import httpx
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

PURSTREAM_STATUS_URL = "https://purstream.wiki/api/server-status"
TIMEOUT_SECONDS = float(os.getenv("UPSTREAM_TIMEOUT", "20"))
DB_PATH = Path(os.getenv("DATABASE_PATH", Path(__file__).resolve().parent.parent / "alocine.db"))
LOCAL_USER_EMAIL = "local@alocine"
LOCAL_USER_NAME = "Utilisateur local"
purstream_api_url: str | None = None
purstream_url_lock = asyncio.Lock()

app = FastAPI(title="Alocine API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:9000", "http://127.0.0.1:9000"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)


class ProgressRequest(BaseModel):
    profile_id: int
    media_id: int
    season: int = Field(default=1, ge=1)
    episode: int = Field(default=1, ge=1)
    position: float = Field(default=0, ge=0)
    duration: float = Field(default=0, ge=0)
    title: str = Field(default="", max_length=250)
    episode_title: str = Field(default="", max_length=250)
    poster: str = Field(default="", max_length=2000)
    completed: bool = False
    skipped_auto: bool = False


class ProfileRequest(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    avatar: int = Field(default=0, ge=0, le=5)
    language: Literal["fr", "vo"] = "fr"
    auto_next_seconds: int = Field(default=10, ge=0, le=900)


class SeriesSettingRequest(BaseModel):
    profile_id: int
    trigger_seconds: int = Field(default=10, ge=0, le=900)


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


init_db()


async def resolve_purstream_api_url(*, refresh: bool = False) -> str:
    global purstream_api_url
    async with purstream_url_lock:
        if purstream_api_url is not None and not refresh:
            return purstream_api_url
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
                response = await client.get(PURSTREAM_STATUS_URL)
                response.raise_for_status()
                payload = response.json()
            servers = payload.get("servers") if isinstance(payload, dict) else None
            if not isinstance(servers, list):
                raise ValueError("Liste des serveurs absente")
            server = next(
                (item for item in servers if isinstance(item, dict) and item.get("id") == "main"),
                None,
            )
            url = server.get("url") if server else None
            if not isinstance(url, str):
                raise ValueError("Adresse principale absente")
            parsed = urlsplit(url)
            host = parsed.hostname
            if (
                parsed.scheme != "https"
                or not host
                or parsed.username is not None
                or parsed.password is not None
                or parsed.port is not None
                or parsed.path not in ("", "/")
                or parsed.query
                or parsed.fragment
                or len(host) > 253
                or "." not in host
                or any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label) for label in host.split("."))
            ):
                raise ValueError("Adresse principale invalide")
            try:
                ipaddress.ip_address(host)
            except ValueError:
                pass
            else:
                raise ValueError("Adresse principale invalide")
            purstream_api_url = f"https://api.{host}/api/v1"
            return purstream_api_url
        except (httpx.HTTPError, ValueError) as exc:
            raise HTTPException(
                status_code=502, detail="Impossible de récupérer l'adresse Purstream depuis le wiki"
            ) from exc


async def fetch_catalog(
    media_type: Literal["tv", "movie"],
    *,
    search: str = "",
    sort_by: str = "best-rated",
    per_page: int = 40,
    page: int = 1,
    category_ids: list[int] | None = None,
) -> list[dict[str, Any]]:
    params = {
        "search": search,
        "page": page,
        "sortBy": sort_by,
        "types": media_type,
        "categoriesIds": "*" if not category_ids else category_ids[0],
        "franchisesIds": "*",
        "displayMode": "large",
        "perPage": per_page,
    }
    if category_ids and len(category_ids) > 1:
        params.pop("categoriesIds", None)
        params["categoriesIds[]"] = category_ids
    base_url = await resolve_purstream_api_url()
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
            response = await client.get(f"{base_url}/catalog/movies", params=params)
            response.raise_for_status()
            payload = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="Le catalogue Purstream est indisponible") from exc

    items = payload.get("data", {}).get("items", {}).get("data", [])
    return [{**item, "type": media_type} for item in items if isinstance(item, dict)]


async def fetch_media(path: str) -> dict[str, Any]:
    base_url = await resolve_purstream_api_url()
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
            response = await client.get(f"{base_url}{path}")
            response.raise_for_status()
            return response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="Le média Purstream est indisponible") from exc


@app.get("/api/profiles")
async def profiles() -> dict[str, Any]:
    with db() as connection:
        rows = connection.execute("SELECT id,name,avatar,language,auto_next_seconds FROM profiles ORDER BY id").fetchall()
    return {"items": [dict(row) for row in rows]}


@app.post("/api/profiles")
async def create_profile(body: ProfileRequest) -> dict[str, Any]:
    with db() as connection:
        count = connection.execute("SELECT COUNT(*) FROM profiles").fetchone()[0]
        if count >= 5:
            raise HTTPException(status_code=409, detail="Vous pouvez créer au maximum 5 profils")
        local_user_id = connection.execute(
            "SELECT id FROM users WHERE email=?", (LOCAL_USER_EMAIL,)
        ).fetchone()["id"]
        cursor = connection.execute("INSERT INTO profiles(user_id,name,avatar,language,auto_next_seconds,created_at) VALUES(?,?,?,?,?,?)", (local_user_id, body.name.strip(), body.avatar, body.language, body.auto_next_seconds, int(time.time())))
        profile_id = int(cursor.lastrowid)
    return {"profile": {"id": profile_id, "name": body.name.strip(), "avatar": body.avatar, "language": body.language, "auto_next_seconds": body.auto_next_seconds}}


@app.put("/api/profiles/{profile_id}")
async def update_profile(profile_id: int, body: ProfileRequest) -> dict[str, Any]:
    with db() as connection:
        cursor = connection.execute("UPDATE profiles SET name=?,avatar=?,language=?,auto_next_seconds=? WHERE id=?", (body.name.strip(), body.avatar, body.language, body.auto_next_seconds, profile_id))
        if not cursor.rowcount:
            raise HTTPException(status_code=404, detail="Profil introuvable")
    return {"profile": {"id": profile_id, "name": body.name.strip(), "avatar": body.avatar, "language": body.language, "auto_next_seconds": body.auto_next_seconds}}


@app.put("/api/progress")
async def save_progress(body: ProgressRequest) -> dict[str, str]:
    with db() as connection:
        profile = connection.execute("SELECT 1 FROM profiles WHERE id=?", (body.profile_id,)).fetchone()
        if not profile:
            raise HTTPException(status_code=404, detail="Profil introuvable")
        connection.execute("""INSERT INTO profile_progress(profile_id,media_id,season,episode,position,duration,title,episode_title,poster,updated_at,completed,skipped_auto)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(profile_id,media_id,season,episode) DO UPDATE SET
            position=excluded.position,duration=excluded.duration,title=excluded.title,episode_title=excluded.episode_title,poster=excluded.poster,updated_at=excluded.updated_at,
            completed=MAX(profile_progress.completed,excluded.completed),skipped_auto=MAX(profile_progress.skipped_auto,excluded.skipped_auto)""",
            (body.profile_id, body.media_id, body.season, body.episode, body.position, body.duration, body.title, body.episode_title, body.poster, int(time.time()), int(body.completed), int(body.skipped_auto)))
    return {"status": "saved"}


@app.get("/api/series-settings/{media_id}")
async def get_series_setting(media_id: int, profile_id: int = Query(...)) -> dict[str, Any]:
    with db() as connection:
        profile = connection.execute("SELECT 1 FROM profiles WHERE id=?", (profile_id,)).fetchone()
        if not profile:
            raise HTTPException(status_code=404, detail="Profil introuvable")
        row = connection.execute("SELECT trigger_seconds FROM series_settings WHERE profile_id=? AND media_id=?", (profile_id, media_id)).fetchone()
        profile_row = connection.execute("SELECT auto_next_seconds FROM profiles WHERE id=?", (profile_id,)).fetchone()
    return {"trigger_seconds": int(row["trigger_seconds"]) if row else int(profile_row["auto_next_seconds"]), "is_override": bool(row)}


@app.put("/api/series-settings/{media_id}")
async def save_series_setting(media_id: int, body: SeriesSettingRequest) -> dict[str, int]:
    with db() as connection:
        profile = connection.execute("SELECT 1 FROM profiles WHERE id=?", (body.profile_id,)).fetchone()
        if not profile:
            raise HTTPException(status_code=404, detail="Profil introuvable")
        connection.execute("""INSERT INTO series_settings(profile_id,media_id,trigger_seconds,updated_at) VALUES(?,?,?,?)
            ON CONFLICT(profile_id,media_id) DO UPDATE SET trigger_seconds=excluded.trigger_seconds,updated_at=excluded.updated_at""",
            (body.profile_id, media_id, body.trigger_seconds, int(time.time())))
    return {"trigger_seconds": body.trigger_seconds}


@app.get("/api/progress")
async def history(profile_id: int = Query(...)) -> dict[str, Any]:
    with db() as connection:
        profile = connection.execute("SELECT 1 FROM profiles WHERE id=?", (profile_id,)).fetchone()
        if not profile:
            raise HTTPException(status_code=404, detail="Profil introuvable")
        rows = connection.execute("""SELECT p.* FROM profile_progress p
            WHERE p.profile_id=? AND p.rowid=(
                SELECT latest.rowid FROM profile_progress latest
                WHERE latest.profile_id=p.profile_id AND latest.media_id=p.media_id
                ORDER BY latest.updated_at DESC, latest.rowid DESC LIMIT 1
            )
            ORDER BY p.updated_at DESC, p.rowid DESC LIMIT 100""", (profile_id,)).fetchall()
    return {"items": [dict(row) for row in rows]}


@app.get("/api/progress/media/{media_id}")
async def media_progress(media_id: int, profile_id: int = Query(...)) -> dict[str, Any]:
    with db() as connection:
        profile = connection.execute("SELECT 1 FROM profiles WHERE id=?", (profile_id,)).fetchone()
        if not profile:
            raise HTTPException(status_code=404, detail="Profil introuvable")
        row = connection.execute("SELECT * FROM profile_progress WHERE profile_id=? AND media_id=? ORDER BY updated_at DESC, rowid DESC LIMIT 1", (profile_id, media_id)).fetchone()
    return {"item": dict(row) if row else None}


@app.get("/api/progress/media/{media_id}/episodes")
async def episode_progress(media_id: int, profile_id: int = Query(...), season: int = Query(1, ge=1)) -> dict[str, Any]:
    with db() as connection:
        profile = connection.execute("SELECT 1 FROM profiles WHERE id=?", (profile_id,)).fetchone()
        if not profile:
            raise HTTPException(status_code=404, detail="Profil introuvable")
        rows = connection.execute("SELECT episode,position,duration,completed,skipped_auto,updated_at FROM profile_progress WHERE profile_id=? AND media_id=? AND season=? ORDER BY episode", (profile_id, media_id, season)).fetchall()
    return {"items": [dict(row) for row in rows]}


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/home")
async def home() -> dict[str, Any]:
    await resolve_purstream_api_url(refresh=True)
    featured_series = await fetch_catalog("tv", sort_by="newest", per_page=20)
    featured_movies = await fetch_catalog("movie", sort_by="newest", per_page=20)
    series = await fetch_catalog("tv", per_page=200)
    movies = await fetch_catalog("movie", per_page=200)
    featured = featured_series + featured_movies
    return {
        "hero": random.choice(featured) if featured else None,
        "featuredSeries": featured_series,
        "featuredMovies": featured_movies,
        "series": series,
        "movies": movies,
    }


@app.get("/api/catalog")
async def catalog(
    media_type: Literal["tv", "movie"] = Query("tv", alias="type"),
    search: str = Query("", max_length=100),
    sort_by: Literal["newest", "best-rated"] = Query("best-rated", alias="sortBy"),
    page: int = Query(1, ge=1),
    per_page: int = Query(40, alias="perPage", ge=1, le=200),
    categories: str = Query("", max_length=300),
) -> dict[str, Any]:
    category_ids = [int(value) for value in categories.split(",") if value.strip().isdigit()]
    items = await fetch_catalog(
        media_type,
        search=search.strip(),
        sort_by=sort_by,
        page=page,
        per_page=per_page,
        category_ids=category_ids,
    )
    return {"items": items, "page": page, "type": media_type}


@app.get("/api/categories")
async def categories() -> dict[str, Any]:
    base_url = await resolve_purstream_api_url()
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
            response = await client.get(f"{base_url}/catalog/categories")
            response.raise_for_status()
            payload = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="Les catégories Purstream sont indisponibles") from exc
    data = payload.get("data", payload) if isinstance(payload, dict) else payload
    if isinstance(data, dict):
        items = data.get("items", data.get("data", data.get("categories", [])))
    else:
        items = data
    if isinstance(items, dict):
        items = list(items.values())
    return {"items": items if isinstance(items, list) else []}


@app.get("/api/search")
async def search(q: str = Query(..., min_length=2, max_length=100)) -> dict[str, Any]:
    query = q.strip()
    base_url = await resolve_purstream_api_url()
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
            response = await client.get(
                f"{base_url}/search-bar/search/{quote(query, safe='')}"
            )
            response.raise_for_status()
            payload = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="La recherche Purstream est indisponible") from exc
    needle = query.casefold()
    raw_items = (
        payload.get("data", {})
        .get("items", {})
        .get("movies", {})
        .get("items", [])
    )
    items = []
    for item in raw_items:
        if not isinstance(item, dict):
            continue
        release_date = str(item.get("release_date") or "")
        items.append(
            {
                **item,
                "poster_path": item.get("large_poster_path"),
                "backdrop_path": item.get("small_poster_path"),
                "year": release_date[:4] if release_date else None,
            }
        )
    items.sort(
        key=lambda item: (
            0 if str(item.get("title") or "").casefold() == needle else 1,
            str(item.get("title") or "").casefold(),
        )
    )
    return {"items": items, "count": len(items), "query": query}


@app.get("/api/media/{media_id}")
async def media_detail(
    media_id: int,
    season: int = Query(1, ge=1),
    lang: Literal["fr", "vo"] = "fr",
) -> dict[str, Any]:
    sheet_payload = await fetch_media(f"/media/{media_id}/sheet")
    media = sheet_payload.get("data", {}).get("items") or {}
    if not media:
        raise HTTPException(status_code=404, detail="Média introuvable")

    is_series = media.get("type") == "tv"
    episodes: list[dict[str, Any]] = []
    if is_series:
        season_payload = await fetch_media(f"/media/{media_id}/season/{season}")
        episodes = season_payload.get("data", {}).get("items", {}).get("episodes", [])
    streams: dict[str, Any] = {"fr": {}, "vo": {}}
    for item in media.get("urls", []):
        language = "fr" if "VF" in str(item.get("name", "")).upper() else "vo"
        if is_series:
            match = re.search(r"S(\d+)/E(\d+)", str(item.get("url", "")))
            if match:
                season_key = str(int(match.group(1)))
                episode_key = str(int(match.group(2)))
                streams[language].setdefault(season_key, {})[episode_key] = item
        else:
            streams[language].setdefault("movie", []).append(item)
    return {
        "media": media,
        "episodes": episodes,
        "streams": streams,
        "season": season,
        "language": lang,
        "isSeries": is_series,
    }
