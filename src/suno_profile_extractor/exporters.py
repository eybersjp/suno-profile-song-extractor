from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from .models import ExtractionResult, SunoSong


CSV_FIELDS = [
    "id",
    "title",
    "song_url",
    "display_name",
    "handle",
    "audio_url",
    "video_url",
    "image_url",
    "image_large_url",
    "display_tags",
    "tags",
    "prompt",
    "negative_tags",
    "type",
    "major_model_version",
    "duration",
    "status",
    "created_at",
    "is_public",
    "upvote_count",
    "play_count",
    "source_page",
    "metadata_json",
]


def _song_to_csv_row(song: SunoSong) -> dict[str, Any]:
    data = song.model_dump()
    return {
        **{field: data.get(field) for field in CSV_FIELDS if field != "metadata_json"},
        "metadata_json": json.dumps(song.metadata, ensure_ascii=False, sort_keys=True),
    }


def save_json(result: ExtractionResult, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        result.model_dump_json(indent=2, exclude={"raw_pages"}),
        encoding="utf-8",
    )
    return path


def save_jsonl(result: ExtractionResult, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file:
        for song in result.songs:
            file.write(song.model_dump_json() + "\n")
    return path


def save_csv(result: ExtractionResult, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=CSV_FIELDS, extrasaction="ignore")
        writer.writeheader()
        for song in result.songs:
            writer.writerow(_song_to_csv_row(song))
    return path


def save_raw_pages(result: ExtractionResult, directory: Path) -> list[Path]:
    directory.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for index, payload in enumerate(result.raw_pages, start=1):
        path = directory / f"page-{index:03d}.json"
        path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        paths.append(path)
    return paths


def export_all(result: ExtractionResult, output_dir: Path, *, save_raw: bool = True) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    files = [
        save_json(result, output_dir / "songs.json"),
        save_jsonl(result, output_dir / "songs.jsonl"),
        save_csv(result, output_dir / "songs.csv"),
    ]
    if save_raw:
        files.extend(save_raw_pages(result, output_dir / "raw" / "profile-pages"))
    return files
