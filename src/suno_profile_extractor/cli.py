from __future__ import annotations

import asyncio
from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from .browser import BrowserFallbackUnavailable, extract_profile_with_browser
from .client import SunoClient, SunoError, normalize_handle
from .downloads import download_audio_files
from .exporters import export_all

app = typer.Typer(
    help="Extract every publicly accessible song from a Suno profile.",
    no_args_is_help=True,
    add_completion=False,
)
console = Console()


def _print_summary(result, files: list[Path]) -> None:  # noqa: ANN001
    table = Table(title=f"Suno profile extraction: @{result.handle}")
    table.add_column("Metric")
    table.add_column("Value", justify="right")
    table.add_row("Unique songs", str(result.stats.unique_songs))
    table.add_row("Profile rows seen", str(result.stats.profile_rows_seen))
    table.add_row("Duplicates removed", str(result.stats.duplicates_removed))
    table.add_row("Pages requested", str(result.stats.pages_requested))
    table.add_row("Hydrated songs", str(result.stats.hydrated_songs))
    table.add_row("Hydration failures", str(result.stats.hydration_failures))
    table.add_row("Browser fallback", "yes" if result.stats.used_browser_fallback else "no")
    console.print(table)
    console.print("\n[bold]Files written:[/bold]")
    for path in files:
        console.print(f"  • {path}")


async def _run_extract(
    profile: str,
    output: Path,
    hydrate: bool,
    concurrency: int,
    max_pages: int | None,
    save_raw: bool,
    browser_fallback: bool,
    visible_browser: bool,
    download_audio: bool,
) -> None:
    handle = normalize_handle(profile)
    result = None

    try:
        async with SunoClient() as client:
            result = await client.extract_profile(
                handle,
                hydrate=hydrate,
                hydration_concurrency=concurrency,
                max_pages=max_pages,
            )
    except SunoError as exc:
        if not browser_fallback:
            raise
        console.print(f"[yellow]Direct profile API failed:[/yellow] {exc}")
        console.print("Trying the browser-context fallback...")
        result = await extract_profile_with_browser(
            handle,
            headless=not visible_browser,
            max_pages=max_pages or 500,
        )
        if hydrate and result.songs:
            async with SunoClient() as client:
                songs, successes, failures = await client.hydrate_songs(
                    result.songs,
                    concurrency=concurrency,
                )
            result.songs = songs
            result.stats.hydrated_songs = successes
            result.stats.hydration_failures = failures

    if result is None:
        raise RuntimeError("Extraction produced no result")

    destination = output / handle
    files = export_all(result, destination, save_raw=save_raw)
    _print_summary(result, files)

    if download_audio:
        console.print("\nDownloading public audio files...")
        successes, failures = await download_audio_files(
            result.songs,
            destination / "audio",
            concurrency=min(concurrency, 4),
        )
        console.print(f"Audio downloads: [green]{successes} succeeded[/green], {failures} failed (MP3 or M4A)")


@app.command("profile")
def profile_command(
    profile: str = typer.Argument(
        ...,
        help="Suno handle, @handle, or profile URL (for example @after_silence).",
    ),
    output: Path = typer.Option(
        Path("output"),
        "--output",
        "-o",
        help="Root output directory. A subfolder is created for the handle.",
    ),
    hydrate: bool = typer.Option(
        True,
        "--hydrate/--no-hydrate",
        help="Fetch every clip's public detail endpoint for richer metadata.",
    ),
    concurrency: int = typer.Option(
        4,
        min=1,
        max=12,
        help="Maximum concurrent clip-detail/audio requests.",
    ),
    max_pages: int | None = typer.Option(
        None,
        min=1,
        help="Optional safety limit for profile pagination.",
    ),
    save_raw: bool = typer.Option(
        True,
        "--save-raw/--no-save-raw",
        help="Preserve raw profile API pages for debugging/schema drift.",
    ),
    browser_fallback: bool = typer.Option(
        False,
        "--browser-fallback",
        help="Use Playwright as a compatibility fallback if direct HTTP extraction fails.",
    ),
    visible_browser: bool = typer.Option(
        False,
        "--visible-browser",
        help="Show Chromium when browser fallback is used.",
    ),
    download_audio: bool = typer.Option(
        False,
        "--download-audio",
        help="Download public audio; use the public video as an M4A fallback when direct audio fails.",
    ),
) -> None:
    """Extract a public Suno profile into JSON, JSONL, and CSV."""
    console.print(
        Panel.fit(
            f"Extracting [bold]@{normalize_handle(profile)}[/bold]\n"
            "Public profile data only • conservative retries • no login required",
            title="Suno Profile Song Extractor",
        )
    )
    try:
        asyncio.run(
            _run_extract(
                profile=profile,
                output=output,
                hydrate=hydrate,
                concurrency=concurrency,
                max_pages=max_pages,
                save_raw=save_raw,
                browser_fallback=browser_fallback,
                visible_browser=visible_browser,
                download_audio=download_audio,
            )
        )
    except BrowserFallbackUnavailable as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=2) from exc
    except (SunoError, ValueError, RuntimeError) as exc:
        console.print(f"[red]Extraction failed:[/red] {exc}")
        raise typer.Exit(code=1) from exc


@app.command("version")
def version_command() -> None:
    """Print the installed version."""
    from . import __version__

    console.print(__version__)
