from pathlib import Path
import duckdb
import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent if "__file__" in globals() else Path.cwd()
REPO_ROOT = SCRIPT_DIR.parent

SCHEMA_PATH = SCRIPT_DIR / "schema.sql"
DATA_DIR = REPO_ROOT / "data"
DB_PATH = DATA_DIR / "nascar_analytics.duckdb"
PARQUET_PATH = DATA_DIR / "raw" / "cup_series.parquet"

NULL_LENGTH_OVERRIDES = {
    "EchoPark Speedway": 1.540,
    "Chicagoland Speedway": 1.500,
    "Naval Base Coronado": 3.400,
    "North Wilkesboro Speedway": 0.625,
}

NULL_SURFACE_OVERRIDES = {
    "EchoPark Speedway": "paved",
    "Chicagoland Speedway": "paved",
    "Naval Base Coronado": "road",
    "North Wilkesboro Speedway": "paved",
}

CANONICAL_LENGTH_OVERRIDES = {
    "Chicago Street Course": 2.20,
}

ALLOWED_TRACK_TYPES = {
    "Superspeedway",
    "Intermediate",
    "Short_Track",
    "Road_Course",
    "Unique_Oval_or_Dirt",
}

# Authoritative uppercase snake_case track_id taxonomy per BUSINESS_DEFINITIONS.md (§1, §2, §7).
TRACK_LOOKUP = pd.DataFrame([
    # Superspeedways (>= 2.50 mi drafting ovals)
    {
        "Track": "Daytona International Speedway",
        "track_id": "DAYTONA",
        "canonical_name": "Daytona International Speedway",
        "track_type": "Superspeedway",
        "is_drafting_pack": True,
    },
    {
        "Track": "Talladega Superspeedway",
        "track_id": "TALLADEGA",
        "canonical_name": "Talladega Superspeedway",
        "track_type": "Superspeedway",
        "is_drafting_pack": True,
    },

    # Intermediates (1.25 to 2.00 mi paved ovals; Atlanta/EchoPark is drafting pack)
    {
        "Track": "Atlanta Motor Speedway",
        "track_id": "ATLANTA",
        "canonical_name": "Atlanta Motor Speedway",
        "track_type": "Intermediate",
        "is_drafting_pack": True,
    },
    {
        "Track": "EchoPark Speedway",
        "track_id": "ATLANTA",
        "canonical_name": "Atlanta Motor Speedway",
        "track_type": "Intermediate",
        "is_drafting_pack": True,
    },
    {
        "Track": "Charlotte Motor Speedway",
        "track_id": "CHARLOTTE_OVAL",
        "canonical_name": "Charlotte Motor Speedway (Oval)",
        "track_type": "Intermediate",
        "is_drafting_pack": False,
    },
    {
        "Track": "Auto Club Speedway",
        "track_id": "AUTO_CLUB",
        "canonical_name": "Auto Club Speedway",
        "track_type": "Intermediate",
        "is_drafting_pack": False,
    },
    {
        "Track": "Las Vegas Motor Speedway",
        "track_id": "LAS_VEGAS",
        "canonical_name": "Las Vegas Motor Speedway",
        "track_type": "Intermediate",
        "is_drafting_pack": False,
    },
    {
        "Track": "Kansas Speedway",
        "track_id": "KANSAS",
        "canonical_name": "Kansas Speedway",
        "track_type": "Intermediate",
        "is_drafting_pack": False,
    },
    {
        "Track": "Darlington Raceway",
        "track_id": "DARLINGTON",
        "canonical_name": "Darlington Raceway",
        "track_type": "Intermediate",
        "is_drafting_pack": False,
    },
    {
        "Track": "Homestead-Miami Speedway",
        "track_id": "HOMESTEAD",
        "canonical_name": "Homestead-Miami Speedway",
        "track_type": "Intermediate",
        "is_drafting_pack": False,
    },
    {
        "Track": "Texas Motor Speedway",
        "track_id": "TEXAS",
        "canonical_name": "Texas Motor Speedway",
        "track_type": "Intermediate",
        "is_drafting_pack": False,
    },
    {
        "Track": "Nashville Superspeedway",
        "track_id": "NASHVILLE",
        "canonical_name": "Nashville Superspeedway",
        "track_type": "Intermediate",
        "is_drafting_pack": False,
    },
    {
        "Track": "Chicagoland Speedway",
        "track_id": "CHICAGOLAND",
        "canonical_name": "Chicagoland Speedway",
        "track_type": "Intermediate",
        "is_drafting_pack": False,
    },
    {
        "Track": "Michigan International Speedway",
        "track_id": "MICHIGAN",
        "canonical_name": "Michigan International Speedway",
        "track_type": "Intermediate",
        "is_drafting_pack": False,
    },
    {
        "Track": "World Wide Technology Raceway at Gateway",
        "track_id": "GATEWAY",
        "canonical_name": "World Wide Technology Raceway at Gateway",
        "track_type": "Intermediate",
        "is_drafting_pack": False,
    },

    # Short_Track (< 1.10 mi paved ovals)
    {
        "Track": "Bristol Motor Speedway",
        "track_id": "BRISTOL_OVAL",
        "canonical_name": "Bristol Motor Speedway (Oval)",
        "track_type": "Short_Track",
        "is_drafting_pack": False,
    },
    {
        "Track": "Phoenix Raceway",
        "track_id": "PHOENIX",
        "canonical_name": "Phoenix Raceway",
        "track_type": "Short_Track",
        "is_drafting_pack": False,
    },
    {
        "Track": "Richmond Raceway",
        "track_id": "RICHMOND",
        "canonical_name": "Richmond Raceway",
        "track_type": "Short_Track",
        "is_drafting_pack": False,
    },
    {
        "Track": "Martinsville Speedway",
        "track_id": "MARTINSVILLE",
        "canonical_name": "Martinsville Speedway",
        "track_type": "Short_Track",
        "is_drafting_pack": False,
    },
    {
        "Track": "Dover International Speedway",
        "track_id": "DOVER",
        "canonical_name": "Dover Motor Speedway",
        "track_type": "Short_Track",
        "is_drafting_pack": False,
    },
    {
        "Track": "New Hampshire Motor Speedway",
        "track_id": "NEW_HAMPSHIRE",
        "canonical_name": "New Hampshire Motor Speedway",
        "track_type": "Short_Track",
        "is_drafting_pack": False,
    },
    {
        "Track": "Iowa Speedway",
        "track_id": "IOWA",
        "canonical_name": "Iowa Speedway",
        "track_type": "Short_Track",
        "is_drafting_pack": False,
    },
    {
        "Track": "North Wilkesboro Speedway",
        "track_id": "NORTH_WILKESBORO",
        "canonical_name": "North Wilkesboro Speedway",
        "track_type": "Short_Track",
        "is_drafting_pack": False,
    },

    # Road_Course (road circuits, rovals, and street circuits)
    {
        "Track": "Charlotte Motor Speedway Road Course",
        "track_id": "CHARLOTTE_ROVAL",
        "canonical_name": "Charlotte Motor Speedway (Roval)",
        "track_type": "Road_Course",
        "is_drafting_pack": False,
    },
    {
        "Track": "Indianapolis Motor Speedway Road Course",
        "track_id": "INDY_ROAD",
        "canonical_name": "Indianapolis Motor Speedway (Road Course)",
        "track_type": "Road_Course",
        "is_drafting_pack": False,
    },
    {
        "Track": "Circuit of the Americas",
        "track_id": "COTA",
        "canonical_name": "Circuit of the Americas",
        "track_type": "Road_Course",
        "is_drafting_pack": False,
    },
    {
        "Track": "Sonoma Raceway",
        "track_id": "SONOMA",
        "canonical_name": "Sonoma Raceway",
        "track_type": "Road_Course",
        "is_drafting_pack": False,
    },
    {
        "Track": "Road America",
        "track_id": "ROAD_AMERICA",
        "canonical_name": "Road America",
        "track_type": "Road_Course",
        "is_drafting_pack": False,
    },
    {
        "Track": "Watkins Glen International",
        "track_id": "WATKINS_GLEN",
        "canonical_name": "Watkins Glen International",
        "track_type": "Road_Course",
        "is_drafting_pack": False,
    },
    {
        "Track": "Autodromo Hermanos Rodriguez",
        "track_id": "MEXICO_CITY",
        "canonical_name": "Autodromo Hermanos Rodriguez",
        "track_type": "Road_Course",
        "is_drafting_pack": False,
    },
    {
        "Track": "Chicago Street Course",
        "track_id": "CHICAGO_STREET",
        "canonical_name": "Chicago Street Course",
        "track_type": "Road_Course",
        "is_drafting_pack": False,
    },
    {
        "Track": "Naval Base Coronado",
        "track_id": "CORONADO",
        "canonical_name": "Naval Base Coronado",
        "track_type": "Road_Course",
        "is_drafting_pack": False,
    },

    # Unique_Oval_or_Dirt (flat rectangular/triangular ovals or dirt surface)
    {
        "Track": "Indianapolis Motor Speedway",
        "track_id": "INDY_OVAL",
        "canonical_name": "Indianapolis Motor Speedway (Oval)",
        "track_type": "Unique_Oval_or_Dirt",
        "is_drafting_pack": False,
    },
    {
        "Track": "Pocono Raceway",
        "track_id": "POCONO",
        "canonical_name": "Pocono Raceway",
        "track_type": "Unique_Oval_or_Dirt",
        "is_drafting_pack": False,
    },
    {
        "Track": "Bristol Motor Speedway Dirt Track",
        "track_id": "BRISTOL_DIRT",
        "canonical_name": "Bristol Motor Speedway (Dirt)",
        "track_type": "Unique_Oval_or_Dirt",
        "is_drafting_pack": False,
    },
])

