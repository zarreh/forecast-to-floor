"""Final forecast for the Kaggle test period and its (late) submission.

The selected setup (a single ``round:setup`` or a stored ensemble such as
``r5_ensembles:r5_gbm_tft_both``) is refitted on all history up to 2024-03-15 and forecasts the
397 test rows. Prediction bands come from the error model fitted on the same setup's backtests.
"""

from __future__ import annotations

import datetime as dt
import io
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy import Engine, Float, text
from sqlalchemy.dialects.postgresql import JSONB

from forecast_to_floor.forecast.backtest import fit_future
from forecast_to_floor.forecast.explain import (
    MemberExplanation,
    blend_label,
    combine,
    explain_member,
    store_explanation,
)
from forecast_to_floor.forecast.models import ModelSpec, build_factory
from forecast_to_floor.forecast.models.gbm import GBMForecaster
from forecast_to_floor.forecast.panel import Panel
from forecast_to_floor.forecast.store import load_predictions
from forecast_to_floor.forecast.uncertainty import ErrorModel, intervals
from forecast_to_floor.settings import PROJECT_ROOT, get_settings

SUBMISSION_DIR = PROJECT_ROOT / "artifacts" / "submissions"


def _run_row(engine: Engine, round_name: str, setup: str, split: str) -> dict[str, Any] | None:
    df = pd.read_sql(
        text(
            "SELECT spec, wmape_mean FROM forecast.backtest_run "
            "WHERE round = :r AND setup = :s AND split = :split"
        ),
        engine,
        params={"r": round_name, "s": setup, "split": split},
    )
    return (
        None if df.empty else {"spec": df["spec"].iloc[0], "wmape": float(df["wmape_mean"].iloc[0])}
    )


def resolve_members(engine: Engine, label: str) -> tuple[dict[str, float], dict[str, Any]]:
    """Members (``round:setup`` -> weight) and the stored spec of ``label``."""
    round_name, setup = label.split(":", 1)
    run = _run_row(engine, round_name, setup, "tuning")
    if run is None:
        raise ValueError(f"No tuning backtest stored for {label}")
    spec = run["spec"]
    if spec.get("type") == "ensemble":
        return {m: float(w) for m, w in spec["weights"].items()}, spec
    return {label: 1.0}, spec


def member_spec(engine: Engine, member: str) -> ModelSpec:
    round_name, setup = member.split(":", 1)
    run = _run_row(engine, round_name, setup, "tuning")
    if run is None:
        raise ValueError(f"No stored spec for member {member}")
    return ModelSpec.model_validate(run["spec"])


def backtest_predictions(engine: Engine, label: str) -> pd.DataFrame:
    """Tuning + confirm backtest predictions of ``label`` (used to fit the error model)."""
    round_name, setup = label.split(":", 1)
    parts = [
        load_predictions(engine, [setup], s, round_name=round_name) for s in ("tuning", "confirm")
    ]
    return pd.concat([p for p in parts if not p.empty], ignore_index=True)


