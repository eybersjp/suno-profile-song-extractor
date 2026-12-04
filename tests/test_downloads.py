import httpx
import pytest

from suno_profile_extractor import downloads
from suno_profile_extractor.models import SunoSong
from suno_profile_extractor.downloads import _usable_audio_url, safe_filename


def test_forbidden_audio_url_is_not_usable():
    assert not _usable_audio_url("https://studio-api.prod.suno.com/api/forbidden")
    assert not _usable_audio_url(None)
    assert _usable_audio_url("https://cdn1.suno.ai/example.mp3")


def test_safe_filename_removes_windows_invalid_characters():
    assert safe_filename('A: Song? <Live>') == 'A_ Song_ _Live_'


class FakeResponse:
    def __init__(self, status_code: int, body: bytes):
        self.status_code = status_code
        self.body = body
        self.request = httpx.Request("GET", "https://test.invalid/resource")

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None

    def raise_for_status(self):
        if self.status_code >= 400:
            response = httpx.Response(self.status_code, request=self.request)
            raise httpx.HTTPStatusError("request failed", request=self.request, response=response)

    async def aiter_bytes(self, chunk_size: int):
        yield self.body


class FakeClient:
    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None

    def stream(self, method: str, url: str):
        if "audio" in url:
            return FakeResponse(403, b"")
        return FakeResponse(200, b"public video bytes")


@pytest.mark.asyncio
async def test_falls_back_to_video_when_direct_audio_is_denied(tmp_path, monkeypatch):
    monkeypatch.setattr(downloads.httpx, "AsyncClient", FakeClient)

    def fake_extract(video_path, output_path):
        output_path.write_bytes(b"m4a audio")

    monkeypatch.setattr(downloads, "_extract_m4a_from_video", fake_extract)

    song = SunoSong(
        id="song-123",
        title="Fallback test",
        song_url="https://suno.com/song/song-123",
        audio_url="https://cdn.test/audio",
        video_url="https://cdn.test/video",
    )

    succeeded, failed = await downloads.download_audio_files([song], tmp_path)

    assert (succeeded, failed) == (1, 0)
    assert len(list(tmp_path.glob("*.m4a"))) == 1
    assert not list(tmp_path.glob("*.mp3"))
