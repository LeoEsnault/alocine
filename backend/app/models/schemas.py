from typing import Literal

from pydantic import BaseModel, Field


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
