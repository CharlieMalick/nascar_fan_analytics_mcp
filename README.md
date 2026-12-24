# NASCAR Cup Series Analytics Warehouse

A validated DuckDB star schema over NASCAR Cup Series race data (2022–2026 seasons), built so that analysis, and later an AI agent, can query race and track data through governed, documented definitions instead of ad hoc spreadsheet logic.

> **Unofficial fan project.** This repository is not affiliated with, endorsed by, or sponsored by NASCAR.

## Status

| Phase | Folder | State |
|---|---|---|
| 1. Ingestion and warehouse | `01_ingestion/` | Complete: dimensions and fact table load, 6 data-quality tests pass |
| 2. Analysis and MCP query tools | `02_analysis/` | Planned |
| 3. Visualization (Streamlit) | `03_visualization/` | Planned |

## What it answers

The warehouse is designed for questions such as:

- How does competitiveness (distinct leaders, field size) vary by track type, such as superspeedways versus short tracks versus road courses?
- Which races ran past or short of their scheduled distance, and why?
- How do crown jewel events (Daytona 500, Coca-Cola 600, Brickyard 400, Southern 500) compare with the rest of the season?

Every metric has a written definition in [`01_ingestion/BUSINESS_DEFINITIONS.md`](01_ingestion/BUSINESS_DEFINITIONS.md), which is the source of truth for the pipeline, the tests, and any future query tools.

## Data model

| Table | One row per | Rows | Key |
|---|---|---|---|
| `dim_tracks` | Canonical track layout | 34 | `track_id` (for example `DAYTONA`, `CHARLOTTE_ROVAL`) |
| `dim_races` | Points race | 180 | `race_id` (for example `2022_R01`) |
| `fact_broadcast_metrics` | Points race | 180 | `race_id` |

`dim_races.track_id` references `dim_tracks.track_id`, and `fact_broadcast_metrics.race_id` references `dim_races.race_id`. The full DDL is in [`01_ingestion/schema.sql`](01_ingestion/schema.sql).

Notable modeling decisions (all recorded in section 7 of the definitions document):

- **Sponsor renames do not split history.** Atlanta Motor Speedway and EchoPark Speedway are the same venue and share one `track_id` (`ATLANTA`).
- **Different layouts stay separate.** The Charlotte oval and Roval, the Indianapolis oval and road course, and the Bristol oval and dirt track each have their own `track_id`.
- **Five mutually exclusive track types:** `Superspeedway`, `Intermediate`, `Short_Track`, `Road_Course`, `Unique_Oval_or_Dirt`, with drafting-pack racing carried by a separate boolean.
- **Shortened races are explicit.** A race that finished short of its scheduled laps is accepted only if it is on a documented list, and the reason is stored in `broadcast_notes`. Any other shortfall stops the load.

## Quick start

Developed on Python 3.15. The ingestion pipeline and tests need `duckdb`, `pandas`, `pyarrow` and `pytest`.

```bash
# 1. Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Add the source data (see "Data source" below)
#    Place the file at: data/raw/cup_series.parquet

# 4. Build the warehouse
python 01_ingestion/ingest.py

# 5. Run the data-quality tests
pytest tests/test_warehouse_dq.py -v
```

A successful build prints the row counts for all three tables and creates `data/nascar_analytics.duckdb`. The load runs in a single transaction and rebuilds the tables from `schema.sql` each time, so reruns are safe and a failed load leaves the previous database intact.

> `requirements.txt` is a full environment freeze. The ingestion pipeline and tests only use the four packages listed above.

## Data source

`data/raw/` is git-ignored, so the source file is not in this repository.

**[TO FILL IN: where `cup_series.parquet` came from, when it was retrieved, and the terms under which it may be used or shared.]**

The pipeline expects these columns: `Season`, `Race`, `Name`, `Track`, `Surface`, `Length`, `Driver`, `Laps`, `Led`.

## How the pipeline works

`01_ingestion/ingest.py`:

1. Reads the parquet file and keeps seasons 2022 and later.
2. Fills the missing 2026 surface and length values with documented, explicit imputations.
3. Maps each raw track name to a canonical `track_id` and type through a lookup table, and fails if a track is unmapped or conflicting.
4. Builds `dim_tracks`, `dim_races` and `fact_broadcast_metrics`, validating keys, nulls and lap logic along the way.
5. Loads all three tables in one transaction, with an explicit column list for every insert.

## Data source

Race results come from the `nascaR.data` project (Kyle Grealis), file `cup_series.parquet`,
downloaded November 19, 2026. That project states its data is sourced with permission from
DriverAverages.com. The data file is not included in this repository; see the package and
source site for their license and terms before redistributing.

## Data-quality tests

`tests/test_warehouse_dq.py` runs against the built database and checks:

- row counts and the `UPPER_SNAKE_CASE` identifier convention
- track type against the mileage and surface rules in the definitions document
- the exact set of crown jewel races
- primary keys, foreign keys, non-null columns and the `race_id` format
- the playoff window flag (races 27 to 36)
- fact table integrity, including that every short race has an explanation and every explanation belongs to a short race

## Known limitations

- **Viewership is not loaded yet.** `network` and `viewers_millions` are NULL in `fact_broadcast_metrics` until a documented, licensed source is chosen.
- **`scheduled_laps` is derived, not sourced.** It comes from the most common lap count per race name plus manual overrides, so overtime is only visible for races that appear in more than one season. Overrides have not all been checked against official results.
- **2026 race 32.** The source data maps it to the Charlotte oval ("Bank of America 400"), where 2022 through 2025 ran the Roval. This has not yet been confirmed against an official schedule.

## Project layout

```
nascar_fan_analytics_mcp/
├── 01_ingestion/
│   ├── BUSINESS_DEFINITIONS.md   # metric definitions, rulings, data contracts
│   ├── schema.sql                # star schema DDL
│   └── ingest.py                 # build the warehouse
├── 02_analysis/                  # planned: analytical query tools (MCP)
├── 03_visualization/             # planned: Streamlit app
├── data/raw/                     # source parquet goes here (git-ignored)
├── tests/
│   └── test_warehouse_dq.py      # data-quality tests
└── requirements.txt
```

## Roadmap

1. Choose and document a viewership source, then load `network` and `viewers_millions`.
2. Verify the scheduled-lap overrides and the 2026 race 32 layout.
3. Build MCP query tools that follow the guardrails in section 6 of the definitions document.
4. Build a Streamlit console with publication-quality charts.
