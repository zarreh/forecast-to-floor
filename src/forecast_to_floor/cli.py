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
forecast_app = typer.Typer(help="Forecast experiments.", no_args_is_help=True)
app.add_typer(forecast_app, name="forecast")
optim_app = typer.Typer(help="Staffing optimisation.", no_args_is_help=True)
app.add_typer(optim_app, name="optim")
agent_app = typer.Typer(help="The AI analyst's stored conversations.", no_args_is_help=True)
app.add_typer(agent_app, name="agent")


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


@forecast_app.command("backtest")
def forecast_backtest(
    experiment: Annotated[Path, typer.Argument(help="Experiment YAML in configs/experiments/")],
    split: Annotated[
        str | None, typer.Option(help="tuning, confirm or all (default: from the file)")
    ] = None,
    only: Annotated[list[str] | None, typer.Option(help="Run only these setup names")] = None,
    mlflow: Annotated[bool, typer.Option(help="Log runs to MLflow")] = True,
    store: Annotated[bool, typer.Option(help="Save results to Postgres")] = True,
) -> None:
    """Run every setup of an experiment round through the rolling-origin backtest."""
    import logging

    from forecast_to_floor.db.engine import get_engine
    from forecast_to_floor.forecast.backtest import BacktestConfig
    from forecast_to_floor.forecast.experiments import Experiment, run_experiment
    from forecast_to_floor.forecast.panel import Panel

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    exp = Experiment.from_yaml(experiment)
    engine = get_engine()
    results = run_experiment(
        exp,
        Panel.from_db(engine),
        BacktestConfig.from_yaml(),
        engine if store else None,
        split=split,  # type: ignore[arg-type]
        only=only,
        use_mlflow=mlflow,
    )
    for r in sorted(results, key=lambda r: r.summary["wmape_mean"]):
        s = r.summary
        typer.echo(
            f"{r.setup:<36} wmape {s['wmape_mean']:.4f} ± {s['wmape_std']:.4f}  "
            f"worst {s['wmape_worst']:.4f}  bias {s['bias_mean']:+.4f}  [{r.duration_s:.0f}s]"
        )


@forecast_app.command("tune")
def forecast_tune(
    engine_name: Annotated[str, typer.Argument(help="lightgbm or xgboost")],
    trials: Annotated[int, typer.Option(help="Number of Optuna trials")] = 40,
    study: Annotated[str | None, typer.Option(help="Study name (resumes if it exists)")] = None,
    base_features: Annotated[
        str | None,
        typer.Option(help="Fixed feature settings as JSON, e.g. '{\"origin_stride\": 2}'"),
    ] = None,
) -> None:
    """Tune on the tuning origins; writes configs/experiments/r3_tuned_<engine>.yaml."""
    import json
    import logging

    from forecast_to_floor.db.engine import get_engine
    from forecast_to_floor.forecast.backtest import BacktestConfig
    from forecast_to_floor.forecast.panel import Panel
    from forecast_to_floor.forecast.tuning import best_spec, tune, write_experiment
    from forecast_to_floor.settings import PROJECT_ROOT

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    result = tune(
        engine_name,
        Panel.from_db(get_engine()),
        BacktestConfig.from_yaml(),
        n_trials=trials,
        storage=get_settings().optuna_storage_url,
        study_name=study or f"{engine_name}_v1",
        base_features=json.loads(base_features) if base_features else None,
    )
    spec = best_spec(result, engine_name)
    if base_features:
        spec["features"] = {**json.loads(base_features), **spec["features"]}
    path = PROJECT_ROOT / "configs" / "experiments" / f"r3_tuned_{engine_name}.yaml"
    write_experiment(path, engine_name, spec, result)
    typer.echo(f"Best tuning WMAPE {result.best_value:.4f}; wrote {path}")


@forecast_app.command("ensemble")
def forecast_ensemble(
    name: Annotated[str, typer.Argument(help="Name of the ensemble setup")],
    member: Annotated[list[str], typer.Option(help="Member as round:setup (repeat)")],
    method: Annotated[
        str, typer.Option(help="mean, family_mean, inverse_wmape or optimized")
    ] = "optimized",
    round_name: Annotated[str, typer.Option("--round")] = "r4_ensembles",
    mlflow: Annotated[bool, typer.Option(help="Log runs to MLflow")] = True,
) -> None:
    """Combine stored backtests; tuning is scored leave-one-origin-out."""
    from forecast_to_floor.db.engine import get_engine
    from forecast_to_floor.forecast.ensemble import run_ensemble
    from forecast_to_floor.forecast.panel import Panel

    engine = get_engine()
    summaries = run_ensemble(
        engine,
        Panel.from_db(engine).calendar,
        name,
        member,
        method,  # type: ignore[arg-type]
        round_name=round_name,
        use_mlflow=mlflow,
    )
    for split, s in summaries.items():
        typer.echo(
            f"{name} [{split}] wmape {s['wmape_mean']:.4f} ± {s['wmape_std']:.4f}  "
            f"worst {s['wmape_worst']:.4f}  bias {s['bias_mean']:+.4f}"
        )


