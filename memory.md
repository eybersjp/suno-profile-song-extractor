# Project Memory — Suno Profile Song Extractor

## Purpose
Build a small, public, reusable Python project that extracts every publicly accessible song from a Suno profile and exports the catalogue for downstream analysis.

## Origin
Inspired structurally by `bhancockio/deepseek-ai-web-crawler`: clear entry point, typed models, extraction utilities, deduplication, and CSV output. This project intentionally does not copy its venue-specific implementation or require an LLM.

## Locked decisions
- No Conda.
- Primary environment workflow: `uv` (which manages a standard virtual environment).
- Fallback environment workflow: Python `venv` + `pip`.
- Public profile data only; no login/cookie harvesting.
- Primary extraction path: Suno public profile JSON endpoint.
- Optional per-clip hydration through the public clip endpoint.
- Optional Playwright browser-context fallback for compatibility when direct HTTP changes.
- Conservative rate limits/backoff; no proxy rotation or CAPTCHA bypass.
- Deduplicate by Suno clip UUID, not title.
- Export JSON, JSONL, CSV, and raw profile pages.
- Optional MP3 download when a public `audio_url` is returned.
- Python 3.11+.
- MIT license.

## Endpoint assumptions
These are reverse-engineered/public web-app endpoints and can change without notice.

- Profile listing:
  `GET https://studio-api.prod.suno.com/api/profiles/{handle}?playlists_sort_by=created_at&clips_sort_by=created_at&page={page}`
- Optional profile info:
  `GET https://studio-api.prod.suno.com/api/profiles/{handle}/info`
- Public clip detail:
  `GET https://studio-api.prod.suno.com/api/clip/{clip_id}`

## Downstream use
The expected first real target is `https://suno.com/@after_silence`, currently showing 236 public songs. Rich clip metadata is useful for later album clustering and catalogue analysis.

## Future improvements
- Add resumable extraction checkpoints.
- Detect endpoint schema drift and emit a clear compatibility report.
- Add optional playlist extraction.
- Add audio-feature analysis as a separate layer rather than mixing it into catalogue harvesting.
- Add a stable manifest with SHA-256 hashes for downloaded audio.
