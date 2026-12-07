import pytest
from sqlalchemy import text

from forecast_to_floor.data.load import load
from forecast_to_floor.db.engine import get_engine
from forecast_to_floor.settings import get_settings

pytestmark = pytest.mark.db


def test_load_is_idempotent_and_complete() -> None:
    engine = get_engine()
    first = load(engine, get_settings().raw_dir)
    second = load(engine, get_settings().raw_dir)
    assert first == second
    with engine.connect() as conn:
        n_orders = conn.execute(text("SELECT count(*) FROM core.daily_orders")).scalar_one()
        future_leak = conn.execute(
            text("SELECT count(*) FROM core.calendar WHERE period = 'future' AND snow IS NOT NULL")
        ).scalar_one()
    assert n_orders == first["raw.train"]
    assert future_leak == 0
