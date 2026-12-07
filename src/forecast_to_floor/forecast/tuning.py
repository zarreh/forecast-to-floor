"""Hyper-parameter search with Optuna on the tuning origins only.

Each trial runs the rolling-origin backtest origin by origin and reports the running mean WMAPE,
so a median pruner can stop clearly worse trials early. The best setup is written to an
experiment file (``configs/experiments/r3_tuned_<engine>.yaml``) that re-runs it through the
normal experiment pipeline on tuning and confirm origins.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import numpy as np
import optuna
import yaml

from forecast_to_floor.forecast import metrics
from forecast_to_floor.forecast.backtest import BacktestConfig, run_origin
from forecast_to_floor.forecast.models import ModelSpec, build_factory
from forecast_to_floor.forecast.panel import Panel

log = logging.getLogger(__name__)


def suggest_lightgbm(trial: optuna.trial.BaseTrial) -> tuple[dict[str, Any], dict[str, Any]]:
    params = {
        "learning_rate": trial.suggest_float("learning_rate", 0.01, 0.1, log=True),
        "n_estimators": trial.suggest_int("n_estimators", 300, 3000, step=100),
        "num_leaves": trial.suggest_int("num_leaves", 15, 255, log=True),
        "min_child_samples": trial.suggest_int("min_child_samples", 20, 1000, log=True),
        "subsample": trial.suggest_float("subsample", 0.5, 1.0),
        "colsample_bytree": trial.suggest_float("colsample_bytree", 0.3, 1.0),
        "reg_lambda": trial.suggest_float("reg_lambda", 1e-3, 30.0, log=True),
        "objective": trial.suggest_categorical("objective", ["l2", "l1", "huber"]),
        "weight_by_level": trial.suggest_categorical("weight_by_level", [False, True]),
    }
    if params["objective"] == "huber":
        params["alpha"] = trial.suggest_float("huber_alpha", 0.02, 0.3, log=True)
    return params, _suggest_features(trial)


def suggest_xgboost(trial: optuna.trial.BaseTrial) -> tuple[dict[str, Any], dict[str, Any]]:
    params = {
        "learning_rate": trial.suggest_float("learning_rate", 0.01, 0.1, log=True),
        "n_estimators": trial.suggest_int("n_estimators", 300, 3000, step=100),
        "max_depth": trial.suggest_int("max_depth", 3, 10),
        "min_child_weight": trial.suggest_float("min_child_weight", 1.0, 300.0, log=True),
        "subsample": trial.suggest_float("subsample", 0.5, 1.0),
        "colsample_bytree": trial.suggest_float("colsample_bytree", 0.3, 1.0),
        "reg_lambda": trial.suggest_float("reg_lambda", 1e-3, 30.0, log=True),
        "reg_alpha": trial.suggest_float("reg_alpha", 1e-4, 10.0, log=True),
        "objective": trial.suggest_categorical(
            "objective", ["reg:squarederror", "reg:absoluteerror", "reg:pseudohubererror"]
        ),
        "weight_by_level": trial.suggest_categorical("weight_by_level", [False, True]),
    }
    return params, _suggest_features(trial)


def _suggest_features(trial: optuna.trial.BaseTrial) -> dict[str, Any]:
    halflife = trial.suggest_categorical("recency_halflife_days", [0, 180, 365, 730])
    return {
        "target": trial.suggest_categorical("target", ["ratio", "log_ratio"]),
        "recency_halflife_days": halflife or None,
        "origin_stride": trial.suggest_categorical("origin_stride", [3, 5, 7, 10]),
        "level_window": trial.suggest_categorical("level_window", [14, 21, 28]),
    }


SEARCH_SPACES = {"lightgbm": suggest_lightgbm, "xgboost": suggest_xgboost}


def tune(
    engine_name: str,
    panel: Panel,
    cfg: BacktestConfig,
    n_trials: int,
    storage: str | None,
    study_name: str,
    base_features: dict[str, Any] | None = None,
    seed: int = 42,
) -> optuna.Study:
    suggest = SEARCH_SPACES[engine_name]
    origins = cfg.origins("tuning")

    def objective(trial: optuna.Trial) -> float:
        params, features = suggest(trial)
        spec = ModelSpec(
            type=engine_name,
            params=params,
            features={**(base_features or {}), **features},
        )
        factory = build_factory(spec)
        scores = []
        for step, (origin, split) in enumerate(origins):
            pred, _ = run_origin(factory, panel, origin, split, cfg)
            scores.append(metrics.wmape(pred["y"], pred["yhat"]))
            trial.report(float(np.mean(scores)), step)
            if trial.should_prune():
                raise optuna.TrialPruned()
        trial.set_user_attr("wmape_std", float(np.std(scores)))
        return float(np.mean(scores))

    study = optuna.create_study(
        study_name=study_name,
        storage=storage,
        load_if_exists=True,
        direction="minimize",
        sampler=optuna.samplers.TPESampler(seed=seed, n_startup_trials=10),
        pruner=optuna.pruners.MedianPruner(n_startup_trials=8, n_warmup_steps=3),
    )
    study.optimize(objective, n_trials=n_trials, gc_after_trial=True)
    return study


def best_spec(study: optuna.Study, engine_name: str) -> dict[str, Any]:
    """Rebuild the ModelSpec dict of the best trial."""
    trial = study.best_trial
    rebuilt = optuna.trial.FixedTrial(trial.params)
    params, features = SEARCH_SPACES[engine_name](rebuilt)
    return {
        "name": f"{engine_name}_tuned",
        "type": engine_name,
        "params": params,
        "features": features,
    }


def write_experiment(
    path: Path, engine_name: str, spec: dict[str, Any], study: optuna.Study
) -> None:
    doc = {
        "round": f"r3_tuned_{engine_name}",
        "description": (
            f"Round 3: best {engine_name} setup from Optuna study '{study.study_name}' "
            f"({len(study.trials)} trials, tuning WMAPE {study.best_value:.4f})."
        ),
        "split": "tuning",
        "setups": [spec],
    }
    path.write_text(yaml.safe_dump(doc, sort_keys=False))
