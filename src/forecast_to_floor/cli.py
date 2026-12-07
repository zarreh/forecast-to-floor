"""Command-line entry point: ``uv run f2f --help``."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from forecast_to_floor import __version__
from forecast_to_floor.settings import get_settings

app = typer.Typer(help="Forecast-to-Floor command line.", no_args_is_help=True)
data_app = typer.Typer(help="Raw data acquisition.", no_args_is_help=True)
db_app = typer.Typer(help="Database migrations and loading.", no_args_is_help=True)
app.add_typer(data_app, name="data")
app.add_typer(db_app, name="db")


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


@db_app.command("migrate")
def db_migrate(revision: str = "head") -> None:
    """Apply Alembic migrations (creates schemas and tables)."""
    from alembic import command
    from alembic.config import Config

    from forecast_to_floor.settings import PROJECT_ROOT

    cfg = Config()
    cfg.set_main_option(
        "script_location", str(PROJECT_ROOT / "src" / "forecast_to_floor" / "db" / "migrations")
    )
    cfg.set_main_option("sqlalchemy.url", get_settings().database_url)
    command.upgrade(cfg, revision)
    typer.echo(f"Database migrated to {revision}")


@db_app.command("load")
def db_load() -> None:
    """Load data/raw CSVs into the raw and core schemas (idempotent)."""
    from forecast_to_floor.data.load import load
    from forecast_to_floor.db.engine import get_engine

    counts = load(get_engine(), get_settings().raw_dir)
    for table, n in counts.items():
        typer.echo(f"{table:<28} {n:>7,} rows")


if __name__ == "__main__":
    app()
