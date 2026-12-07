from pathlib import Path

import optuna
import pandas as pd

from forecast_to_floor.forecast.backtest import BacktestConfig
from forecast_to_floor.forecast.experiments import Experiment
from forecast_to_floor.forecast.panel import Panel
from forecast_to_floor.forecast.tuning import best_spec, tune, write_experiment


def test_tune_writes_a_runnable_experiment(panel: Panel, tmp_path: Path) -> None:
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    cfg = BacktestConfig(28, 90, (pd.Timestamp("2023-09-30"),), ())
    study = tune(
        "lightgbm",
        panel,
        cfg,
        n_trials=2,
        storage=None,
        study_name="t",
        base_features={"horizon_days": 28, "origin_stride": 14},
    )
    spec = best_spec(study, "lightgbm")
    assert spec["type"] == "lightgbm" and "learning_rate" in spec["params"]
    path = tmp_path / "r3.yaml"
    write_experiment(path, "lightgbm", spec, study)
    exp = Experiment.from_yaml(path)
    assert exp.setups[0].spec.params == spec["params"]
