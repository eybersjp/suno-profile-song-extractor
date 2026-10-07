from __future__ import annotations

import asyncio
import random
import re
from collections.abc import Iterable
from typing import Any

import httpx

from .config import (
    CLIP_ENDPOINT,
    DEFAULT_HYDRATION_CONCURRENCY,
    DEFAULT_MAX_RETRIES,
    DEFAULT_PAGE_DELAY_SECONDS,
    DEFAULT_TIMEOUT_SECONDS,
    DEFAULT_USER_AGENT,
    PROFILE_ENDPOINT,
    PROFILE_INFO_ENDPOINT,
    SUNO_API_BASE,
    SUNO_WEB_BASE,
)
from .models import ExtractionResult, ExtractionStats, SunoSong

_HANDLE_RE = re.compile(r"^[A-Za-z0-9_.-]+$")


class SunoError(RuntimeError):
    """Base exception for extractor failures."""


class SunoRateLimitError(SunoError):
    """Raised when retry budget is exhausted because of rate limiting."""


def normalize_handle(value: str) -> str:
    """Accept @handle, handle, or a Suno profile URL and return the bare handle."""
    candidate = value.strip()
    if not candidate:
        raise ValueError("Suno handle/profile URL cannot be empty")

    if "suno.com" in candidate.lower():
        candidate = candidate.rstrip("/").split("/")[-1]

    candidate = candidate.lstrip("@").strip()
    if not candidate or not _HANDLE_RE.fullmatch(candidate):
        raise ValueError(f"Invalid Suno profile handle: {value!r}")
    return candidate


