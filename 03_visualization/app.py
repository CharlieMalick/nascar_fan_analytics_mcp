from __future__ import annotations

import pandas as pd
import streamlit as st

from mcp_server.db import query_readonly

st.set_page_config(
    page_title="NASCAR Cup Series Analytics (2022–2026)",
    layout="wide",
)

st.title("NASCAR Cup Series Analytics (2022–2026)")
st.caption(
    "Governed DuckDB warehouse + read-only query layer. "
    "Note: network and viewers_millions are currently NULL pending a separate broadcast-ratings source."
)


@st.cache_data(ttl=300)
def load_races() -> pd.DataFrame:
    rows = query_readonly(
        """
        SELECT
            r.race_id,
            r.season_year,
            r.race_number,
            r.race_name,
            r.track_id,
            t.canonical_name,
            t.track_type,
            t.surface,
            t.length_miles,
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
        ORDER BY r.season_year, r.race_number
        """,
        max_rows=500,
    )
    return pd.DataFrame(rows)


df = load_races()
if df.empty:
    st.warning("No rows returned from DuckDB. Run `python 01_ingestion/ingest.py` first.")
    st.stop()

# Sidebar filters
st.sidebar.header("Filters")
seasons = sorted(df["season_year"].unique().tolist())
selected_seasons = st.sidebar.multiselect("Seasons", seasons, default=seasons)

track_types = sorted(df["track_type"].unique().tolist())
selected_types = st.sidebar.multiselect("Track Type", track_types, default=track_types)

drafting_only = st.sidebar.checkbox("Drafting-pack tracks only", value=False)
playoffs_only = st.sidebar.checkbox("Playoff races only", value=False)
crown_jewels_only = st.sidebar.checkbox("Crown jewels only", value=False)

filtered = df.copy()
if selected_seasons:
    filtered = filtered[filtered["season_year"].isin(selected_seasons)]
if selected_types:
    filtered = filtered[filtered["track_type"].isin(selected_types)]
if drafting_only:
    filtered = filtered[filtered["is_drafting_pack"]]
if playoffs_only:
    filtered = filtered[filtered["is_playoff"]]
if crown_jewels_only:
    filtered = filtered[filtered["is_crown_jewel"]]

# KPI strip
k1, k2, k3, k4 = st.columns(4)
k1.metric("Races", f"{len(filtered)}")
k2.metric(
    "Avg Distinct Leaders",
    f"{filtered['distinct_leaders'].mean():.2f}" if len(filtered) else "—",
)
k3.metric(
    "Overtime Rate",
    f"{filtered['went_to_overtime'].mean() * 100:.1f}%" if len(filtered) else "—",
)
k4.metric(
    "Shortened Races",
    f"{int(filtered['broadcast_notes'].notna().sum())}" if len(filtered) else "—",
)

# Charts by track_type
st.subheader("Parity & Overtime by Track Type")
if not filtered.empty:
    summary = (
        filtered.groupby("track_type", as_index=False)
        .agg(
            races=("race_id", "count"),
            avg_distinct_leaders=("distinct_leaders", "mean"),
            overtime_rate=("went_to_overtime", "mean"),
        )
        .sort_values("avg_distinct_leaders", ascending=False)
    )
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Average Distinct Leaders**")
        st.bar_chart(summary.set_index("track_type")["avg_distinct_leaders"])
    with c2:
        st.markdown("**Overtime Rate**")
        st.bar_chart(summary.set_index("track_type")["overtime_rate"])

# Season trend
st.subheader("Season-over-Season Lead Changes")
if not filtered.empty:
    season_trend = (
        filtered.groupby("season_year", as_index=False)["distinct_leaders"]
        .mean()
        .sort_values("season_year")
    )
    season_trend["season_year"] = season_trend["season_year"].astype(str)
    st.line_chart(season_trend.set_index("season_year")["distinct_leaders"])

# Race explorer
st.subheader("Race Explorer")
display_cols = [
    "race_id",
    "season_year",
    "race_name",
    "canonical_name",
    "track_type",
    "is_playoff",
    "is_crown_jewel",
    "distinct_leaders",
    "field_size",
    "scheduled_laps",
    "actual_laps",
    "went_to_overtime",
    "broadcast_notes",
]
st.dataframe(filtered[display_cols], use_container_width=True, hide_index=True)