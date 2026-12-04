from __future__ import annotations

import asyncio
import re
import subprocess
import tempfile
from pathlib import Path

import httpx

from .models import SunoSong

_INVALID_FILENAME = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def safe_filename(value: str, *, max_length: int = 120) -> str:
    value = _INVALID_FILENAME.sub("_", value).strip().rstrip(".")
    value = re.sub(r"\s+", " ", value)
    return (value[:max_length].strip() or "untitled")


def _usable_audio_url(url: str | None) -> bool:
    if not url:
        return False
    lowered = url.lower().rstrip("/")
    return not lowered.endswith("/forbidden") and "api/forbidden" not in lowered


def _ffmpeg_executable() -> str:
    try:
        import imageio_ffmpeg
    except ImportError as exc:  # pragma: no cover - optional dependency
        raise RuntimeError(
            "Video-to-audio fallback needs the optional media dependency. "
            "Install it with pip install -e .[media]."
        ) from exc
    return imageio_ffmpeg.get_ffmpeg_exe()


async def _download_to_path(client: httpx.AsyncClient, url: str, path: Path) -> None:
    async with client.stream("GET", url) as response:
        response.raise_for_status()
        with path.open("wb") as file:
            async for chunk in response.aiter_bytes(1024 * 256):
                file.write(chunk)
    if not path.exists() or path.stat().st_size == 0:
        raise RuntimeError("The server returned an empty file")


def _extract_m4a_from_video(video_path: Path, output_path: Path) -> None:
    ffmpeg = _ffmpeg_executable()
    command = [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(video_path),
        "-vn",
        "-c:a",
        "copy",
        str(output_path),
    ]
    completed = subprocess.run(command, capture_output=True, text=True, check=False)
    if completed.returncode != 0:
        raise RuntimeError(completed.stderr.strip() or "ffmpeg audio extraction failed")


async def download_audio_files(
    songs: list[SunoSong],
    directory: Path,
    *,
    concurrency: int = 3,
    timeout: float = 60.0,
) -> tuple[int, int]:
    """Download public audio, trying the public video URL if direct audio fails.

    Suno can expose an audio URL that responds with 403/404 while its public CDN
    video URL remains accessible. In that case the video is downloaded temporarily
    and its audio stream is remuxed losslessly to M4A with the optional media extra.
    """
    directory.mkdir(parents=True, exist_ok=True)
    semaphore = asyncio.Semaphore(max(1, concurrency))

    async with httpx.AsyncClient(
        follow_redirects=True,
        timeout=timeout,
        headers={"Referer": "https://suno.com/", "User-Agent": "Mozilla/5.0"},
    ) as client:

        async def download(index: int, song: SunoSong) -> bool:
            stem = f"{index:03d} - {safe_filename(song.title)} - {song.id}"
            direct_path = directory / f"{stem}.mp3"
            fallback_path = directory / f"{stem}.m4a"

            if direct_path.exists() and direct_path.stat().st_size > 0:
                return True
            if fallback_path.exists() and fallback_path.stat().st_size > 0:
                return True

            async with semaphore:
                # Prefer the original audio file, but do not let a denied/stale
                # audio URL prevent trying the public video URL.
                if _usable_audio_url(song.audio_url):
                    try:
                        await _download_to_path(client, song.audio_url, direct_path)
                        return True
                    except (httpx.HTTPError, RuntimeError, OSError):
                        direct_path.unlink(missing_ok=True)

                if not song.video_url:
                    return False

                try:
                    with tempfile.TemporaryDirectory(prefix="suno-audio-") as temp_dir:
                        video_path = Path(temp_dir) / f"{song.id}.mp4"
                        await _download_to_path(client, song.video_url, video_path)
                        await asyncio.to_thread(
                            _extract_m4a_from_video, video_path, fallback_path
                        )
                    return fallback_path.exists() and fallback_path.stat().st_size > 0
                except (httpx.HTTPError, RuntimeError, OSError):
                    fallback_path.unlink(missing_ok=True)
                    return False

        outcomes = await asyncio.gather(
            *(download(index, song) for index, song in enumerate(songs, start=1))
        )

    successes = sum(outcomes)
    return successes, len(outcomes) - successes