@forecast_app.command("final")
def forecast_final(
    setup: Annotated[str, typer.Argument(help="round:setup of a single model or an ensemble")],
    run_name: Annotated[str, typer.Option(help="Name of the final run")] = "final",
) -> None:
    """Refit the selected setup on all history, forecast the Kaggle test period, explain it."""
    from forecast_to_floor.db.engine import get_engine
    from forecast_to_floor.forecast.final import SUBMISSION_DIR, make_final_forecast

    out = make_final_forecast(get_engine(), setup, run_name)
    totals = out.groupby("warehouse")[["yhat", "p10", "p90"]].sum().round(0)
    typer.echo(totals.to_string())
    typer.echo(f"Submission file: {SUBMISSION_DIR / (run_name + '.csv')}")


@forecast_app.command("submit")
def forecast_submit(
    run_name: Annotated[
        str | None, typer.Option(help="Final run to submit (default: the latest)")
    ] = None,
    public: Annotated[float | None, typer.Option(help="Record a known public MAPE instead")] = None,
    private: Annotated[
        float | None, typer.Option(help="Record a known private MAPE instead")
    ] = None,
) -> None:
    """Late-submit to Kaggle and store the score (or record scores from a manual upload)."""
    from forecast_to_floor.db.engine import get_engine
    from forecast_to_floor.forecast.final import record_kaggle_score, submit_to_kaggle
    from forecast_to_floor.repository import final_run

    engine = get_engine()
    if run_name is None:
        latest = final_run(engine)
        if latest is None:
            raise typer.BadParameter("No final run stored; run `f2f forecast final` first.")
        run_name = str(latest["run_name"])
    if public is not None or private is not None:
        record_kaggle_score(engine, run_name, public, private)
        typer.echo(f"Recorded public={public} private={private}")
        return
    scores = submit_to_kaggle(engine, run_name)
    typer.echo(f"Kaggle MAPE: public={scores['public']} private={scores['private']}")


@forecast_app.command("explain")
def forecast_explain(
    run_name: Annotated[
        str | None, typer.Option(help="Final run to explain (default: the latest)")
    ] = None,
) -> None:
    """Explain a stored final forecast with TreeSHAP (refits its tree members only).

    New runs from `f2f forecast final` are explained as they are made; use this for older runs.
    """
    from forecast_to_floor.db.engine import get_engine
    from forecast_to_floor.forecast.final import explain_final_run
    from forecast_to_floor.repository import final_run

    engine = get_engine()
    if run_name is None:
        latest = final_run(engine)
        if latest is None:
            raise typer.BadParameter("No final run stored; run `f2f forecast final` first.")
        run_name = str(latest["run_name"])
    summary = explain_final_run(engine, run_name)
    typer.echo(
        f"Explained {summary['rows']} rows of {run_name}: tree members carry "
        f"{summary['tree_share']:.0%} of the ensemble, blend = {summary['blend'] or 'none'}, "
        f"largest TreeSHAP gap {summary['max_shap_error']:.1g}"
    )
    ratio = summary["implied_other_over_trees"]
    if ratio is not None:
        typer.echo(
            f"Implied {summary['blend']} forecast / tree forecast: median {ratio['50%']:.3f}, "
            f"range {ratio['min']:.3f} to {ratio['max']:.3f}"
        )


@forecast_app.command("leaderboard")
def forecast_leaderboard(
    round_name: Annotated[str | None, typer.Option("--round", help="Filter by round")] = None,
    split: Annotated[str, typer.Option(help="tuning, confirm or all")] = "tuning",
) -> None:
    """Print stored backtest results ranked by mean WMAPE across origins."""
    from forecast_to_floor.db.engine import get_engine
    from forecast_to_floor.forecast.store import load_runs

    runs = load_runs(get_engine(), round_name)
    runs = runs[runs["split"] == split]
    cols = ["round", "setup", "wmape_mean", "wmape_std", "wmape_worst", "bias_mean", "mape_mean"]
    typer.echo(runs[cols].round(4).to_string(index=False))


