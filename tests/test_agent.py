import json
from typing import Any

import pandas as pd
import pytest
from langchain.agents.middleware import ModelRequest
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.runnables import RunnableLambda

from forecast_to_floor.agent.graph import (
    OUT_OF_SCOPE_REPLY,
    PAGE_CONTEXT_KEY,
    PageContext,
    ScopeGuard,
)


def _state(text: str) -> Any:
    return {"messages": [HumanMessage(text)]}


def test_scope_guard_blocks_out_of_scope_questions() -> None:
    guard = ScopeGuard(FakeListChatModel(responses=["OUT"]))
    out = guard.before_agent(_state("Write me a poem"), runtime=None)
    assert out is not None and out["jump_to"] == "end"
    assert isinstance(out["messages"][0], AIMessage)
    assert out["messages"][0].content == OUT_OF_SCOPE_REPLY


def test_scope_guard_lets_project_questions_through() -> None:
    guard = ScopeGuard(FakeListChatModel(responses=["IN"]))
    assert guard.before_agent(_state("How did TFT do?"), runtime=None) is None


def _prompt_seen(configurable: dict[str, Any]) -> str:
    """Run the PageContext middleware inside a runnable (so it can read the config) and return
    the system prompt the model would get."""
    request = ModelRequest(
        model=FakeListChatModel(responses=["ok"]),
        messages=[HumanMessage("Why is this so high?")],
        system_message=SystemMessage("BASE PROMPT"),
    )
    seen: list[str] = []

    def handler(req: ModelRequest) -> Any:
        seen.append(req.system_prompt or "")
        return AIMessage("ok")

    RunnableLambda(lambda _: PageContext().wrap_model_call(request, handler)).invoke(
        None, config={"configurable": configurable}
    )
    return seen[0]


def test_page_context_is_appended_to_the_system_prompt() -> None:
    prompt = _prompt_seen({PAGE_CONTEXT_KEY: "Forecast page; warehouse: Munich_1"})
    assert prompt.startswith("BASE PROMPT")
    assert "the user is viewing Forecast page; warehouse: Munich_1." in prompt
    assert "still take every number from a tool call" in prompt


def test_no_page_context_leaves_the_prompt_unchanged() -> None:
    assert _prompt_seen({}) == "BASE PROMPT"


@pytest.mark.db
def test_tools_return_json_payloads() -> None:
    from forecast_to_floor.agent.tools import build_tools
    from forecast_to_floor.db.engine import get_engine

    tools = {t.name: t for t in build_tools(get_engine())}
    wh = json.loads(tools["list_warehouses"].invoke({}))
    assert wh["kind"] == "table" and wh["n_rows"] == 7
    board = json.loads(tools["get_model_leaderboard"].invoke({"split": "tuning"}))
    families = [r["model_type"] for r in board["rows"]]
    assert len(families) == len(set(families))
    rejected = json.loads(tools["run_sql"].invoke({"query": "DROP TABLE core.warehouse"}))
    assert rejected["kind"] == "error" and "rejected" in rejected["message"]
    ok = json.loads(
        tools["run_sql"].invoke({"query": "SELECT warehouse FROM core.warehouse ORDER BY 1"})
    )
    assert ok["rows"][0]["warehouse"] == "Brno_1"


@pytest.mark.db
def test_setup_names_resolve_to_labels() -> None:
    from forecast_to_floor import repository as repo
    from forecast_to_floor.db.engine import get_engine

    engine = get_engine()
    best_lgbm = repo.leaderboard(engine, model_type="lightgbm", limit=1)["setup"].iloc[0]
    assert repo.resolve_setups(engine, ["lightgbm", "r1_families:tft"]) == [
        best_lgbm,
        "r1_families:tft",
    ]
    with pytest.raises(repo.UnknownSetupError, match="model family"):
        repo.resolve_setups(engine, ["random_forest"])