DIM_TRACK_COLS = [
    "track_id",
    "canonical_name",
    "surface",
    "length_miles",
    "track_type",
    "is_drafting_pack",
]

DIM_RACE_COLS = [
    "race_id",
    "season_year",
    "race_number",
    "track_id",
    "race_name",
    "is_playoff",
    "is_crown_jewel",
]

FACT_BROADCAST_COLS = [
    "race_id",
    "network",
    "viewers_millions",
    "broadcast_notes",
    "distinct_leaders",
    "field_size",
    "scheduled_laps",
    "actual_laps",
]

# Explicit scheduled_laps overrides keyed by (season_year, race_number) for special/shortened/one-off events.
SCHEDULED_LAPS_OVERRIDES = {
    (2022, 5): 325,   # Atlanta Folds of Honor QuikTrip 500
    (2022, 6): 68,    # COTA 2022
    (2023, 6): 68,    # COTA 2023
    (2023, 18): 75,   # Chicago Street 2023
    (2024, 5): 260,   # Atlanta 400 (2024)
    (2024, 20): 75,   # Chicago Street 2024
    (2025, 18): 58,   # Chicago Street 2025
    (2026, 10): 100,  # Watkins Glen 2026
}

# Races officially shortened by weather/darkness. actual_laps < scheduled_laps is valid ONLY for these;
# any other shortfall raises an error. The text is stored in broadcast_notes (weather/split status).
SHORTENED_RACES = {
    (2024, 14): "Shortened by rain: 249 of 400 scheduled laps (Coca-Cola 600)",
    (2024, 20): "Shortened by darkness/rain: 58 of 75 scheduled laps (Chicago Street Course)",
    (2026, 13): "Shortened by rain: 373 of 400 scheduled laps (Coca-Cola 600)",
}