@optim_app.command("params")
def optim_params(
    days: Annotated[int, typer.Option(help="Size capacities on the last N days")] = 90,
) -> None:
    """Generate synthetic operations parameters from configs/optim.yaml and save them."""
    import pandas as pd
    from sqlalchemy import text

    from forecast_to_floor.db.engine import get_engine
    from forecast_to_floor.optim.params import generate
    from forecast_to_floor.optim.store import save_params

    engine = get_engine()
    orders = pd.read_sql(
        text(
            "SELECT warehouse, date, orders FROM core.daily_orders "
            "WHERE date > (SELECT max(date) FROM core.daily_orders) - make_interval(days => :d)"
        ),
        engine,
        params={"d": days},
    )
    params = generate(orders)
    save_params(engine, params)
    typer.echo(params.warehouses.to_string(index=False))


@optim_app.command("study")
def optim_study(
    name: Annotated[str, typer.Option(help="Study name, e.g. test_period or bt_2024-01-14")],
    origin: Annotated[
        str | None,
        typer.Option(help="Backtest origin (YYYY-MM-DD); omit to plan the Kaggle test period"),
    ] = None,
    setup: Annotated[
        str | None, typer.Option(help="round:setup whose forecasts to plan from (default: final)")
    ] = None,
    n_scenarios: Annotated[int, typer.Option(help="Scenarios in the stochastic plan")] = 30,
    n_eval: Annotated[int, typer.Option(help="Out-of-sample evaluation scenarios")] = 200,
) -> None:
    """Deterministic vs stochastic staffing plans, evaluated out of sample (and on actuals)."""
    import logging

    import pandas as pd

    from forecast_to_floor import repository as repo
    from forecast_to_floor.db.engine import get_engine
    from forecast_to_floor.forecast.final import backtest_predictions
    from forecast_to_floor.forecast.uncertainty import ErrorModel
    from forecast_to_floor.optim.pipeline import run_study, vss_table
    from forecast_to_floor.optim.store import load_params

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    engine = get_engine()
    final = repo.final_run(engine)
    label = setup or (final["setup"] if final else None)
    if label is None:
        raise typer.BadParameter("No final run yet; pass --setup")
    history = backtest_predictions(engine, label)
    actual = None
    if origin is None:
        forecast = repo.final_forecast(engine)[["warehouse", "date", "horizon", "yhat"]]
        forecast["date"] = pd.to_datetime(forecast["date"])
        cutoff = pd.Timestamp(str(final["cutoff"])) if final else forecast["date"].min()
        errors = history
    else:
        cutoff = pd.Timestamp(origin)
        window = history[history["origin"] == cutoff]
        if window.empty:
            raise typer.BadParameter(f"{label} has no backtest at origin {origin}")
        forecast = window[["warehouse", "date", "horizon", "yhat"]]
        actual = window.rename(columns={"y": "orders"})[["warehouse", "date", "orders"]]
        # Only errors from windows that had ended by this origin (no look-ahead).
        errors = history[history["origin"] + pd.Timedelta(days=61) <= cutoff]
    result = run_study(
        study=name,
        origin=cutoff,
        forecast=forecast,
        error_model=ErrorModel.fit(errors),
        params=load_params(engine),
        actual=actual,
        n_scenarios=n_scenarios,
        n_eval=n_eval,
        engine=engine,
    )
    for kind, plan in result.plans.items():
        typer.echo(
            f"{kind:<14} headcount {plan.roster['workers'].sum():>5}  "
            f"expected cost {plan.costs['total']:>12,.0f}  ({plan.solve_seconds:.0f}s)"
        )
    typer.echo(vss_table(result.evaluations).round(4).to_string())


@agent_app.command("prune-threads")
def agent_prune_threads(
    days: Annotated[
        int | None,
        typer.Option(help="Delete conversations idle for more than N days (default: retention)"),
    ] = None,
    dry_run: Annotated[bool, typer.Option(help="Only count them")] = False,
) -> None:
    """Delete stale conversations (the server also does this hourly)."""
    import psycopg
    from langgraph.checkpoint.postgres import PostgresSaver

    from forecast_to_floor.agent.threads import stale_threads

    s = get_settings()
    keep = s.thread_retention_days if days is None else days
    if keep <= 0:
        raise typer.BadParameter("Retention is off (0 days); pass --days N")
    url = s.database_url.replace("postgresql+psycopg://", "postgresql://", 1)
    with psycopg.connect(url, autocommit=True, options="-c search_path=app") as conn:
        stale = stale_threads(conn, keep)
        if not dry_run:
            saver = PostgresSaver(conn)  # type: ignore[arg-type]
            for thread_id in stale:
                saver.delete_thread(thread_id)
    verb = "Would delete" if dry_run else "Deleted"
    typer.echo(f"{verb} {len(stale)} conversation(s) idle for more than {keep} day(s).")


if __name__ == "__main__":
    app()
