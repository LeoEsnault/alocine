from typing import Any

from fastapi import Query

from ..models import local
from ..models.schemas import ProfileRequest, ProgressRequest, SeriesSettingRequest


async def profiles() -> dict[str, Any]:
    return await local.profiles()

async def create_profile(body: ProfileRequest) -> dict[str, Any]:
    return await local.create_profile(body)

async def update_profile(profile_id: int, body: ProfileRequest) -> dict[str, Any]:
    return await local.update_profile(profile_id, body)

async def save_progress(body: ProgressRequest) -> dict[str, str]:
    return await local.save_progress(body)

async def get_series_setting(media_id: int, profile_id: int = Query(...)) -> dict[str, Any]:
    return await local.get_series_setting(media_id, profile_id)

async def save_series_setting(media_id: int, body: SeriesSettingRequest) -> dict[str, int]:
    return await local.save_series_setting(media_id, body)

async def history(profile_id: int = Query(...)) -> dict[str, Any]:
    return await local.history(profile_id)

async def media_progress(media_id: int, profile_id: int = Query(...)) -> dict[str, Any]:
    return await local.media_progress(media_id, profile_id)

async def episode_progress(media_id: int, profile_id: int = Query(...), season: int = Query(1, ge=1)) -> dict[str, Any]:
    return await local.episode_progress(media_id, profile_id, season)