def make_final_forecast(
    engine: Engine,
    label: str,
    run_name: str,
    n_scenarios: int = 500,
    seed: int = 0,
) -> pd.DataFrame:
    """Refit the selected setup on all history and forecast the Kaggle test rows.

    The tree members are explained as they are fitted (TreeSHAP, see
    :mod:`forecast_to_floor.forecast.explain`) and stored next to the forecast.

    Args:
        engine: Database engine.
        label: ``round:setup`` of a single model or an ensemble.
        run_name: Name stored in ``forecast.final_run``.
        n_scenarios: Scenarios sampled for the P10/P50/P90 bands.
        seed: Random seed of the scenarios.

    Returns:
        ``id, warehouse, date, horizon, yhat, p10, p50, p90`` per test row.
    """
    panel = Panel.from_db(engine)
    targets = pd.read_sql(
        "SELECT id, warehouse, date FROM core.forecast_target", engine, parse_dates=["date"]
    )
    weights, spec = resolve_members(engine, label)
    parts = []
    explained: list[tuple[MemberExplanation, float]] = []
    trees: dict[str, float] = {}
    others: list[str] = []
    for member, weight in weights.items():
        if weight <= 0:
            continue
        start = time.time()
        model, pred = fit_future(build_factory(member_spec(engine, member)), panel, targets)
        parts.append(pred.assign(yhat=pred["yhat"] * weight))
        if isinstance(model, GBMForecaster):
            explained.append((explain_member(model), weight))
            trees[member] = weight
        else:
            others.append(member_spec(engine, member).type)
        print(f"  {member:<40} weight {weight:.3f}  [{time.time() - start:.0f}s]")
    combined = (
        pd.concat(parts).groupby(["warehouse", "date", "horizon"])["yhat"].sum().reset_index()
    )
    combined["yhat"] = combined["yhat"] / sum(w for w in weights.values() if w > 0)

    error_model = ErrorModel.fit(backtest_predictions(engine, label))
    bands = intervals(error_model.sample(combined, n_scenarios, seed=seed), (0.1, 0.5, 0.9))
    out = (
        targets.merge(combined, on=["warehouse", "date"], how="left")
        .merge(bands, on=["warehouse", "date"], how="left")
        .sort_values(["warehouse", "date"])
        .reset_index(drop=True)
    )
    if out["yhat"].isna().any():
        raise RuntimeError("Final forecast is missing rows")

    round_name, setup = label.split(":", 1)
    tuning = _run_row(engine, round_name, setup, "tuning")
    confirm = _run_row(engine, round_name, setup, "confirm")
    run_row = pd.DataFrame(
        [
            {
                "run_name": run_name,
                "setup": label,
                "spec": {
                    **spec,
                    "members": weights,
                    "error_model": {
                        "common_sd": error_model.common_sd,
                        "specific_sd": error_model.specific_sd,
                        "common_mean": error_model.common_mean,
                    },
                },
                "cutoff": panel.orders["date"].max().date(),
                "tuning_wmape": tuning["wmape"] if tuning else None,
                "confirm_wmape": confirm["wmape"] if confirm else None,
                "kaggle_public_mape": None,
                "kaggle_private_mape": None,
                "created_at": dt.datetime.now(dt.UTC),
            }
        ]
    )
    rows = out.assign(run_name=run_name, date=out["date"].dt.date)[
        ["run_name", "warehouse", "date", "id", "horizon", "yhat", "p10", "p50", "p90"]
    ]
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM forecast.final_run WHERE run_name = :r"), {"r": run_name})
        run_row.to_sql(
            "final_run",
            conn,
            schema="forecast",
            if_exists="append",
            index=False,
            dtype={
                "spec": JSONB,
                "tuning_wmape": Float,
                "confirm_wmape": Float,
                "kaggle_public_mape": Float,
                "kaggle_private_mape": Float,
            },
        )
        rows.to_sql("final_forecast", conn, schema="forecast", if_exists="append", index=False)
    if explained:
        total = sum(w for w in weights.values() if w > 0)
        explanation = combine(explained, out[["warehouse", "date", "yhat"]], total)
        store_explanation(engine, run_name, explanation, trees, blend_label(others), refit=False)
    write_submission(out, run_name)
    return out


TREE_TYPES = ("lightgbm", "xgboost")


