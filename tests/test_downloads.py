from suno_profile_extractor.downloads import _usable_audio_url, safe_filename


def test_forbidden_audio_url_is_not_usable():
    assert not _usable_audio_url("https://studio-api.prod.suno.com/api/forbidden")
    assert not _usable_audio_url(None)
    assert _usable_audio_url("https://cdn1.suno.ai/example.mp3")


def test_safe_filename_removes_windows_invalid_characters():
    assert safe_filename('A: Song? <Live>') == 'A_ Song_ _Live_'
