# NASCAR Cup Series Analytics Warehouse & MCP Server (2022–2026)

A governed DuckDB analytics warehouse, a read-only [MCP](https://modelcontextprotocol.io) server, and a Streamlit dashboard that explore how competitive NASCAR Cup Series races are: how often the lead changes hands, how often races run past their scheduled distance, and how all of that differs by track type.

The project is built end to end: raw parquet in, validated star schema out, then two consumers on top of it (an AI-agent query layer and a dashboard) that share one query path. Most of the work went into the part that is easy to skip, which is making the numbers trustworthy. Business definitions are written down, the load fails loudly when the data breaks them, and a test suite enforces the same rules against the built database.

| | |
|---|---|
| **Status** | Complete (v1). Broadcast ratings are not loaded; see [Known limitations](#known-limitations). |
| **Scope** | 5 seasons (2022–2026), 180 points races, 34 canonical tracks |
| **Stack** | Python, pandas, pyarrow, DuckDB, MCP, Streamlit, pytest |
| **Warehouse** | `dim_tracks`, `dim_races`, `fact_broadcast_metrics` |

![Dashboard overview: KPI strip and parity/overtime by track type](docs/images/dashboard_overview.png)

![Dashboard race explorer](docs/images/dashboard_race_explorer.png)

---

## Contents

1. [Why I built this](#why-i-built-this)
2. [What it answers](#what-it-answers)
3. [Architecture](#architecture)
4. [Data source & caveats](#data-source--caveats)
5. [Data model](#data-model)
6. [Business rules](#business-rules)
7. [The ingestion pipeline](#the-ingestion-pipeline)
8. [Testing](#testing)
9. [The MCP server](#the-mcp-server)
10. [The dashboard](#the-dashboard)
11. [Engineering log: what went wrong and how I fixed it](#engineering-log-what-went-wrong-and-how-i-fixed-it)
12. [Results](#results)
13. [Known limitations](#known-limitations)
14. [Roadmap](#roadmap)
15. [Quick start](#quick-start)
16. [Project layout](#project-layout)
17. [How this was built](#how-this-was-built)
18. [Disclaimer](#disclaimer)

---

## Why I built this

I'm a recent data science graduate looking for data engineering and analyst roles, and I wanted a portfolio project that shows the full path from messy source data to something other people (and other software) can query safely, not just a notebook with a chart in it.

Sports data is a good fit for that. Everyone has intuitions about it, so wrong numbers get noticed quickly. The questions are also easy to state: *Do superspeedways really produce more lead changes? How often do races go to overtime?*

I set out to practice four things:

- **Dimensional modeling.** Design a small star schema with a clearly stated grain for every table, instead of querying one flat file.
- **Data governance.** Write the definitions down first (`BUSINESS_DEFINITIONS.md`), treat that document as the source of truth, and make the code and tests conform to it.
- **Fail-loud pipelines.** A load that silently produces plausible but wrong numbers is worse than one that crashes, so the pipeline validates its own output and rolls back on any failure.
- **Agent-safe data access.** Expose the warehouse to an AI agent through MCP with guardrails, without handing it write access.

It was also a deliberate first project of a larger set. I wanted to learn the workflow (definitions, pipeline, contract tests, consumers) on a small, well-bounded dataset before applying it to bigger ones.

## What it answers

- How many distinct drivers lead a race, by track type, season, playoff status, and crown-jewel status?
- How often does a race run past its scheduled distance (overtime), and where?
- Which races were shortened by weather or darkness, and why?
- How do drafting-pack tracks (superspeedways plus Atlanta) differ from everything else?

## Architecture

```mermaid
flowchart LR
    A["cup_series.parquet<br/>(nascaR.data export)"] --> B["01_ingestion/ingest.py<br/>clean, validate, rebuild"]
    B --> C[("DuckDB warehouse<br/>3 tables")]
    C --> D["mcp_server/<br/>read-only tools"]
    C --> E["03_visualization/app.py<br/>Streamlit dashboard"]
    C --> F["tests/<br/>pytest contracts"]
    D --> G["MCP client / AI agent"]
```

Both the MCP tools and the dashboard run their SQL through the same function (`mcp_server.db.query_readonly`). That function opens the database read-only, so there is one place to enforce safety rules and no consumer holds a write connection.

## Data source & caveats

- **Source slice:** exported from the [`nascaR.data`](https://kylegrealis.github.io/nascaR.data/) R package to `data/raw/cup_series.parquet`, filtered to `Season >= 2022` (180 races, 34 canonical tracks).
- **Raw data is not committed.** `data/raw/*` and the `.duckdb` file are git-ignored, so you must supply the parquet yourself. Check the upstream package's license and data terms before redistributing any of it.
- **Broadcast ratings:** `fact_broadcast_metrics.network` and `viewers_millions` are `NULL` for every row. No licensed viewership source has been added yet.
- **Missing 2026 schedule metadata:** four 2026 venues arrive with null `Surface` and `Length`. These are imputed explicitly in `ingest.py` (and documented in the business definitions) rather than silently dropped or guessed.

## Data model

A star schema with one fact table and two dimensions (`01_ingestion/schema.sql`).

| Table | Grain (one row per) | Key | Notable columns |
|---|---|---|---|
| `dim_tracks` | canonical track layout | `track_id` | `canonical_name`, `surface`, `length_miles`, `track_type`, `is_drafting_pack` |
| `dim_races` | points race | `race_id` (e.g. `2024_R14`) | `season_year`, `race_number`, `race_name`, `track_id` (FK), `is_playoff`, `is_crown_jewel` |
| `fact_broadcast_metrics` | points race | `race_id` (FK, 1:1 with `dim_races`) | `distinct_leaders`, `field_size`, `scheduled_laps`, `actual_laps`, `broadcast_notes`, `network`\*, `viewers_millions`\* |

\* Currently NULL; see [Known limitations](#known-limitations).

Metric definitions:

- `distinct_leaders`: number of drivers who led at least one lap. This is the parity proxy.
- `field_size`: number of distinct drivers who started the race.
- `actual_laps`: the maximum laps completed (captures overtime extensions).
- `scheduled_laps`: the planned distance. It is **derived**, not sourced; see [the limitation](#known-limitations).
- "Overtime" means `actual_laps > scheduled_laps`.

## Business rules

The full rulings are in [`01_ingestion/BUSINESS_DEFINITIONS.md`](01_ingestion/BUSINESS_DEFINITIONS.md) (§7 is the decision log). The ones that matter most:

- **One identifier convention.** Track IDs are `UPPER_SNAKE_CASE` (`CHARLOTTE_OVAL`, `INDY_ROAD`). Race IDs are `YYYY_Rnn`.
- **Sponsor renames don't split history.** Atlanta Motor Speedway and EchoPark Speedway are the same 1.54-mile venue and share `track_id = ATLANTA`.
- **Different layouts stay separate.** Charlotte oval vs. Roval, Indianapolis oval vs. road course, and Bristol paved vs. dirt are different competitive environments, so they have separate IDs.
- **Exactly five track types:** `Superspeedway`, `Intermediate`, `Short_Track`, `Road_Course`, `Unique_Oval_or_Dirt`. Drafting is carried by the separate `is_drafting_pack` flag instead of a sixth type, which keeps the types mutually exclusive.
- **Playoffs** are races 27–36.
- **Crown jewels** (Daytona 500, Coca-Cola 600, Brickyard 400, Southern 500) are identified by race name, never by calendar position, because positions move when the schedule does.
- **Shortened races** (`actual_laps < scheduled_laps`) are allowed only if they appear on an explicit allowlist with a stated reason. Any other shortfall fails the load.

## The ingestion pipeline

`python 01_ingestion/ingest.py` rebuilds the warehouse from scratch each run:

1. **Load and slice** the parquet to `Season >= 2022`.
2. **Build `dim_tracks`.** Map raw venue names to canonical `track_id`s, apply the explicit null-metadata imputations, classify `track_type`, and set `is_drafting_pack`. Before collapsing duplicate rows with `groupby().first()`, it checks that each `track_id` has a single length and surface, and raises if not, so a conflict can't be hidden by "first one wins".
3. **Build `dim_races`.** Generate `race_id`, set the playoff and crown-jewel flags, and check that `race_id` and `(season_year, race_number)` are unique and non-null.
4. **Build `fact_broadcast_metrics`.** Aggregate driver-level rows to one row per race, derive `scheduled_laps`, and attach `broadcast_notes` for shortened races.
5. **Validate.** An `actual_laps < scheduled_laps` result for a race not on the allowlist raises an error. So does an allowlisted race that turns out not to be short, which catches a stale allowlist.
6. **Load atomically.** Everything from `DROP` to `INSERT` runs inside one transaction (`BEGIN` / `COMMIT`, with `ROLLBACK` on any exception), and inserts use **explicit column lists**. A failed run leaves the previous warehouse untouched.

Expected result on the real data: `dim_tracks: 34`, `dim_races: 180`, `fact_broadcast_metrics: 180`.

## Testing

`python -m pytest -v` runs 18 tests in two files.

**`tests/test_warehouse_dq.py` (6 contract tests against the built database)**

- Row counts and ID conventions (34 tracks, 180 races, `UPPER_SNAKE_CASE`, `ATLANTA` and `GATEWAY` present).
- Track-type and mileage rules, including the drafting flag and the exact set of `Unique_Oval_or_Dirt` tracks.
- Crown jewels (18 rows, only at the four expected tracks).
- Primary keys, foreign keys, non-nulls, and the `YYYY_Rnn` format.
- Playoff window flag.
- Fact-table integrity: no unexplained short races and no stale allowlist entries.

**`tests/test_mcp_guardrails.py` (12 cases)**

- Seven unsafe queries must be rejected: an empty query, whitespace only, `DELETE`, `UPDATE`, `DROP`, a stacked statement (`SELECT 1; DROP ...`), and a `WITH ... DELETE` query.
- Three DuckDB table functions that read the filesystem (`read_text`, `read_csv`, `glob`) must fail.
- The row cap is respected.
- Each tool returns the expected shape.

The tests are written as a **contract against the business definitions**. When a test and the code disagreed, the question was always "what does the definitions document say?" and the loser was changed, never the document just to make a test pass (see the engineering log).

## The MCP server

`mcp_server/server.py` exposes four tools over stdio:

| Tool | Purpose |
|---|---|
| `list_tracks_and_types` | All canonical tracks with surface, length, type, and drafting flag |
| `compare_track_types(season_year?)` | Races, average distinct leaders, overtime rate, shortened races, and average field size by track type |
| `get_race_metrics(season_year?, track_id?, playoffs_only?, crown_jewels_only?, limit?)` | Race-level metrics with the dimension attributes joined in |
| `run_readonly_sql(sql, max_rows?)` | Free-form single `SELECT`/`WITH` query |

**Guardrails (`mcp_server/db.py`), applied in layers:**

1. The database is opened with `read_only=True`, which is the real protection.
2. Only a single statement is allowed, and it must begin with `SELECT` or `WITH`.
3. A keyword denylist rejects write and administrative verbs (`insert`, `drop`, `attach`, `copy`, `pragma`, and others).
4. **External access is disabled on the connection** (`enable_external_access = False`), so queries cannot read local files or reach the network through DuckDB table functions such as `read_text`, `read_csv`, or `glob`.
5. Results are capped at 500 rows (the query is wrapped in an outer `LIMIT`), whatever the caller asks for.
6. The typed tools use bound parameters instead of string-built SQL.

The business definitions (§6) also give the agent semantic rules: join on canonical IDs, never treat the Indianapolis oval and road course as one venue, and compare `actual_laps` to `scheduled_laps` when discussing overtime.

The keyword denylist is deliberately blunt and has a known false-positive cost, listed under [Known limitations](#known-limitations).

## The dashboard

`03_visualization/app.py` is a Streamlit app that reads through the same read-only layer.

- **Filters:** season, track type, drafting-pack tracks, playoff races, crown jewels.
- **KPI strip:** races, average distinct leaders, overtime rate, shortened races.
- **Charts:** average distinct leaders and overtime rate by track type, plus a season-over-season lead-change trend.
- **Race explorer:** a sortable, filterable table at race level, including `broadcast_notes`.

The caption on the page states that network and viewership fields are NULL, so nobody reads a missing ratings source as a zero.

## Engineering log: what went wrong and how I fixed it

These are the real problems, in roughly the order I hit them. Each one changed how the pipeline is built.

| # | What happened | Root cause | Fix | Lesson |
|---|---|---|---|---|
| 1 | The load failed with a foreign-key error after a rewrite of `ingest.py`. | `INSERT INTO dim_races SELECT * FROM df` inserts **by column position**. In the dataframe `track_id` came before `race_name`; in the schema it was the other way around, so track IDs landed in the race-name column. | Explicit column lists on every insert (reproduced on a one-row test first, then fixed). | Never rely on positional inserts. The explicit list is the contract. |
| 2 | A cleanup rewrite quietly removed checks that used to exist. | Uniqueness and conflict checks were dropped while restructuring. | Restored them: a per-track length/surface conflict check before `groupby().first()`, plus uniqueness and null checks for races. | A "silent winner" in a dedupe hides data conflicts. Check for conflicts first, then dedupe. |
| 3 | Risk of a half-empty warehouse after a failed run. | DuckDB runs each statement in its own transaction by default, so a crash between `DROP` and `INSERT` left partial state. | Wrapped the rebuild in `BEGIN`/`COMMIT` with `ROLLBACK` on error. I chose drop-and-rebuild over delete-and-reload because re-inserting the same primary keys after a delete in one transaction is a known DuckDB problem. | A rebuild has to be atomic. |
| 4 | The first run on real data stopped on four races where `actual_laps < scheduled_laps`. | Two different causes hid behind one symptom. | I checked each against official results. **2024 Darlington (race 13)** ran its full 293 laps, so my manual override of 450 was simply wrong and I removed it. The **2024 and 2026 Coca-Cola 600** and the **2024 Chicago street race** were genuinely shortened (rain or darkness). | An unexplained anomaly can be a data error or a real event. Investigate before deciding. |
| 5 | Real shortened races still need to be allowed through, without opening a loophole. | A blanket "ignore short races" rule would also hide real bugs. | Added the `SHORTENED_RACES` allowlist with a human-readable reason stored in `broadcast_notes`, plus a **staleness check** that fails if a listed race is not actually short. | Allowlists need an expiry check, or they rot into silent exceptions. |
| 6 | Tests that passed for the wrong reason. | Some thresholds had been loosened to match what the code produced (for example, the short-track limit and the intermediate length range). | Tightened the tests back to the documented thresholds, then fixed the code: Gateway had been misclassified, and it is an `Intermediate` (1.25 miles). | Tests are a contract. Change the code, not the contract. |
| 7 | Code and documentation disagreed in several places. | Atlanta vs. EchoPark, a sixth track type, ID casing, and `race_id` format had each evolved separately. | Wrote the rulings into §7 of the business definitions as the single source of truth, then made the code and tests follow. | Decide it once, in writing, and let everything else conform. |
| 8 | Two test failures after the cleanup. | The test's `race_id` regex didn't match `2022_R01`, and one assertion hard-coded `invalid_laps == 3`. | Corrected the pattern (`^\d{4}_R\d{2}$`) and replaced the magic number with two checks that both must be zero: unexplained short races and stale allowlist entries. | Assertions should state the rule, not the count you happened to see. |
| 9 | A `NameError` when ingest ran. | The regex constant had been pasted into `ingest.py`, which never imported `re`. | Moved it to the test file where it belongs. | Code review of the diff catches things the tests don't. |
| 10 | A review of the MCP query tool found that its guardrail looked solid but had a gap. | A keyword denylist only blocks the words you thought of. `SELECT * FROM read_text('/some/file')` passed validation, and a read-only DuckDB connection still allows file reads, so an agent could have read local files. | Disabled external access on the connection (`enable_external_access = False`) and added tests that `read_text`, `read_csv` and `glob` fail. Confirmed the new tests fail without the fix and pass with it. | A denylist is a seatbelt, not a wall. The connection's own permissions are the real control, and a test should prove each one. |

## Results

**Headline numbers (all five seasons, all track types):**

| Metric | Value |
|---|---|
| Points races | 180 |
| Average distinct leaders per race | 10.25 |
| Overtime rate | 23.3% (42 of 180 races) |
| Shortened races | 3 |

**By track type** (output of the `compare_track_types` MCP tool, all seasons):

| Track type | Races | Avg distinct leaders | Overtime rate | Shortened | Avg field size |
|---|---|---|---|---|---|
| Superspeedway | 20 | 19.65 | 50.0% | 0 | 39.35 |
| Intermediate | 74 | 10.88 | 23.0% | 2 | 37.05 |
| Unique oval / dirt | 10 | 9.00 | 10.0% | 0 | 37.40 |
| Short track | 49 | 7.49 | 12.2% | 0 | 36.71 |
| Road course | 27 | 7.04 | 29.6% | 1 | 37.85 |

**What stands out**

- **Superspeedways are in a class of their own for lead changes.** They average 19.65 distinct leaders per race, against 10.88 for the next highest group (intermediates), nearly double. That is consistent with pack racing, where the lead changes hands constantly, but this project measures the pattern and does not test the cause.
- **Superspeedways also run past scheduled distance most often**, in exactly half of their 20 races, which fits the pattern of late-race cautions forcing extra laps there. Again, this is an observation and not a tested explanation.
- **Short tracks and road courses have the fewest lead changes** (about 7 distinct leaders per race). Road courses stand out for the combination of few leaders and a relatively high overtime rate (29.6%), while short tracks and the unique ovals have the lowest overtime rates (about 10–12%).
- **Only three races were shortened** across five seasons: the 2024 and 2026 Coca-Cola 600 (rain; both counted under intermediates) and the 2024 Chicago street race (darkness and rain; a road course).

**Other cuts** (the same measures, sliced by the dashboard's other filters):

| Cut | Group | Races | Avg distinct leaders | Overtime rate |
|---|---|---|---|---|
| Season | 2022 | 36 | 10.03 | 16.7% |
| | 2023 | 36 | 10.03 | 22.2% |
| | 2024 | 36 | 11.06 | 30.6% |
| | 2025 | 36 | 10.17 | 27.8% |
| | 2026 | 36 | 9.97 | 19.4% |
| Drafting-pack track | Yes | 30 | 17.67 | 43.3% |
| | No | 150 | 8.77 | 19.3% |
| Playoff race | Yes | 50 | 9.84 | 16.0% |
| | No | 130 | 10.41 | 26.2% |
| Crown jewel | Yes | 18 | 13.28 | 27.8% |
| | No | 162 | 9.91 | 22.8% |

- **Drafting-pack tracks are the clearest split in the data.** The 30 races at superspeedways and Atlanta average 17.67 distinct leaders against 8.77 everywhere else (about double), and run past scheduled distance 43.3% of the time against 19.3%. This is the superspeedway finding again, with Atlanta included.
- **Lead changes are flat from season to season.** The average sits between 9.97 and 11.06 across all five seasons, and 2024 is the only one that stands out. Overtime rate swings more (16.7% to 30.6%), but that is only 6 to 11 overtime races per season, so I wouldn't read a trend into it. 2024 is the high point for both measures; this analysis can't say whether that was chance or something specific to that season.
- **Playoff races had slightly fewer distinct leaders (9.84 vs. 10.41) and a lower overtime rate (16.0% vs. 26.2%; 8 of 50 races vs. 34 of 130).** The two windows use a different mix of tracks, and this project doesn't control for that, so the gap isn't evidence that playoff races are different on their own.
- **Crown jewels averaged more distinct leaders (13.28 vs. 9.91) and ran slightly more overtime (27.8% vs. 22.8%).** That is only 18 races, and five of them are the Daytona 500, a drafting-pack superspeedway race, so much of the difference may come from track type and not from the events themselves.

**How much to trust these numbers**

- This is a descriptive analysis of 180 races. There are no significance tests or confidence intervals, and the smaller groups contain few races (27 road courses and only 10 on the unique ovals and dirt), so their rates can swing a lot on one or two events. One race is 10 percentage points of the unique-oval overtime rate.
- The overtime rate depends on the **derived** `scheduled_laps` (see below), so it is a good relative comparison between track types but not an official statistic.

## Known limitations

- **No broadcast ratings.** `network` and `viewers_millions` are NULL. The fact table keeps its name and shape so a licensed source can be loaded later without a schema change.
- **`scheduled_laps` is derived, not official.** It is the most common `actual_laps` for a given track and race name, plus manual overrides in `SCHEDULED_LAPS_OVERRIDES`. Overtime can only be detected for races whose name appears in more than one season, and ties or single-occurrence races are a weak spot. The overrides have not yet been checked against official results.
- **2026 race 32.** It maps to the Charlotte oval, while the same slot was the Roval in 2022–2025. I haven't confirmed against an official schedule whether this is a real layout change or an error in the source data.
- **Source terms.** The upstream package's data terms should be checked before the raw data is shared or redistributed.
- **The MCP keyword denylist is blunt.** It rejects any query containing a blocked word, even in a harmless context (for example the `replace()` function). It is a safety net on top of the read-only, no-external-access connection, which is the real control.
- **Correlation, not causation.** All findings are observational.

## Roadmap

1. Load a licensed viewership source into `network` and `viewers_millions`, and document its terms first.
2. Verify the `SCHEDULED_LAPS_OVERRIDES` entries and the 2026 race 32 layout against official results.
3. Replace the derived `scheduled_laps` with a sourced schedule.
4. Replace the keyword denylist with a real SQL parser check, so harmless queries are no longer rejected.
5. Add driver-level and season-level analysis to `02_analysis/`, and more MCP tools.

## Quick start

```bash
# 0. Install dependencies, then place your parquet export at data/raw/cup_series.parquet
pip install -r requirements.txt

# 1. Build the DuckDB warehouse (rebuilds from scratch each run)
python 01_ingestion/ingest.py

# 2. Run warehouse data-quality and MCP guardrail tests
python -m pytest -v

# 3. Launch the Streamlit dashboard
PYTHONPATH=. streamlit run 03_visualization/app.py

# 4. Run the MCP server (stdio transport; connect any MCP client)
PYTHONPATH=. python -m mcp_server.server
```

To point the dashboard and MCP server at a different database file, set `NASCAR_DUCKDB_PATH`.

## Project layout

```
nascar_fan_analytics_mcp/
├── 01_ingestion/
│   ├── BUSINESS_DEFINITIONS.md   # source of truth: definitions, rulings, open questions
│   ├── schema.sql                # star schema
│   └── ingest.py                 # clean, validate, atomic rebuild
├── 02_analysis/                  # reserved for future analysis modules
├── 03_visualization/
│   └── app.py                    # Streamlit dashboard
├── mcp_server/
│   ├── db.py                     # read-only query layer and SQL guardrails
│   └── server.py                 # MCP tools
├── tests/
│   ├── test_warehouse_dq.py      # contract tests against the built database
│   └── test_mcp_guardrails.py    # guardrail and tool-shape tests
├── docs/images/                  # dashboard screenshots
├── data/raw/                     # place cup_series.parquet here (git-ignored)
└── requirements.txt
```

## How this was built

I used Claude as a coach and code reviewer throughout. It reviewed my commits, ran checks against the data, and pushed back when my code and my own documentation disagreed. For a few specific fixes (such as the insert-order bug and the shortened-race validation) it supplied code, which I then ran, tested, and committed myself. The design decisions, the rulings in the business definitions, and every commit are mine.

## Disclaimer

This is an unofficial fan and portfolio project. It is not affiliated with, endorsed by, or sponsored by NASCAR or any team, driver, or broadcaster. All trademarks belong to their respective owners.
