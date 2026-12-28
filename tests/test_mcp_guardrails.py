from __future__ import annotations
import pytest
import duckdb
from mcp_server.db import UnsafeQueryError, query_readonly, validate_readonly_sql
from mcp_server.server import compare_track_types, get_race_metrics, list_tracks_and_types


@pytest.mark.parametrize(
    "bad_sql",
    [
        "",
        "   ",
        "DELETE FROM dim_tracks",
        "UPDATE dim_races SET is_playoff = TRUE",
        "DROP TABLE fact_broadcast_metrics",
        "SELECT 1; DROP TABLE dim_tracks;",
        "WITH x AS (SELECT 1) DELETE FROM dim_tracks",
    ],
)
def test_validate_readonly_sql_rejects_unsafe(bad_sql: str) -> None:
    with pytest.raises(UnsafeQueryError):
        validate_readonly_sql(bad_sql)


def test_query_readonly_respects_max_rows() -> None:
    rows = query_readonly("SELECT * FROM dim_races", max_rows=5)
    assert len(rows) == 5


def test_mcp_tools_return_expected_shapes() -> None:
    tracks = list_tracks_and_types()
    assert len(tracks) == 34

    by_type = compare_track_types()
    assert len(by_type) == 5

    crowns_2024 = get_race_metrics(season_year=2024, crown_jewels_only=True, limit=50)
    assert len(crowns_2024) > 0
    assert all("went_to_overtime" in row for row in crowns_2024)

@pytest.mark.parametrize("table_function", ["read_text", "read_csv", "glob"])
def test_filesystem_table_functions_are_blocked(tmp_path, table_function: str) -> None:
    secret = tmp_path / "secret.txt"
    secret.write_text("hello")
    with pytest.raises(duckdb.Error):
        query_readonly(f"SELECT * FROM {table_function}('{secret}')")