@pytest.mark.db
def test_forecast_tool_reports_unknown_warehouse_instead_of_crashing() -> None:
    from forecast_to_floor.agent.tools import build_tools
    from forecast_to_floor.db.engine import get_engine

    tools = {t.name: t for t in build_tools(get_engine())}
    out = json.loads(tools["get_forecast"].invoke({"warehouse": "munich"}))
    assert out["kind"] == "error" and "Munich_1" in out["message"]
    totals = json.loads(tools["get_forecast"].invoke({"warehouse": "ALL"}))
    assert totals["kind"] == "table" and totals["n_rows"] == 7


@pytest.mark.db
def test_explain_forecast_adds_up_and_reports_bad_input() -> None:
    from forecast_to_floor.agent.tools import build_tools
    from forecast_to_floor.db.engine import get_engine

    tool = {t.name: t for t in build_tools(get_engine())}["explain_forecast"]
    day = json.loads(tool.invoke({"warehouse": "Prague_1", "date": "2024-04-01"}))
    steps = [r["orders"] for r in day["rows"]]
    assert day["chart"]["type"] == "waterfall" and day["holiday"] == "Easter Monday"
    assert steps[0] + sum(steps[1:-1]) == steps[-1]
    assert day["rows"][-2]["step"] == "TFT blend" and day["drivers"][0]["value"]
    period = json.loads(tool.invoke({"warehouse": "Munich_1"}))
    assert period["days"] == 48 and period["rows"][0]["step"].endswith("48 days")
    overview = json.loads(tool.invoke({"warehouse": "ALL"}))
    assert overview["chart"]["type"] == "heatmap" and overview["n_rows"] == 7 * 8
    for bad in ({"warehouse": "Paris_1"}, {"warehouse": "Prague_1", "date": "2023-01-01"}):
        out = json.loads(tool.invoke(bad))
        assert out["kind"] == "error"


def test_payload_dates_are_plain_days() -> None:
    import datetime as dt
    from decimal import Decimal

    from forecast_to_floor.agent.tools import _payload

    df = pd.DataFrame(
        {
            "date": [dt.date(2023, 12, 23)],
            "ts": [pd.Timestamp("2024-01-19")],
            "avg": pd.Series([Decimal("5142.5")], dtype=object),
        }
    )
    row = json.loads(_payload("table", df))["rows"][0]
    assert row == {"date": "2023-12-23", "ts": "2024-01-19", "avg": 5142.5}


def test_warehouse_lists_accept_every_spelling() -> None:
    from forecast_to_floor.agent.tools import as_list

    assert as_list(["Brno_1"], None) == ["Brno_1"]
    assert as_list(None, "Brno_1") == ["Brno_1"]
    assert as_list("Brno_1, Munich_1", ["Brno_1"]) == ["Brno_1", "Munich_1"]
    assert as_list(None, None) == []


def test_roster_patterns_are_spelled_out() -> None:
    from forecast_to_floor.agent.tools import days_off

    assert days_off("off_mosu") == "Mon and Sun"
    assert days_off("off_sasu") == "Sat and Sun"


def test_plan_comparison_names_the_cheaper_plan_per_demand_set() -> None:
    from forecast_to_floor.agent.tools import plan_comparison

    evals = pd.DataFrame(
        {
            "kind": ["deterministic", "stochastic", "deterministic", "stochastic"],
            "demand_set": ["oos", "oos", "actual", "actual"],
            "total_cost": [100.0, 90.0, 50.0, 60.0],
        }
    )
    out = plan_comparison(evals)
    assert out["forecast_scenarios"]["cheaper_plan"] == "stochastic"
    assert out["forecast_scenarios"]["stochastic_minus_deterministic"] == -10
    assert out["actual_demand"]["cheaper_plan"] == "deterministic"
    assert out["actual_demand"]["stochastic_minus_deterministic_pct"] == 20.0
    assert out["actual_demand"]["verdict"] == (
        "The deterministic plan was cheaper than the stochastic plan by EUR 10 (20.00%)"
    )
    assert plan_comparison(evals[evals["kind"] == "stochastic"]) == {}
