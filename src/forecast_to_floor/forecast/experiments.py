"""Experiment rounds: run a list of setups through the backtester, track and store results.

An experiment file (``configs/experiments/*.yaml``) looks like::

    round: r1_families
    description: Model families with default settings
    split: tuning
    base:                     # optional, deep-merged into every setup
      features: {origin_stride: 3}
    setups:
      - {name: lgbm, type: lightgbm}
      - {name: arima, type: arima, n_jobs: 7}

Each setup becomes one MLflow parent run (child run per origin) and one row in
``forecast.backtest_run``; predictions, breakdowns and feature importance go along with it.
"""

from __future__ import annotations

import copy
import json
import logging
import os
import tempfile
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd
import yaml
from sqlalchemy import Engine

from forecast_to_floor.forecast import metrics
from forecast_to_floor.forecast.backtest import BacktestConfig, Split, run_backtest_detailed
from forecast_to_floor.forecast.models import ModelSpec, build_factory
from forecast_to_floor.forecast.panel import Panel
from forecast_to_floor.forecast.store import BREAKDOWNS, save_backtest

log = logging.getLogger(__name__)
MLFLOW_EXPERIMENT_PREFIX = "forecast-to-floor"


@dataclass(frozen=True)
class Setup:
    spec: ModelSpec
    n_jobs: int = 1


@dataclass(frozen=True)
class Experiment:
    round: str
    description: str
    split: Split
    setups: list[Setup]

    @classmethod
    def from_yaml(cls, path: Path) -> Experiment:
        raw = yaml.safe_load(path.read_text())
        base = raw.get("base", {})
        setups = []
        for entry in raw["setups"]:
            merged = deep_merge(base, entry)
            n_jobs = int(merged.pop("n_jobs", 1))
            setups.append(Setup(spec=ModelSpec.model_validate(merged), n_jobs=n_jobs))
        names = [s.spec.label for s in setups]
        if len(names) != len(set(names)):
            raise ValueError(f"Setup names must be unique in {path}")
        return cls(
            round=raw["round"],
            description=raw.get("description", ""),
            split=raw.get("split", "tuning"),
            setups=setups,
        )


def deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = deep_merge(out[key], value)
        else:
            out[key] = copy.deepcopy(value)
    return out


def flatten(d: dict[str, Any], prefix: str = "") -> dict[str, str]:
    out: dict[str, str] = {}
    for k, v in d.items():
        key = f"{prefix}{k}"
        if isinstance(v, dict):
            out.update(flatten(v, f"{key}."))
        else:
            out[key] = json.dumps(v) if isinstance(v, list | tuple) else str(v)
    return out


@dataclass(frozen=True)
class SetupResult:
    setup: str
    run_id: str
    summary: dict[str, float]
    predictions: pd.DataFrame
    breakdowns: dict[str, pd.DataFrame]
    importance: pd.Series | None
    duration_s: float


def evaluate_setup(
    setup: Setup, panel: Panel, cfg: BacktestConfig, split: Split
) -> tuple[pd.DataFrame, pd.Series | None, float]:
    start = time.time()
    result = run_backtest_detailed(
        build_factory(setup.spec), panel, cfg, split=split, n_jobs=setup.n_jobs
    )
    importance = None
    if result.importance is not None:
        importance = (
            result.importance.groupby("feature")["importance"].mean().sort_values(ascending=False)
        )
    return result.predictions, importance, time.time() - start


def record_result(
    *,
    round_name: str,
    description: str,
    label: str,
    model_type: str,
    split: str,
    spec: dict[str, Any],
    pred: pd.DataFrame,
    importance: pd.Series | None,
    duration: float,
    engine: Engine | None,
    use_mlflow: bool,
) -> SetupResult:
    """Score predictions (with breakdown columns) and log them to MLflow and Postgres."""
    breakdowns = {b: metrics.breakdown(pred, b) for b in BREAKDOWNS if b in pred}
    summary = metrics.summarize(pred)
    run_id = (
        _log_mlflow(
            round_name,
            description,
            label,
            model_type,
            split,
            spec,
            pred,
            breakdowns,
            summary,
            importance,
            duration,
        )
        if use_mlflow
        else uuid.uuid4().hex
    )
    if engine is not None:
        save_backtest(
            engine,
            run_id=run_id,
            round_name=round_name,
            setup=label,
            model_type=model_type,
            split=split,
            spec=spec,
            summary=summary,
            predictions=pred,
            breakdowns=breakdowns,
            importance=importance,
            duration_s=duration,
        )
    return SetupResult(label, run_id, summary, pred, breakdowns, importance, duration)


def run_experiment(
    exp: Experiment,
    panel: Panel,
    cfg: BacktestConfig,
    engine: Engine | None,
    split: Split | None = None,
    only: list[str] | None = None,
    use_mlflow: bool = True,
) -> list[SetupResult]:
    split = split or exp.split
    results = []
    for setup in exp.setups:
        if only and setup.spec.label not in only:
            continue
        log.info("Running %s / %s on %s origins", exp.round, setup.spec.label, split)
        pred, importance, duration = evaluate_setup(setup, panel, cfg, split)
        results.append(
            record_result(
                round_name=exp.round,
                description=exp.description,
                label=setup.spec.label,
                model_type=setup.spec.type,
                split=split,
                spec=setup.spec.model_dump(mode="json"),
                pred=pred,
                importance=importance,
                duration=duration,
                engine=engine,
                use_mlflow=use_mlflow,
            )
        )
    return results


def _log_mlflow(
    round_name: str,
    description: str,
    label: str,
    model_type: str,
    split: str,
    spec: dict[str, Any],
    pred: pd.DataFrame,
    breakdowns: dict[str, pd.DataFrame],
    summary: dict[str, float],
    importance: pd.Series | None,
    duration: float,
) -> str:
    os.environ.setdefault("MLFLOW_SUPPRESS_PRINTING_URL_TO_STDOUT", "true")
    os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
    import mlflow

    from forecast_to_floor.settings import get_settings

    mlflow.set_tracking_uri(get_settings().mlflow_tracking_uri)
    mlflow.set_experiment(f"{MLFLOW_EXPERIMENT_PREFIX}/{round_name}")
    with mlflow.start_run(run_name=f"{label} [{split}]") as parent:
        mlflow.set_tags(
            {"round": round_name, "setup": label, "model_type": model_type, "split": split}
        )
        if description:
            mlflow.set_tag("mlflow.note.content", description)
        mlflow.log_params(flatten(spec))
        mlflow.log_metrics({**summary, "duration_s": duration})
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name, frame in breakdowns.items():
                frame.to_csv(folder / f"breakdown_{name}.csv", index=False)
            if importance is not None:
                importance.rename("importance").to_csv(folder / "feature_importance.csv")
            (folder / "spec.yaml").write_text(yaml.safe_dump(spec))
            mlflow.log_artifacts(str(folder))
        for _, grp in pred.groupby("origin"):
            day = grp["origin"].iloc[0].date().isoformat()
            with mlflow.start_run(run_name=f"origin {day}", nested=True):
                mlflow.set_tags({"origin": day, "split": grp["split"].iloc[0]})
                score = metrics.score(grp)
                mlflow.log_metrics({k: v for k, v in score.items()})
        return str(parent.info.run_id)
