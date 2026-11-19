import asyncio
import ipaddress
import os
import re
from typing import Any, Literal
from urllib.parse import urlsplit

import httpx

from .errors import UpstreamUnavailable

PURSTREAM_STATUS_URL = "https://purstream.wiki/api/server-status"
TIMEOUT_SECONDS = float(os.getenv("UPSTREAM_TIMEOUT", "20"))
purstream_api_url: str | None = None
purstream_url_lock = asyncio.Lock()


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
            raise UpstreamUnavailable("Impossible de récupérer l'adresse Purstream depuis le wiki") from exc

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
        raise UpstreamUnavailable("Le catalogue Purstream est indisponible") from exc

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
        raise UpstreamUnavailable("Le média Purstream est indisponible") from exc


async def fetch_json(path: str, error_detail: str) -> Any:
    base_url = await resolve_purstream_api_url()
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
            response = await client.get(f"{base_url}{path}")
            response.raise_for_status()
            return response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise UpstreamUnavailable(error_detail) from exc
