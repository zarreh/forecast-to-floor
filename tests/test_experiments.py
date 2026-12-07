from pathlib import Path

import pandas as pd
import pytest

from forecast_to_floor.forecast.backtest import BacktestConfig
from forecast_to_floor.forecast.experiments import Experiment, deep_merge, run_experiment
from forecast_to_floor.forecast.panel import Panel
from forecast_to_floor.settings import PROJECT_ROOT

EXPERIMENT_YAML = """
round: test_round
split: tuning
base:
  type: lightgbm
  params: {n_estimators: 30, n_jobs: 2}
  features: {horizon_days: 28, origin_stride: 7}
setups:
  - name: a
  - name: b
    params: {num_leaves: 7}
    features: {groups: [calendar, history, static]}
"""


def test_deep_merge_keeps_base_keys() -> None:
    merged = deep_merge({"params": {"a": 1, "b": 2}}, {"params": {"b": 3}})
    assert merged == {"params": {"a": 1, "b": 3}}


def test_experiment_from_yaml_merges_base(tmp_path: Path) -> None:
    path = tmp_path / "exp.yaml"
    path.write_text(EXPERIMENT_YAML)
    exp = Experiment.from_yaml(path)
    a, b = (s.spec for s in exp.setups)
    assert a.params == {"n_estimators": 30, "n_jobs": 2}
    assert b.params == {"n_estimators": 30, "n_jobs": 2, "num_leaves": 7}
    assert b.features.horizon_days == 28 and b.features.groups == ("calendar", "history", "static")


def test_experiment_rejects_duplicate_names(tmp_path: Path) -> None:
    path = tmp_path / "exp.yaml"
    path.write_text(
        "round: r\nsetups:\n  - {name: x, type: lightgbm}\n  - {name: x, type: xgboost}\n"
    )
    with pytest.raises(ValueError, match="unique"):
        Experiment.from_yaml(path)


def test_run_experiment_without_tracking(tmp_path: Path, panel: Panel) -> None:
    path = tmp_path / "exp.yaml"
    path.write_text(EXPERIMENT_YAML)
    cfg = BacktestConfig(28, 90, (pd.Timestamp("2023-09-30"),), ())
    results = run_experiment(Experiment.from_yaml(path), panel, cfg, engine=None, use_mlflow=False)
    assert [r.setup for r in results] == ["a", "b"]
    assert results[0].importance is not None
    assert set(results[0].breakdowns) >= {"origin", "warehouse", "day_type"}


@pytest.mark.parametrize("path", sorted((PROJECT_ROOT / "configs" / "experiments").glob("*.yaml")))
def test_committed_experiment_files_parse(path: Path) -> None:
    assert Experiment.from_yaml(path).setups
