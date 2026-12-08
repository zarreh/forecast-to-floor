import pytest
from typer.testing import CliRunner

from forecast_to_floor import __version__
from forecast_to_floor.cli import app


def test_version_command() -> None:
    result = CliRunner().invoke(app, ["version"])
    assert result.exit_code == 0
    assert __version__ in result.stdout


def _patch_submit(monkeypatch: pytest.MonkeyPatch, latest: dict[str, str] | None) -> list[str]:
    recorded: list[str] = []
    monkeypatch.setattr("forecast_to_floor.db.engine.get_engine", lambda: object())
    monkeypatch.setattr("forecast_to_floor.repository.final_run", lambda engine: latest)
    monkeypatch.setattr(
        "forecast_to_floor.forecast.final.record_kaggle_score",
        lambda engine, run_name, public, private: recorded.append(run_name),
    )
    return recorded


def test_submit_defaults_to_latest_final_run(monkeypatch: pytest.MonkeyPatch) -> None:
    recorded = _patch_submit(monkeypatch, {"run_name": "final_v2"})
    result = CliRunner().invoke(app, ["forecast", "submit", "--public", "0.05"])
    assert result.exit_code == 0, result.output
    assert recorded == ["final_v2"]


def test_submit_without_final_run_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    recorded = _patch_submit(monkeypatch, None)
    result = CliRunner().invoke(app, ["forecast", "submit", "--public", "0.05"])
    assert result.exit_code != 0
    assert recorded == []