def build_fact_broadcast_metrics(sliced: pd.DataFrame, dim_races_df: pd.DataFrame) -> pd.DataFrame:
    race_metrics = (
        sliced.groupby(["Season", "Race"], as_index=False)
        .agg(
            actual_laps=("Laps", "max"),
            field_size=("Driver", "nunique"),
            distinct_leaders=("Led", lambda s: int((s > 0).sum())),
        )
    )
    race_metrics["season_year"] = race_metrics["Season"].astype(int)
    race_metrics["race_number"] = race_metrics["Race"].astype(int)
    race_metrics["actual_laps"] = race_metrics["actual_laps"].round().astype(int)
    race_metrics["field_size"] = race_metrics["field_size"].astype(int)
    race_metrics["distinct_leaders"] = race_metrics["distinct_leaders"].astype(int)

    merged = dim_races_df[["race_id", "season_year", "race_number", "track_id", "race_name"]].merge(
        race_metrics[["season_year", "race_number", "actual_laps", "field_size", "distinct_leaders"]],
        on=["season_year", "race_number"],
        how="left",
    )

    # Default scheduled_laps to the modal actual_laps per (track_id, race_name), then track_id.
    name_mode = (
        merged.groupby(["track_id", "race_name"])["actual_laps"]
        .agg(lambda s: int(s.mode().iloc[0]))
    )
    track_mode = (
        merged.groupby("track_id")["actual_laps"]
        .agg(lambda s: int(s.mode().iloc[0]))
    )

    merged["scheduled_laps"] = merged.apply(
        lambda r: int(name_mode.loc[(r["track_id"], r["race_name"])]), axis=1
    )
    missing_sched = merged["scheduled_laps"].isna()
    if missing_sched.any():
        merged.loc[missing_sched, "scheduled_laps"] = merged.loc[missing_sched, "track_id"].map(track_mode)

    for (yr, rnum), laps in SCHEDULED_LAPS_OVERRIDES.items():
        mask = (merged["season_year"] == yr) & (merged["race_number"] == rnum)
        merged.loc[mask, "scheduled_laps"] = int(laps)

    merged["scheduled_laps"] = merged["scheduled_laps"].astype(int)
    merged["network"] = None
    merged["viewers_millions"] = None
    merged["broadcast_notes"] = [
        SHORTENED_RACES.get((int(y), int(n)))
        for y, n in zip(merged["season_year"], merged["race_number"])
    ]

    fact_df = merged[FACT_BROADCAST_COLS].sort_values("race_id").reset_index(drop=True)

    if len(fact_df) != len(dim_races_df):
        raise ValueError("fact_broadcast_metrics row count does not match dim_races!")
    if not fact_df["race_id"].is_unique:
        raise ValueError("Duplicate race_id in fact_broadcast_metrics!")
    if fact_df[["race_id", "distinct_leaders", "field_size", "scheduled_laps", "actual_laps"]].isna().any().any():
        raise ValueError("Null value in required fact_broadcast_metrics columns!")

    short = merged["actual_laps"] < merged["scheduled_laps"]
    listed = pd.Series(
        [(int(y), int(n)) in SHORTENED_RACES for y, n in zip(merged["season_year"], merged["race_number"])],
        index=merged.index,
    )
    unexpected = merged.loc[short & ~listed, ["race_id", "race_name", "scheduled_laps", "actual_laps"]]
    if not unexpected.empty:
        raise ValueError(
            "actual_laps < scheduled_laps for races not in SHORTENED_RACES "
            "(verify against official results, then add to SHORTENED_RACES or fix scheduled_laps): "
            f"{unexpected.to_dict(orient='records')}"
        )
    stale = merged.loc[listed & ~short, ["race_id", "race_name", "scheduled_laps", "actual_laps"]]
    if not stale.empty:
        raise ValueError(f"SHORTENED_RACES lists races that were not shortened in the data: {stale.to_dict(orient='records')}")

    bad = fact_df[
        (fact_df["actual_laps"] < fact_df["scheduled_laps"])
        & fact_df["broadcast_notes"].isna()
    ]
    if not bad.empty:
        raise ValueError(f"actual_laps < scheduled_laps without override: {bad.to_dict(orient='records')}")

    return fact_df


