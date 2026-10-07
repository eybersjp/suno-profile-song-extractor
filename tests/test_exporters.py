import csv
import json

from suno_profile_extractor.exporters import export_all
from suno_profile_extractor.models import ExtractionResult, ExtractionStats, SunoSong


def test_export_all_writes_machine_readable_files(tmp_path):
    result = ExtractionResult(
        handle="demo",
        profile_url="https://suno.com/@demo",
        songs=[
            SunoSong(
                id="abc",
                title="A Song",
                song_url="https://suno.com/song/abc",
                metadata={"tags": "rock"},
            )
        ],
        stats=ExtractionStats(unique_songs=1),
        raw_pages=[{"clips": [{"id": "abc"}]}],
    )

    files = export_all(result, tmp_path, save_raw=True)
    assert (tmp_path / "songs.json").exists()
    assert (tmp_path / "songs.jsonl").exists()
    assert (tmp_path / "songs.csv").exists()
    assert (tmp_path / "raw/profile-pages/page-001.json").exists()

    data = json.loads((tmp_path / "songs.json").read_text(encoding="utf-8"))
    assert data["songs"][0]["title"] == "A Song"

    with (tmp_path / "songs.csv").open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    assert rows[0]["title"] == "A Song"
    assert files
