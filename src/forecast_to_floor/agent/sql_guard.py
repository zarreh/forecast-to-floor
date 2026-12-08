"""Validation and safe execution of ad-hoc SQL written by the agent.

Rules (fail closed):

* exactly one statement, and it must be a ``SELECT`` (CTEs and set operations allowed);
* every table must live in an allowed schema (``core``, ``forecast``, ``optim``) or be a CTE;
* no locking clauses, ``SELECT ... INTO`` or server-side functions (``pg_*``, ``dblink`` ...);
* a ``LIMIT`` no larger than ``max_rows`` is enforced.

Execution happens in a read-only transaction with a statement timeout.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import sqlglot
from sqlalchemy import Engine, text
from sqlglot import exp

ALLOWED_SCHEMAS = frozenset({"core", "forecast", "optim"})
BLOCKED_FUNCTION_PREFIXES = (
    "pg_",
    "lo_",
    "dblink",
    "set_config",
    "current_setting",
    "query_to_xml",
)
MAX_ROWS = 200


class SQLRejectedError(ValueError):
    """The query breaks one of the safety rules."""


def validate(sql: str, max_rows: int = MAX_ROWS) -> str:
    """Return a safe, LIMIT-capped version of ``sql`` or raise :class:`SQLRejectedError`."""
    try:
        statements = [s for s in sqlglot.parse(sql, read="postgres") if s is not None]
    except sqlglot.errors.ParseError as exc:
        raise SQLRejectedError(f"Could not parse SQL: {exc}") from exc
    if len(statements) != 1:
        raise SQLRejectedError("Exactly one statement is allowed")
    tree = statements[0]
    if not isinstance(tree, exp.Select | exp.Union | exp.Intersect | exp.Except):
        raise SQLRejectedError("Only SELECT queries are allowed")
    if tree.find(exp.Into) or tree.find(exp.Lock):
        raise SQLRejectedError("SELECT INTO and locking clauses are not allowed")
    for node in tree.find_all(
        exp.Insert, exp.Update, exp.Delete, exp.Drop, exp.Create, exp.Command
    ):
        raise SQLRejectedError(f"{type(node).__name__} is not allowed")

    ctes = {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE)}
    for table in tree.find_all(exp.Table):
        schema = (table.db or "").lower()
        name = table.name.lower()
        if not schema and name in ctes:
            continue
        if schema not in ALLOWED_SCHEMAS:
            raise SQLRejectedError(
                f"Table '{table.sql()}' is not allowed; use schema-qualified tables in "
                f"{sorted(ALLOWED_SCHEMAS)}"
            )
    for func in tree.find_all(exp.Func):
        name = (func.name if isinstance(func, exp.Anonymous) else func.sql_name()).lower()
        if name.startswith(BLOCKED_FUNCTION_PREFIXES):
            raise SQLRejectedError(f"Function '{name}' is not allowed")

    limit = tree.args.get("limit")
    current = None
    if isinstance(limit, exp.Limit) and isinstance(limit.expression, exp.Literal):
        current = int(limit.expression.this)
    if current is None or current > max_rows:
        tree = tree.limit(max_rows)
    return tree.sql(dialect="postgres")


def run_query(engine: Engine, sql: str, timeout_ms: int = 5000) -> pd.DataFrame:
    """Validate and run a query in a read-only transaction with a statement timeout.

    Args:
        engine: Database engine.
        sql: The model-written query.
        timeout_ms: Statement timeout in milliseconds.

    Raises:
        SQLRejectedError: If the query breaks a safety rule.
    """
    safe = validate(sql)
    with engine.connect() as conn:
        conn.exec_driver_sql("SET TRANSACTION READ ONLY")
        conn.exec_driver_sql(f"SET LOCAL statement_timeout = {int(timeout_ms)}")
        result = conn.execute(text(safe))
        frame = pd.DataFrame(result.fetchall(), columns=list(result.keys()))
        conn.rollback()
    return frame


def describe_schema(engine: Engine) -> list[dict[str, Any]]:
    """Tables and columns (with comments) the agent may query."""
    sql = text(
        """
        SELECT c.table_schema, c.table_name, c.column_name, c.data_type,
               col_description(format('%I.%I', c.table_schema, c.table_name)::regclass,
                               c.ordinal_position) AS column_comment,
               obj_description(format('%I.%I', c.table_schema, c.table_name)::regclass)
                   AS table_comment
        FROM information_schema.columns c
        WHERE c.table_schema = ANY(:schemas)
        ORDER BY c.table_schema, c.table_name, c.ordinal_position
        """
    )
    df = pd.read_sql(sql, engine, params={"schemas": sorted(ALLOWED_SCHEMAS)})
    out = []
    for (schema, table), g in df.groupby(["table_schema", "table_name"], sort=True):
        out.append(
            {
                "table": f"{schema}.{table}",
                "description": g["table_comment"].iloc[0],
                "columns": [
                    {
                        "name": r.column_name,
                        "type": r.data_type,
                        **({"note": r.column_comment} if r.column_comment else {}),
                    }
                    for r in g.itertuples()
                ],
            }
        )
    return out