class SunoClient:
    """Async client for extracting public Suno profile and clip metadata."""

    def __init__(
        self,
        *,
        api_base: str = SUNO_API_BASE,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        max_retries: int = DEFAULT_MAX_RETRIES,
        page_delay: float = DEFAULT_PAGE_DELAY_SECONDS,
        user_agent: str = DEFAULT_USER_AGENT,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.api_base = api_base.rstrip("/")
        self.max_retries = max_retries
        self.page_delay = page_delay
        self._client = httpx.AsyncClient(
            timeout=timeout,
            follow_redirects=True,
            transport=transport,
            headers={
                "Accept": "application/json, text/plain, */*",
                "User-Agent": user_agent,
                "Referer": f"{SUNO_WEB_BASE}/",
                "Origin": SUNO_WEB_BASE,
            },
        )

    async def __aenter__(self) -> "SunoClient":
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:  # noqa: ANN001
        await self.aclose()

    async def aclose(self) -> None:
        await self._client.aclose()

    async def _get_json(
        self,
        path: str,
        *,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        url = f"{self.api_base}{path}"
        last_error: Exception | None = None

        for attempt in range(self.max_retries + 1):
            try:
                response = await self._client.get(url, params=params)

                if response.status_code == 429:
                    if attempt >= self.max_retries:
                        raise SunoRateLimitError(f"Rate limited by Suno after {attempt + 1} attempts")
                    retry_after = response.headers.get("Retry-After")
                    if retry_after:
                        try:
                            delay = float(retry_after)
                        except ValueError:
                            delay = 0.0
                    else:
                        delay = min(30.0, (2**attempt) + random.uniform(0.1, 0.8))
                    await asyncio.sleep(delay)
                    continue

                if response.status_code >= 500:
                    response.raise_for_status()

                response.raise_for_status()
                data = response.json()
                if not isinstance(data, dict):
                    raise SunoError(f"Unexpected JSON shape from {response.url}")
                return data

            except SunoRateLimitError:
                raise
            except (httpx.HTTPError, ValueError, SunoError) as exc:
                last_error = exc
                if attempt >= self.max_retries:
                    break
                await asyncio.sleep(min(12.0, (2**attempt) + random.uniform(0.1, 0.6)))

        raise SunoError(f"Request failed for {url}: {last_error}") from last_error

    async def get_profile_info(self, handle: str) -> dict[str, Any]:
        handle = normalize_handle(handle)
        try:
            return await self._get_json(PROFILE_INFO_ENDPOINT.format(handle=handle))
        except SunoError:
            # Profile listing is the authoritative extraction route. Info metadata is optional.
            return {}

    async def get_profile_page(self, handle: str, page: int) -> dict[str, Any]:
        handle = normalize_handle(handle)
        return await self._get_json(
            PROFILE_ENDPOINT.format(handle=handle),
            params={
                "playlists_sort_by": "created_at",
                "clips_sort_by": "created_at",
                "page": page,
            },
        )

    async def get_clip(self, clip_id: str) -> dict[str, Any]:
        return await self._get_json(CLIP_ENDPOINT.format(clip_id=clip_id))

    async def list_profile_songs(
        self,
        handle: str,
        *,
        max_pages: int | None = None,
    ) -> tuple[list[SunoSong], list[dict[str, Any]], ExtractionStats]:
        handle = normalize_handle(handle)
        songs_by_id: dict[str, SunoSong] = {}
        raw_pages: list[dict[str, Any]] = []
        stats = ExtractionStats()

        page = 1
        while True:
            if max_pages is not None and page > max_pages:
                break

            payload = await self.get_profile_page(handle, page)
            raw_pages.append(payload)
            stats.pages_requested += 1

            clips = payload.get("clips") or []
            if not isinstance(clips, list):
                raise SunoError(f"Unexpected profile response: 'clips' is not a list on page {page}")
            if not clips:
                break

            new_ids_this_page = 0
            for clip in clips:
                if not isinstance(clip, dict):
                    continue
                stats.profile_rows_seen += 1
                try:
                    song = SunoSong.from_payload(clip, source_page=page)
                except ValueError:
                    continue

                if song.id in songs_by_id:
                    stats.duplicates_removed += 1
                    continue

                songs_by_id[song.id] = song
                new_ids_this_page += 1

            # A repeated page is a common failure mode on changing/private endpoints.
            # Stop instead of looping forever.
            if new_ids_this_page == 0:
                break

            page += 1
            if self.page_delay > 0:
                await asyncio.sleep(self.page_delay)

        stats.unique_songs = len(songs_by_id)
        return list(songs_by_id.values()), raw_pages, stats

    async def hydrate_songs(
        self,
        songs: Iterable[SunoSong],
        *,
        concurrency: int = DEFAULT_HYDRATION_CONCURRENCY,
    ) -> tuple[list[SunoSong], int, int]:
        semaphore = asyncio.Semaphore(max(1, concurrency))

        async def hydrate(song: SunoSong) -> tuple[SunoSong, bool]:
            async with semaphore:
                try:
                    detail = await self.get_clip(song.id)
                    return song.merged_with(detail), True
                except SunoError:
                    return song, False

        results = await asyncio.gather(*(hydrate(song) for song in songs))
        hydrated = [song for song, _ in results]
        successes = sum(1 for _, ok in results if ok)
        failures = len(results) - successes
        return hydrated, successes, failures

    async def extract_profile(
        self,
        profile: str,
        *,
        hydrate: bool = True,
        hydration_concurrency: int = DEFAULT_HYDRATION_CONCURRENCY,
        max_pages: int | None = None,
    ) -> ExtractionResult:
        handle = normalize_handle(profile)
        profile_info = await self.get_profile_info(handle)
        songs, raw_pages, stats = await self.list_profile_songs(handle, max_pages=max_pages)

        if hydrate and songs:
            songs, successes, failures = await self.hydrate_songs(
                songs,
                concurrency=hydration_concurrency,
            )
            stats.hydrated_songs = successes
            stats.hydration_failures = failures

        return ExtractionResult(
            handle=handle,
            profile_url=f"{SUNO_WEB_BASE}/@{handle}",
            songs=songs,
            stats=stats,
            profile_info=profile_info,
            raw_pages=raw_pages,
        )
