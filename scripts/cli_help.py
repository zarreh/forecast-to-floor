"""Capture the real ``f2f --help`` output of every command into ``docs/.snippets/cli/``.

The CLI reference page includes these files, so it can never drift from the code:

    uv run python scripts/cli_help.py          # or: make cli-docs
"""

from __future__ import annotations

import os
import re
from pathlib import Path

os.environ.update({"COLUMNS": "92", "NO_COLOR": "1", "TERM": "dumb"})

import typer
from typer.main import get_command
from typer.testing import CliRunner

from forecast_to_floor.cli import app

OUT = Path(__file__).resolve().parent.parent / "docs" / ".snippets" / "cli"
ANSI = re.compile(r"\x1b\[[0-9;]*m")


def commands(
    group: typer.Typer | None = None, prefix: tuple[str, ...] = ()
) -> list[tuple[str, ...]]:
    """All command paths, depth first (``('forecast', 'backtest')`` ...)."""
    click_group = get_command(app)
    found: list[tuple[str, ...]] = [()]

    def walk(cmd: object, path: tuple[str, ...]) -> None:
        sub = getattr(cmd, "commands", None)
        if not sub:
            return
        for name, child in sub.items():
            found.append((*path, name))
            walk(child, (*path, name))

    walk(click_group, prefix)
    return found


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    runner = CliRunner()
    for path in commands():
        result = runner.invoke(app, [*path, "--help"], terminal_width=92, prog_name="f2f")
        text = ANSI.sub("", result.output).rstrip() + "\n"
        text = "\n".join(line.rstrip() for line in text.splitlines()).strip("\n") + "\n"
        name = "-".join(("f2f", *path))
        (OUT / f"{name}.txt").write_text(text)
        print(f"  {name}")


if __name__ == "__main__":
    main()
