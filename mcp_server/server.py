from __future__ import annotations

from mcp.server.mcpserver import MCPServer

from mcp_server.db import query_readonly

mcp = MCPServer("nascar-fan-analytics")


@mcp.tool()
def list_tracks_and_types() -> list[dict]:
    """List all canonical NASCAR Cup Series venues in dim_tracks.

    Note: network and viewers_millions in fact_broadcast_metrics are currently NULL
    pending a separate broadcast-ratings source.
    """
    return query_readonly(
        """
        SELECT
            track_id,
            canonical_name,
            surface,
            length_miles,
            track_type,
            is_drafting_pack
        FROM dim_tracks
        ORDER BY track_type, track_id
        """,
        max_rows=100,
    )


@mcp.tool()
def compare_track_types(season_year: int | None = None) -> list[dict]:
    """Compare on-track parity, overtime rate, and field size by track_type."""
    where_clause = ""
    params: list[object] = []
    if season_year is not None:
        where_clause = "WHERE r.season_year = ?"
        params.append(season_year)

    return query_readonly(
        f"""
        SELECT
            t.track_type,
            COUNT(*) AS races,
            ROUND(AVG(f.distinct_leaders), 2) AS avg_distinct_leaders,
            ROUND(AVG(CASE WHEN f.actual_laps > f.scheduled_laps THEN 1.0 ELSE 0.0 END), 3) AS overtime_rate,
            SUM(CASE WHEN f.broadcast_notes IS NOT NULL THEN 1 ELSE 0 END) AS shortened_races,
            ROUND(AVG(f.field_size), 2) AS avg_field_size
        FROM fact_broadcast_metrics f
        JOIN dim_races r ON f.race_id = r.race_id
        JOIN dim_tracks t ON r.track_id = t.track_id
        {where_clause}
        GROUP BY t.track_type
        ORDER BY avg_distinct_leaders DESC
        """,
        params=params,
        max_rows=20,
    )


@mcp.tool()
def get_race_metrics(
    season_year: int | None = None,
    track_id: str | None = None,
    playoffs_only: bool = False,
    crown_jewels_only: bool = False,
    limit: int = 50,
) -> list[dict]:
    """Query race-level competition and broadcast metadata for 2022-2026."""
    filters: list[str] = []
    params: list[object] = []

    if season_year is not None:
        filters.append("r.season_year = ?")
        params.append(season_year)
    if track_id is not None:
        filters.append("r.track_id = ?")
        params.append(track_id.upper())
    if playoffs_only:
        filters.append("r.is_playoff = TRUE")
    if crown_jewels_only:
        filters.append("r.is_crown_jewel = TRUE")

    where_sql = f"WHERE {' AND '.join(filters)}" if filters else ""
    return query_readonly(
        f"""
        SELECT
            r.race_id,
            r.season_year,
            r.race_number,
            r.race_name,
            r.track_id,
            t.canonical_name,
            t.track_type,
            t.is_drafting_pack,
            r.is_playoff,
            r.is_crown_jewel,
            f.distinct_leaders,
            f.field_size,
            f.scheduled_laps,
            f.actual_laps,
            (f.actual_laps > f.scheduled_laps) AS went_to_overtime,
            f.network,
            f.viewers_millions,
            f.broadcast_notes
        FROM fact_broadcast_metrics f
        JOIN dim_races r ON f.race_id = r.race_id
        JOIN dim_tracks t ON r.track_id = t.track_id
        {where_sql}
        ORDER BY r.season_year, r.race_number
        """,
        params=params,
        max_rows=limit,
    )


@mcp.tool()
def run_readonly_sql(sql: str, max_rows: int = 100) -> list[dict]:
    """Run a single read-only SELECT/WITH SQL query against the DuckDB warehouse."""
    return query_readonly(sql, max_rows=max_rows)


if __name__ == "__main__":
    mcp.run()