"""Live evaluation of the Floor Analyst against the question bank (``make eval``)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest
import yaml
from sqlalchemy import text

from forecast_to_floor.agent.graph import OUT_OF_SCOPE_REPLY, PAGE_CONTEXT_KEY, build_agent
from forecast_to_floor.agent.tracing import run_config
from forecast_to_floor.db.engine import get_engine

CASES = yaml.safe_load((Path(__file__).parent / "questions.yaml").read_text())["cases"]
pytestmark = pytest.mark.eval


def formats(value: float, kind: str) -> list[str]:
    """Acceptable spellings of a number in an answer."""
    if kind == "pct1":
        return [f"{value * 100:.1f}%", f"{value * 100:.1f} %", f"{value * 100:.2f}%"]
    if kind == "thousands":
        rounded = round(value)
        return [
            f"{rounded:,}",
            f"{rounded:,}".replace(",", " "),
            f"{rounded / 1000:.0f}k",
            f"{rounded / 1000:.1f}k",
            f"{rounded / 1000:.0f},",
            f"{rounded / 1e6:.2f} million",
        ]
    return [str(value)]


def _chart_type(content: Any) -> str | None:
    """The chart type of a tool result, if it carries one."""
    try:
        chart = json.loads(str(content)).get("chart")
    except (ValueError, AttributeError):
        return None
    return chart.get("type") if isinstance(chart, dict) else None


@pytest.fixture(scope="module")
def agent() -> Any:
    return build_agent(get_engine())


@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_case(agent: Any, case: dict[str, Any]) -> None:
    # Tagged so eval runs can be told apart from visitors' runs in LangSmith (when tracing is on).
    config: dict[str, Any] = run_config(f"eval-{case['id']}", tags=["eval", f"case:{case['id']}"])
    if "context" in case:
        config["configurable"] = {PAGE_CONTEXT_KEY: case["context"]}
    out = agent.invoke({"messages": [{"role": "user", "content": case["question"]}]}, config=config)
    messages = out["messages"]
    answer = str(messages[-1].content)
    called = {m.name for m in messages if m.type == "tool"}

    if case.get("refuse"):
        assert answer == OUT_OF_SCOPE_REPLY
        assert not called
        return

    assert answer != OUT_OF_SCOPE_REPLY, "in-scope question was refused"
    assert called & set(case["tools"]), f"expected one of {case['tools']}, called {called}"
    for phrase in case.get("contains", []):
        assert phrase in answer
    lowered = f" {answer.lower()} "
    if "contains_any" in case:
        assert any(p.lower() in lowered for p in case["contains_any"]), case["contains_any"]
    for phrase in case.get("forbid", []):
        assert phrase.lower() not in lowered, f"answer says {phrase.strip()!r}"
    if "charts" in case:
        drawn = {_chart_type(m.content) for m in messages if m.type == "tool"} - {None}
        assert drawn & set(case["charts"]), f"expected a {case['charts']} chart, drew {drawn}"
    with get_engine().connect() as conn:
        for check in case.get("expect", []):
            value = conn.execute(text(check["sql"])).scalar_one()
            options = formats(float(value), check["format"])
            normalised = re.sub(r"\s+", " ", answer)
            assert any(o in normalised for o in options), f"none of {options} in answer"
