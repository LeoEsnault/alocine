import random
import re
from typing import Any, Literal
from urllib.parse import quote

from fastapi import HTTPException, Query

from ..models.purstream import fetch_catalog, fetch_json, fetch_media, resolve_purstream_api_url


async def health() -> dict[str, str]:
    return {"status": "ok"}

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

async def categories() -> dict[str, Any]:
    payload = await fetch_json("/catalog/categories", "Les catégories Purstream sont indisponibles")
    data = payload.get("data", payload) if isinstance(payload, dict) else payload
    if isinstance(data, dict):
        items = data.get("items", data.get("data", data.get("categories", [])))
    else:
        items = data
    if isinstance(items, dict):
        items = list(items.values())
    return {"items": items if isinstance(items, list) else []}

async def search(q: str = Query(..., min_length=2, max_length=100)) -> dict[str, Any]:
    query = q.strip()
    payload = await fetch_json(
        f"/search-bar/search/{quote(query, safe='')}", "La recherche Purstream est indisponible"
    )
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
