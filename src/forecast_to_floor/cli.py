"""Command-line entry point: ``uv run f2f --help``."""

from __future__ import annotations

import typer

from forecast_to_floor import __version__

app = typer.Typer(help="Forecast-to-Floor command line.", no_args_is_help=True)


@app.callback()
def main() -> None:
    """Forecast-to-Floor command line."""


@app.command()
def version() -> None:
    """Print the package version."""
    typer.echo(__version__)


if __name__ == "__main__":
    app()
