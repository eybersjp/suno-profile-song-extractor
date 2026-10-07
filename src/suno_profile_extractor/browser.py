from __future__ import annotations

import asyncio
from typing import Any

from .client import normalize_handle
from .config import PROFILE_ENDPOINT, SUNO_API_BASE, SUNO_WEB_BASE
from .models import ExtractionResult, ExtractionStats, SunoSong


class BrowserFallbackUnavailable(RuntimeError):
    pass


async def extract_profile_with_browser(
    profile: str,
    *,
    headless: bool = True,
    max_pages: int = 500,
    page_delay: float = 0.8,
) -> ExtractionResult:
    """
    Browser-context fallback for public profiles.

    It opens suno.com first, then performs the same public profile requests from the
    page's browser context. This is intended as a compatibility fallback when direct
    HTTP behavior changes; it does not log in, solve CAPTCHAs, or bypass access controls.
    """
    try:
        from playwright.async_api import async_playwright
    except ImportError as exc:  # pragma: no cover - optional dependency
        raise BrowserFallbackUnavailable(
            "Playwright is not installed. Run `uv sync --extra browser` and "
            "`uv run playwright install chromium`."
        ) from exc

    handle = normalize_handle(profile)
    songs_by_id: dict[str, SunoSong] = {}
    raw_pages: list[dict[str, Any]] = []
    stats = ExtractionStats(used_browser_fallback=True)

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=headless)
        context = await browser.new_context()
        page = await context.new_page()
        await page.goto(f"{SUNO_WEB_BASE}/@{handle}", wait_until="domcontentloaded")

        for page_number in range(1, max_pages + 1):
            endpoint = (
                f"{SUNO_API_BASE}{PROFILE_ENDPOINT.format(handle=handle)}"
                f"?playlists_sort_by=created_at&clips_sort_by=created_at&page={page_number}"
            )
            result = await page.evaluate(
                """
                async (url) => {
                  const response = await fetch(url, {
                    method: 'GET',
                    credentials: 'include',
                    headers: { 'Accept': 'application/json, text/plain, */*' }
                  });
                  const text = await response.text();
                  let body = null;
                  try { body = JSON.parse(text); } catch (_) {}
                  return { status: response.status, body, text };
                }
                """,
                endpoint,
            )

            status = int(result.get("status", 0))
            if status == 429:
                await asyncio.sleep(min(30.0, 2.0 + page_number * 0.5))
                continue
            if status >= 400:
                raise RuntimeError(f"Browser fallback received HTTP {status} on page {page_number}")

            payload = result.get("body") or {}
            if not isinstance(payload, dict):
                raise RuntimeError(f"Unexpected browser payload on page {page_number}")

            raw_pages.append(payload)
            stats.pages_requested += 1
            clips = payload.get("clips") or []
            if not clips:
                break

            new_ids = 0
            for clip in clips:
                if not isinstance(clip, dict):
                    continue
                stats.profile_rows_seen += 1
                try:
                    song = SunoSong.from_payload(clip, source_page=page_number)
                except ValueError:
                    continue
                if song.id in songs_by_id:
                    stats.duplicates_removed += 1
                    continue
                songs_by_id[song.id] = song
                new_ids += 1

            if new_ids == 0:
                break
            await asyncio.sleep(page_delay)

        await browser.close()

    stats.unique_songs = len(songs_by_id)
    return ExtractionResult(
        handle=handle,
        profile_url=f"{SUNO_WEB_BASE}/@{handle}",
        songs=list(songs_by_id.values()),
        stats=stats,
        profile_info={},
        raw_pages=raw_pages,
    )
