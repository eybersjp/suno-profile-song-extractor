# Suno Profile Song Extractor

A small, typed, asynchronous Python CLI that extracts **every publicly accessible song** exposed by a Suno artist profile and exports the catalogue to **JSON, JSONL, and CSV**.

It is inspired by the clean separation of concerns in [`bhancockio/deepseek-ai-web-crawler`](https://github.com/bhancockio/deepseek-ai-web-crawler), but is purpose-built for Suno and does **not** require Conda or an LLM API.

> Suno does not provide a supported public catalogue API for this use case. This project uses endpoints exposed by Suno's public web application. They can change without notice. Use conservative request rates and only collect content that is publicly accessible.

## What it does

- Accepts a Suno handle, `@handle`, or profile URL.
- Paginates through the public profile catalogue until no more clips are returned.
- Deduplicates by Suno clip UUID.
- Optionally hydrates every clip through Suno's public clip-detail endpoint.
- Extracts useful fields including title, IDs, public URLs, audio/video/artwork URLs, tags, duration, model version, creation timestamp, play/upvote counts when exposed, and prompt/lyrics metadata when exposed.
- Writes:
  - `songs.json`
  - `songs.jsonl`
  - `songs.csv`
  - raw page payloads under `raw/profile-pages/`
- Can optionally download publicly accessible audio files, preferring the direct audio URL and falling back to extracting an M4A audio track from the public video URL when necessary.
- Includes an optional Playwright browser-context fallback if the direct profile endpoint changes behavior.
- Requires no Suno login for public profiles.

## Why this differs from a generic web crawler

The reference crawler uses Crawl4AI plus an LLM to infer structured venue data from HTML. That is unnecessary here because Suno's public web app already exposes structured JSON. Reading the structured response directly is more deterministic, cheaper, easier to validate, and avoids hallucinated metadata.

The architecture still follows the useful parts of the reference project:

```text
profile input
    ↓
async extraction client
    ↓
paginated public profile data
    ↓
typed Pydantic song model
    ↓
UUID deduplication
    ↓
optional per-song hydration
    ↓
JSON / JSONL / CSV / optional MP3
```

## Project structure

```text
.
├── .github/workflows/tests.yml
├── src/suno_profile_extractor/
│   ├── __init__.py
│   ├── __main__.py
│   ├── browser.py
│   ├── cli.py
│   ├── client.py
│   ├── config.py
│   ├── downloads.py
│   ├── exporters.py
│   └── models.py
├── tests/
│   ├── test_client.py
│   ├── test_exporters.py
│   └── test_models.py
├── LICENSE
├── README.md
├── memory.md
└── pyproject.toml
```

# Installation — no Conda

## Recommended: `uv`

[`uv`](https://docs.astral.sh/uv/) is a fast Python package/environment manager from Astral. It creates and manages a normal project virtual environment for you.

### Windows PowerShell

Install `uv` with WinGet:

```powershell
winget install --id=astral-sh.uv -e
```

Clone the repository and install:

```powershell
git clone https://github.com/eybersjp/suno-profile-song-extractor.git
cd suno-profile-song-extractor
uv sync
```

Test the CLI:

```powershell
uv run suno-extract version
```

## Alternative: built-in Python `venv`

No Conda and no extra environment manager are required:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e .
```

Then:

```powershell
suno-extract version
```

# Usage

## Extract a complete profile

```powershell
uv run suno-extract profile https://suno.com/@after_silence
```

or:

```powershell
uv run suno-extract profile @after_silence
```

or simply:

```powershell
uv run suno-extract profile after_silence
```

Output is written to:

```text
output/
└── after_silence/
    ├── songs.json
    ├── songs.jsonl
    ├── songs.csv
    └── raw/
        └── profile-pages/
            ├── page-001.json
            ├── page-002.json
            └── ...
```

## Faster extraction without per-song hydration

The profile list already includes useful metadata. If you only need a fast inventory:

```powershell
uv run suno-extract profile @after_silence --no-hydrate
```

Hydration is enabled by default because the public clip endpoint can expose richer fields such as `metadata.duration`, `metadata.tags`, and `metadata.prompt`.

## Download public audio files too

```powershell
uv sync --extra media
uv run suno-extract profile @after_silence --download-audio
```

The `media` extra installs FFmpeg support for the M4A video fallback. Audio is saved under:

```text
output/after_silence/audio/
```

The downloader uses only the public `audio_url` and `video_url` values Suno exposes for extracted clips. If a direct audio request fails, it tries the public video URL instead. It does not bypass access controls.

# Browser fallback

The direct HTTP endpoint is the preferred path. If Suno changes its request behavior, install the optional Playwright fallback:

```powershell
uv sync --extra browser
uv run playwright install chromium
```

Then run:

```powershell
uv run suno-extract profile @after_silence --browser-fallback
```

To watch the fallback browser:

```powershell
uv run suno-extract profile @after_silence --browser-fallback --visible-browser
```

The fallback opens the public Suno profile and performs the public profile requests from that browser context. It does not log in, harvest cookies, rotate proxies, solve CAPTCHAs, or bypass access controls.

# Useful options

```text
--hydrate / --no-hydrate     Enrich each song from the public clip endpoint.
--concurrency INTEGER        Concurrent hydration/download requests. Default: 4.
--max-pages INTEGER          Optional profile pagination safety cap.
--save-raw / --no-save-raw  Save raw profile page JSON. Default: enabled.
--browser-fallback           Try Playwright if direct HTTP extraction fails.
--visible-browser            Show Chromium during browser fallback.
--download-audio             Download public audio; M4A video fallback is available with the media extra.
--output PATH                Root output directory. Default: output.
```

# CSV fields

The CSV contains a stable, analysis-friendly subset:

```text
id
title
song_url
display_name
handle
audio_url
video_url
image_url
image_large_url
display_tags
tags
prompt
negative_tags
type
major_model_version
duration
status
created_at
is_public
upvote_count
play_count
source_page
metadata_json
```

`metadata_json` preserves the full nested metadata object so downstream analysis does not lose fields the normalized schema does not yet know about.

# API behavior used by the extractor

The current public web app has been observed using:

```text
GET https://studio-api.prod.suno.com/api/profiles/{handle}
    ?playlists_sort_by=created_at
    &clips_sort_by=created_at
    &page={page}
```

For richer public clip information:

```text
GET https://studio-api.prod.suno.com/api/clip/{clip_id}
```

These are not guaranteed public developer APIs. The implementation isolates endpoint definitions in `config.py` and preserves raw responses specifically so changes are easier to diagnose.

# Rate limiting and responsible use

This project deliberately does **not** implement proxy rotation or CAPTCHA bypass. It uses sequential profile pagination, low concurrency for hydration, retries on transient failures, exponential backoff for `429` responses, and honors `Retry-After` when present.

If Suno rejects or throttles requests, reduce concurrency and try later rather than attempting to circumvent the limit.

# Development

Install development dependencies:

```powershell
uv sync --extra dev
```

Run tests:

```powershell
uv run pytest -q
```

Run linting:

```powershell
uv run ruff check .
```

GitHub Actions runs the test suite against Python 3.11 and 3.12.

# Example: After-the-Silence

```powershell
uv run suno-extract profile https://suno.com/@after_silence --download-audio
```

For catalogue analysis, I recommend leaving hydration enabled. The resulting `songs.json` or `songs.jsonl` is a much stronger source for album clustering than scraping visible profile cards or inferring from titles.

# License

MIT.


# Windows: one-click menu

Windows users can run the extractor without typing CLI commands.

1. Download the repository using **Code → Download ZIP**, then extract the folder.
2. Install Python 3.11 or newer from [python.org](https://www.python.org/downloads/windows/) if it is not already installed. Enable the Python Launcher during setup.
3. Double-click **`START.bat`**.
4. Choose **Install / repair application** on the first run, or choose an extraction option and the menu will install the core application automatically.
5. Choose an extraction mode, enter a Suno public profile URL or handle, and let the tool run.

The menu includes complete extraction, quick extraction, audio downloads (MP3 with M4A fallback), optional Playwright browser fallback, diagnostics, and an output-folder shortcut. Selecting audio downloads automatically installs the optional media extra. It creates a local `.venv` and stores results in `output/<handle>/`.

**Browser fallback:** the first use installs Playwright and Chromium. This is optional; normal extraction does not need a browser.

**Updating:** download the latest repository ZIP and replace the application files, keeping your `.venv` and `output` folders. If you cloned the repository with Git, run `git pull` from the project folder and choose **Install / repair application**.

The launcher uses PowerShell with a process-scoped execution-policy bypass; it does not change the machine's PowerShell security policy. All extraction remains limited to publicly accessible Suno profile data and exposed audio URLs.