def explain_final_run(engine: Engine, run_name: str) -> dict[str, Any]:
    """Explain a stored final forecast by refitting its tree members (same data and seeds).

    The tree members are deterministic, so the refit reproduces the forecasts the run blended;
    the stored forecast, TFT members and staffing plans are left untouched.

    Returns:
        A summary: members, tree share, TreeSHAP local accuracy and the implied non-tree mean.
    """
    run = pd.read_sql(
        text("SELECT setup, cutoff FROM forecast.final_run WHERE run_name = :r"),
        engine,
        params={"r": run_name},
    )
    if run.empty:
        raise ValueError(f"No final run named {run_name!r}")
    panel = Panel.from_db(engine)
    cutoff = panel.orders["date"].max().date()
    if cutoff != run["cutoff"].iloc[0]:
        raise RuntimeError(
            f"The data now ends {cutoff}, the run was cut at {run['cutoff'].iloc[0]}"
        )
    targets = pd.read_sql(
        "SELECT id, warehouse, date FROM core.forecast_target", engine, parse_dates=["date"]
    )
    final = pd.read_sql(
        text("SELECT warehouse, date, yhat FROM forecast.final_forecast WHERE run_name = :r"),
        engine,
        params={"r": run_name},
        parse_dates=["date"],
    )
    weights, _ = resolve_members(engine, str(run["setup"].iloc[0]))
    weights = {m: w for m, w in weights.items() if w > 0}
    explained: list[tuple[MemberExplanation, float]] = []
    trees: dict[str, float] = {}
    others: list[str] = []
    for member, weight in weights.items():
        spec = member_spec(engine, member)
        if spec.type not in TREE_TYPES:
            others.append(spec.type)
            continue
        start = time.time()
        model, _ = fit_future(build_factory(spec), panel, targets)
        if not isinstance(model, GBMForecaster):
            raise TypeError(f"{member} is not a tree model")
        explained.append((explain_member(model), weight))
        trees[member] = weight
        print(f"  {member:<40} weight {weight:.3f}  [{time.time() - start:.0f}s]")
    explanation = combine(explained, final, sum(weights.values()))
    store_explanation(engine, run_name, explanation, trees, blend_label(others), refit=True)
    rows = explanation.rows
    share = explanation.tree_share
    implied = (rows["yhat"] - share * rows["trees_yhat"]) / (1 - share) if share < 1 else None
    return {
        "tree_members": trees,
        "tree_share": share,
        "blend": blend_label(others),
        "max_shap_error": explanation.max_error,
        "rows": len(rows),
        "implied_other_over_trees": (
            None if implied is None else (implied / rows["trees_yhat"]).describe().to_dict()
        ),
    }


def write_submission(forecast: pd.DataFrame, run_name: str) -> Path:
    SUBMISSION_DIR.mkdir(parents=True, exist_ok=True)
    path = SUBMISSION_DIR / f"{run_name}.csv"
    forecast[["id", "yhat"]].rename(columns={"yhat": "orders"}).to_csv(path, index=False)
    return path


def submit_to_kaggle(engine: Engine, run_name: str, wait_s: int = 600) -> dict[str, float | None]:
    """Late-submit the stored forecast and record the public/private MAPE (needs a Kaggle token)."""
    from forecast_to_floor.data.acquire import kaggle_credentials_available

    if not kaggle_credentials_available():
        raise RuntimeError("No Kaggle credentials; put kaggle.json in ~/.kaggle/")
    kaggle = shutil.which("kaggle")
    if kaggle is None:
        raise RuntimeError("kaggle CLI not found")
    path = SUBMISSION_DIR / f"{run_name}.csv"
    comp = get_settings().kaggle_competition
    message = f"forecast-to-floor {run_name}"
    subprocess.run(
        [kaggle, "competitions", "submit", "-c", comp, "-f", str(path), "-m", message],
        check=True,
    )
    deadline = time.time() + wait_s
    scores: dict[str, float | None] = {"public": None, "private": None}
    while time.time() < deadline:
        time.sleep(15)
        out = subprocess.run(
            [kaggle, "competitions", "submissions", "-c", comp, "--csv"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        subs = pd.read_csv(io.StringIO(out))
        mine = subs[subs["description"] == message]
        if not mine.empty and str(mine["status"].iloc[0]).lower().endswith("complete"):
            pub, priv = mine["publicScore"].iloc[0], mine["privateScore"].iloc[0]
            scores = {
                "public": float(pub) if pd.notna(pub) else None,
                "private": float(priv) if pd.notna(priv) else None,
            }
            break
    record_kaggle_score(engine, run_name, scores["public"], scores["private"])
    return scores


def record_kaggle_score(
    engine: Engine, run_name: str, public: float | None, private: float | None
) -> None:
    with engine.begin() as conn:
        conn.execute(
            text(
                "UPDATE forecast.final_run SET kaggle_public_mape = :pub, "
                "kaggle_private_mape = :priv WHERE run_name = :r"
            ),
            {"pub": public, "priv": private, "r": run_name},
        )
