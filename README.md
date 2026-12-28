# NASCAR Cup Series Analytics Warehouse & MCP Server (2022–2026)

Governed DuckDB analytics warehouse, read-only MCP server, and Streamlit dashboard exploring NASCAR Cup Series competitiveness (lead changes, overtime finishes, and shortened races) across venues and seasons.

## Data Source & Caveats
- **Source slice:** Exported from the `nascaR.data` R package (`https://kylegrealis.github.io/nascaR.data/`) to `data/raw/cup_series.parquet`, filtered to `Season >= 2022` (180 races, 34 canonical tracks).
- **Broadcast ratings:** `fact_broadcast_metrics.network` and `viewers_millions` are currently `NULL` pending a separate broadcast-ratings source.

## Warehouse & Business Rules
- **Tables:** `dim_tracks`, `dim_races`, `fact_broadcast_metrics` (defined in `01_ingestion/schema.sql`).
- **Canonical rules:** `UPPER_SNAKE_CASE` track IDs, `ATLANTA` merge (Atlanta/EchoPark), `GATEWAY` classified as `Intermediate`, `Unique_Oval_or_Dirt` allowlist (`POCONO`, `INDY_OVAL`, `BRISTOL_DIRT`), `is_playoff` for races 27–36, and explicit `broadcast_notes` for weather/darkness-shortened races.

## Quickstart
```bash
# 1. Load DuckDB warehouse
python 01_ingestion/ingest.py

# 2. Run warehouse DQ + MCP guardrail tests
python -m pytest -v

# 3. Launch Streamlit dashboard
PYTHONPATH=. streamlit run 03_visualization/app.py

# 4. Run MCP server (stdio)
PYTHONPATH=. python -m mcp_server.server