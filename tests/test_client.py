import json

import httpx
import pytest

from suno_profile_extractor.client import SunoClient


@pytest.mark.asyncio
async def test_profile_pagination_deduplicates_and_stops_on_empty_page():
    pages = {
        "1": {
            "clips": [
                {"id": "a", "title": "A"},
                {"id": "b", "title": "B"},
            ]
        },
        "2": {
            "clips": [
                {"id": "b", "title": "B duplicate"},
                {"id": "c", "title": "C"},
            ]
        },
        "3": {"clips": []},
    }

    async def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/info"):
            return httpx.Response(200, json={"handle": "demo"})
        page = request.url.params.get("page", "1")
        return httpx.Response(200, content=json.dumps(pages[page]).encode())

    transport = httpx.MockTransport(handler)
    async with SunoClient(transport=transport, page_delay=0) as client:
        result = await client.extract_profile("demo", hydrate=False)

    assert [song.id for song in result.songs] == ["a", "b", "c"]
    assert result.stats.unique_songs == 3
    assert result.stats.duplicates_removed == 1
    assert result.stats.pages_requested == 3
