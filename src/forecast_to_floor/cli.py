"""Command-line entry point: ``uv run f2f --help``."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from forecast_to_floor import __version__
from forecast_to_floor.settings import get_settings

app = typer.Typer(help="Forecast-to-Floor command line.", no_args_is_help=True)
data_app = typer.Typer(help="Raw data acquisition.", no_args_is_help=True)
app.add_typer(data_app, name="data")


@app.callback()
def main() -> None:
    """Forecast-to-Floor command line."""


@app.command()
def version() -> None:
    """Print the package version."""
    typer.echo(__version__)


@data_app.command("fetch")
def data_fetch(
    from_dir: Annotated[
        Path | None,
        typer.Option(help="Copy the original CSVs from this folder instead of using Kaggle."),
    ] = None,
    force: Annotated[bool, typer.Option(help="Re-fetch even if verified files exist.")] = False,
) -> None:
    """Download (or copy) the competition files into data/raw and verify checksums."""
    from forecast_to_floor.data.acquire import DataFetchError, fetch

    raw_dir = get_settings().raw_dir
    try:
        source = fetch(raw_dir, from_dir=from_dir, force=force)
    except DataFetchError as exc:
        typer.secho(str(exc), fg=typer.colors.RED, err=True)
        raise typer.Exit(1) from exc
    typer.echo(f"Raw data ready in {raw_dir} (source: {source})")


if __name__ == "__main__":
    app()
