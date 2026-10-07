from __future__ import annotations

import os

SUNO_WEB_BASE = "https://suno.com"
SUNO_API_BASE = os.getenv("SUNO_API_BASE", "https://studio-api.prod.suno.com")

PROFILE_ENDPOINT = "/api/profiles/{handle}"
PROFILE_INFO_ENDPOINT = "/api/profiles/{handle}/info"
CLIP_ENDPOINT = "/api/clip/{clip_id}"

DEFAULT_TIMEOUT_SECONDS = 20.0
DEFAULT_PAGE_DELAY_SECONDS = 0.65
DEFAULT_HYDRATION_CONCURRENCY = 4
DEFAULT_MAX_RETRIES = 6
DEFAULT_USER_AGENT = (
    "SunoProfileSongExtractor/0.1 "
    "(+https://github.com/eybersjp/suno-profile-song-extractor)"
)
