from suno_profile_extractor.client import normalize_handle
from suno_profile_extractor.models import SunoSong


def test_normalize_handle_accepts_common_inputs():
    assert normalize_handle("after_silence") == "after_silence"
    assert normalize_handle("@after_silence") == "after_silence"
    assert normalize_handle("https://suno.com/@after_silence/") == "after_silence"


def test_song_model_reads_metadata_fields():
    payload = {
        "id": "11111111-2222-3333-4444-555555555555",
        "title": "Example",
        "audio_url": "https://cdn1.suno.ai/example.mp3",
        "metadata": {
            "duration": 123.4,
            "tags": "alternative rock",
            "prompt": "Example lyrics",
            "type": "gen",
        },
    }
    song = SunoSong.from_payload(payload, source_page=2)
    assert song.title == "Example"
    assert song.duration == 123.4
    assert song.tags == "alternative rock"
    assert song.prompt == "Example lyrics"
    assert song.source_page == 2