def _is_crown_jewel(row: pd.Series) -> bool:
    track_id = row["track_id"]
    race_name = str(row.get("race_name", "")).lower()

    if track_id == "DAYTONA" and "500" in race_name:
        return True
    if track_id == "CHARLOTTE_OVAL" and ("600" in race_name or "coca-cola" in race_name):
        return True
    if track_id == "INDY_OVAL" and ("400" in race_name or "brickyard" in race_name):
        return True
    if track_id == "DARLINGTON" and "southern 500" in race_name:
        return True
    return False


def load_source_slice(parquet_path: Path, min_season: int = 2022) -> pd.DataFrame:
    df = pd.read_parquet(parquet_path, engine="pyarrow")
    sliced = df[df["Season"] >= min_season].copy()
    sliced["Length"] = sliced["Length"].fillna(sliced["Track"].map(NULL_LENGTH_OVERRIDES))
    sliced["Surface"] = sliced["Surface"].fillna(sliced["Track"].map(NULL_SURFACE_OVERRIDES))

    if sliced["Track"].isna().any():
        raise ValueError("Null Track found in source slice!")
    if sliced["Length"].isna().any():
        raise ValueError("Remaining null Length values!")
    if sliced["Surface"].isna().any():
        raise ValueError("Remaining null Surface values!")
    return sliced


