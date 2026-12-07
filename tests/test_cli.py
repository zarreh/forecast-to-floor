from typer.testing import CliRunner

from forecast_to_floor import __version__
from forecast_to_floor.cli import app


def test_version_command() -> None:
    result = CliRunner().invoke(app, ["version"])
    assert result.exit_code == 0
    assert __version__ in result.stdout
