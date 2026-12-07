import pytest

from forecast_to_floor.agent.sql_guard import SQLRejectedError, validate


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM core.daily_orders",
        "WITH x AS (SELECT warehouse, avg(orders) a FROM core.daily_orders GROUP BY 1) "
        "SELECT * FROM x",
        "SELECT setup, wmape_mean FROM forecast.backtest_run ORDER BY 2 LIMIT 5",
        "SELECT warehouse FROM core.warehouse UNION SELECT warehouse FROM optim.warehouse_params",
    ],
)
def test_accepts_read_only_queries(sql: str) -> None:
    assert "LIMIT" in validate(sql).upper()


@pytest.mark.parametrize(
    ("sql", "reason"),
    [
        ("DELETE FROM core.daily_orders", "Only SELECT"),
        ("SELECT 1; DROP TABLE core.warehouse", "Exactly one"),
        ("SELECT * FROM pg_catalog.pg_user", "not allowed"),
        ("SELECT * FROM daily_orders", "not allowed"),
        ("SELECT * FROM raw.train", "not allowed"),
        ("SELECT pg_sleep(10)", "pg_sleep"),
        ("SELECT * INTO core.copy FROM core.warehouse", "INTO"),
        ("SELECT * FROM core.warehouse FOR UPDATE", "locking"),
        ("UPDATE core.warehouse SET city = 'x'", "Only SELECT"),
    ],
)
def test_rejects_unsafe_queries(sql: str, reason: str) -> None:
    with pytest.raises(SQLRejectedError, match=reason):
        validate(sql)


def test_limit_is_capped() -> None:
    assert validate("SELECT * FROM core.daily_orders LIMIT 100000", max_rows=50).endswith(
        "LIMIT 50"
    )
    assert validate("SELECT * FROM core.daily_orders LIMIT 10", max_rows=50).endswith("LIMIT 10")