def build_dim_tracks(sliced: pd.DataFrame, lookup_df: pd.DataFrame) -> pd.DataFrame:
    track_attrs = (
        sliced[["Track", "Surface", "Length"]]
        .dropna(subset=["Track"])
        .assign(Length=lambda d: d["Track"].map(CANONICAL_LENGTH_OVERRIDES).fillna(d["Length"]))
        .merge(lookup_df, on="Track", how="left")
    )
    if track_attrs["track_id"].isna().any():
        missing = track_attrs.loc[track_attrs["track_id"].isna(), "Track"].unique().tolist()
        raise ValueError(f"Unmapped tracks in source slice: {missing}")

    conflicts = track_attrs.groupby("track_id").agg(
        n_len=("Length", "nunique"), n_surf=("Surface", "nunique")
    )
    bad = conflicts[(conflicts["n_len"] > 1) | (conflicts["n_surf"] > 1)]
    if not bad.empty:
        raise ValueError(f"Conflicting length/surface within track_id: {bad.to_dict('index')}")

    dim_tracks = (
        track_attrs.groupby("track_id", as_index=False)
        .agg(
            canonical_name=("canonical_name", "first"),
            surface=("Surface", "first"),
            length_miles=("Length", "first"),
            track_type=("track_type", "first"),
            is_drafting_pack=("is_drafting_pack", "first"),
        )
    )
    invalid_types = set(dim_tracks["track_type"].dropna()) - ALLOWED_TRACK_TYPES
    if invalid_types:
        raise ValueError(f"Invalid track_type values found: {invalid_types}")
    return dim_tracks[DIM_TRACK_COLS].sort_values("track_id").reset_index(drop=True)


def build_dim_races(sliced: pd.DataFrame, lookup_df: pd.DataFrame) -> pd.DataFrame:
    race_keys = (
        sliced[["Season", "Race", "Name", "Track"]]
        .drop_duplicates(subset=["Season", "Race"])
        .copy()
    )
    merged = race_keys.merge(
        lookup_df[["Track", "track_id"]].drop_duplicates(),
        on="Track",
        how="left",
    )
    if merged["track_id"].isna().any():
        missing = merged.loc[merged["track_id"].isna(), "Track"].unique().tolist()
        raise ValueError(f"Unmapped tracks in source slice: {missing}")

    merged["season_year"] = merged["Season"].astype(int)
    merged["race_number"] = merged["Race"].astype(int)
    merged["race_name"] = merged["Name"].astype(str)
    merged["race_id"] = (
        merged["season_year"].astype(str)
        + "_R"
        + merged["race_number"].astype(str).str.zfill(2)
    )
    merged["is_playoff"] = merged["race_number"] >= 27
    merged["is_crown_jewel"] = merged.apply(_is_crown_jewel, axis=1)

    if not merged["race_id"].is_unique:
        raise ValueError("Duplicate race_id generated!")
    if merged.duplicated(subset=["season_year", "race_number"]).any():
        raise ValueError("Duplicate (season_year, race_number) found!")
    if merged[DIM_RACE_COLS].isna().any().any():
        raise ValueError("Null value in dim_races columns!")

    return merged[DIM_RACE_COLS].sort_values(["season_year", "race_number"]).reset_index(drop=True)


def main() -> None:
    if not PARQUET_PATH.exists():
        raise FileNotFoundError(f"Source parquet not found: {PARQUET_PATH}")
    if not SCHEMA_PATH.exists():
        raise FileNotFoundError(f"Schema SQL not found: {SCHEMA_PATH}")

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    sliced = load_source_slice(PARQUET_PATH, min_season=2022)
    dim_tracks_df = build_dim_tracks(sliced, TRACK_LOOKUP)
    dim_races_df = build_dim_races(sliced, TRACK_LOOKUP)
    fact_broadcast_df = build_fact_broadcast_metrics(sliced, dim_races_df)

    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")

    con = duckdb.connect(str(DB_PATH))
    try:
        con.execute("BEGIN TRANSACTION")
        con.execute("DROP TABLE IF EXISTS fact_broadcast_metrics")
        con.execute("DROP TABLE IF EXISTS dim_races")
        con.execute("DROP TABLE IF EXISTS dim_tracks")
        con.execute(schema_sql)

        con.register("dim_tracks_df", dim_tracks_df)
        con.register("dim_races_df", dim_races_df)
        con.register("fact_broadcast_df", fact_broadcast_df)

        for table, cols, src in [
            ("dim_tracks", DIM_TRACK_COLS, "dim_tracks_df"),
            ("dim_races", DIM_RACE_COLS, "dim_races_df"),
            ("fact_broadcast_metrics", FACT_BROADCAST_COLS, "fact_broadcast_df"),
        ]:
            col_list = ", ".join(cols)
            con.execute(f"INSERT INTO {table} ({col_list}) SELECT {col_list} FROM {src}")
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    finally:
        con.close()

    print(
        f"Loaded warehouse at {DB_PATH}:\n"
        f"  dim_tracks:             {len(dim_tracks_df)} rows\n"
        f"  dim_races:              {len(dim_races_df)} rows\n"
        f"  fact_broadcast_metrics: {len(fact_broadcast_df)} rows"
    )


if __name__ == "__main__":
    main()