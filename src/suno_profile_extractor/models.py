from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class SunoSong(BaseModel):
    """Normalized representation of a publicly accessible Suno clip."""

    model_config = ConfigDict(extra="allow")

    id: str
    title: str = "Untitled Track"
    song_url: str

    display_name: str | None = None
    handle: str | None = None
    user_id: str | None = None

    audio_url: str | None = None
    video_url: str | None = None
    image_url: str | None = None
    image_large_url: str | None = None

    display_tags: str | None = None
    tags: str | None = None
    prompt: str | None = None
    negative_tags: str | None = None
    type: str | None = None
    major_model_version: str | None = None

    duration: float | None = None
    status: str | None = None
    created_at: str | None = None
    is_public: bool | None = None
    upvote_count: int | None = None
    play_count: int | None = None

    source_page: int | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_payload(cls, payload: dict[str, Any], *, source_page: int | None = None) -> "SunoSong":
        metadata = payload.get("metadata") or {}
        clip_id = str(payload.get("id") or "").strip()
        if not clip_id:
            raise ValueError("Suno clip payload has no id")

        duration = payload.get("duration")
        if duration is None:
            duration = metadata.get("duration")
        try:
            duration_value = float(duration) if duration not in (None, "") else None
        except (TypeError, ValueError):
            duration_value = None

        return cls(
            id=clip_id,
            title=(payload.get("title") or "Untitled Track").strip(),
            song_url=f"https://suno.com/song/{clip_id}",
            display_name=payload.get("display_name"),
            handle=payload.get("handle"),
            user_id=payload.get("user_id"),
            audio_url=payload.get("audio_url"),
            video_url=payload.get("video_url"),
            image_url=payload.get("image_url"),
            image_large_url=payload.get("image_large_url"),
            display_tags=payload.get("display_tags"),
            tags=payload.get("tags") or metadata.get("tags"),
            prompt=payload.get("prompt") or metadata.get("prompt"),
            negative_tags=payload.get("negative_tags") or metadata.get("negative_tags"),
            type=payload.get("type") or metadata.get("type"),
            major_model_version=payload.get("major_model_version")
            or metadata.get("major_model_version"),
            duration=duration_value,
            status=payload.get("status"),
            created_at=payload.get("created_at"),
            is_public=payload.get("is_public"),
            upvote_count=payload.get("upvote_count"),
            play_count=payload.get("play_count"),
            source_page=source_page,
            metadata=metadata,
        )

    def merged_with(self, detail_payload: dict[str, Any]) -> "SunoSong":
        """Merge a detailed clip payload over a profile-listing payload."""
        detail = SunoSong.from_payload(detail_payload, source_page=self.source_page)
        merged = self.model_dump()
        for key, value in detail.model_dump().items():
            if value not in (None, "", {}, []):
                merged[key] = value
        return SunoSong.model_validate(merged)


class ExtractionStats(BaseModel):
    pages_requested: int = 0
    profile_rows_seen: int = 0
    unique_songs: int = 0
    duplicates_removed: int = 0
    hydrated_songs: int = 0
    hydration_failures: int = 0
    used_browser_fallback: bool = False


class ExtractionResult(BaseModel):
    handle: str
    profile_url: str
    extracted_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    songs: list[SunoSong]
    stats: ExtractionStats
    profile_info: dict[str, Any] = Field(default_factory=dict)
    raw_pages: list[dict[str, Any]] = Field(default_factory=list, exclude=True)
