from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import duckdb

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "nascar_analytics.duckdb"

_FORBIDDEN_SQL = re.compile(
    r"\b(insert|update|delete|drop|alter|create|attach|copy|export|import|install|load|pragma|call|set|replace|truncate|merge|grant|revoke)\b",
    re.IGNORECASE,
)


class UnsafeQueryError(ValueError):
    """Raised when a SQL query violates read-only guardrails."""


def get_db_path() -> Path:
    env_path = os.getenv("NASCAR_DUCKDB_PATH")
    return Path(env_path).expanduser().resolve() if env_path else DEFAULT_DB_PATH


def validate_readonly_sql(sql: str) -> str:
    cleaned = sql.strip()
    if not cleaned:
        raise UnsafeQueryError("SQL query cannot be empty.")

    if ";" in cleaned[:-1]:
        raise UnsafeQueryError("Multiple SQL statements are not allowed.")
    cleaned = cleaned.rstrip(";").strip()

    first_token = cleaned.split(None, 1)[0].upper()
    if first_token not in {"SELECT", "WITH"}:
        raise UnsafeQueryError("Only SELECT or CTE (WITH) queries are allowed.")

    if _FORBIDDEN_SQL.search(cleaned):
        raise UnsafeQueryError("Query contains disallowed SQL keywords.")

    return cleaned


def query_readonly(
    sql: str,
    params: list[Any] | tuple[Any, ...] | None = None,
    max_rows: int = 200,
    db_path: Path | None = None,
) -> list[dict[str, Any]]:
    safe_sql = validate_readonly_sql(sql)
    bounded_limit = max(1, min(int(max_rows), 500))
    wrapped_sql = f"SELECT * FROM ({safe_sql}) AS _q LIMIT ?"

    target = db_path or get_db_path()
    if not target.exists():
        raise FileNotFoundError(
            f"DuckDB warehouse not found at {target}. Run 01_ingestion/ingest.py first."
        )

    con = duckdb.connect(
    str(target),
    read_only=True,
    config={"enable_external_access": False},
    )
    try:
        query_params = list(params or []) + [bounded_limit]
        cursor = con.execute(wrapped_sql, query_params)
        columns = [desc[0] for desc in cursor.description]
        rows = cursor.fetchall()
        return [dict(zip(columns, row)) for row in rows]
    finally:
        con.close()