from __future__ import annotations

import asyncio
import re
from pathlib import Path

import httpx

from .models import SunoSong

_INVALID_FILENAME = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def safe_filename(value: str, *, max_length: int = 120) -> str:
    value = _INVALID_FILENAME.sub("_", value).strip().rstrip(".")
    value = re.sub(r"\s+", " ", value)
    return (value[:max_length].strip() or "untitled")


async def download_audio_files(
    songs: list[SunoSong],
    directory: Path,
    *,
    concurrency: int = 3,
    timeout: float = 60.0,
) -> tuple[int, int]:
    directory.mkdir(parents=True, exist_ok=True)
    semaphore = asyncio.Semaphore(max(1, concurrency))

    async with httpx.AsyncClient(
        follow_redirects=True,
        timeout=timeout,
        headers={"Referer": "https://suno.com/", "User-Agent": "Mozilla/5.0"},
    ) as client:
        async def download(index: int, song: SunoSong) -> bool:
            if not song.audio_url:
                return False
            filename = f"{index:03d} - {safe_filename(song.title)} - {song.id}.mp3"
            path = directory / filename
            if path.exists() and path.stat().st_size > 0:
                return True

            async with semaphore:
                try:
                    async with client.stream("GET", song.audio_url) as response:
                        response.raise_for_status()
                        with path.open("wb") as file:
                            async for chunk in response.aiter_bytes(1024 * 256):
                                file.write(chunk)
                    return True
                except httpx.HTTPError:
                    path.unlink(missing_ok=True)
                    return False

        outcomes = await asyncio.gather(
            *(download(index, song) for index, song in enumerate(songs, start=1))
        )

    successes = sum(outcomes)
    return successes, len(outcomes) - successes
