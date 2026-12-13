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
    "superspeedway",
    "intermediate",
    "short_track",
    "road_course",
    "street_course",
}

# Canonical IDs use lowercase snake_case for consistent joins, MCP queries, and identifiers.
TRACK_LOOKUP = pd.DataFrame([
    # Superspeedways & drafting pack tracks
    {
        "Track": "Daytona International Speedway",
        "track_id": "daytona_oval",
        "canonical_name": "Daytona International Speedway",
        "track_type": "superspeedway",
        "is_drafting_pack": True,
    },
    {
        "Track": "Talladega Superspeedway",
        "track_id": "talladega_oval",
        "canonical_name": "Talladega Superspeedway",
        "track_type": "superspeedway",
        "is_drafting_pack": True,
    },
    {
        "Track": "Atlanta Motor Speedway",
        "track_id": "atlanta_oval",
        "canonical_name": "Atlanta Motor Speedway",
        "track_type": "intermediate",
        "is_drafting_pack": True,
    },
    {
        "Track": "EchoPark Speedway",
        "track_id": "atlanta_oval",
        "canonical_name": "Atlanta Motor Speedway",
        "track_type": "intermediate",
        "is_drafting_pack": True,
    },

    # Intermediates & non-drafting speedways
    {
        "Track": "Charlotte Motor Speedway",
        "track_id": "charlotte_oval",
        "canonical_name": "Charlotte Motor Speedway (Oval)",
        "track_type": "intermediate",
        "is_drafting_pack": False,
    },
    {
        "Track": "Indianapolis Motor Speedway",
        "track_id": "indianapolis_oval",
        "canonical_name": "Indianapolis Motor Speedway (Oval)",
        "track_type": "intermediate",
        "is_drafting_pack": False,
    },
    {
        "Track": "Auto Club Speedway",
        "track_id": "auto_club_speedway",
        "canonical_name": "Auto Club Speedway",
        "track_type": "intermediate",
        "is_drafting_pack": False,
    },
    {
        "Track": "Las Vegas Motor Speedway",
        "track_id": "las_vegas_speedway",
        "canonical_name": "Las Vegas Motor Speedway",
        "track_type": "intermediate",
        "is_drafting_pack": False,
    },
    {
        "Track": "Kansas Speedway",
        "track_id": "kansas_speedway",
        "canonical_name": "Kansas Speedway",
        "track_type": "intermediate",
        "is_drafting_pack": False,
    },
    {
        "Track": "Darlington Raceway",
        "track_id": "darlington_raceway",
        "canonical_name": "Darlington Raceway",
        "track_type": "intermediate",
        "is_drafting_pack": False,
    },
    {
        "Track": "Homestead-Miami Speedway",
        "track_id": "homestead_miami",
        "canonical_name": "Homestead-Miami Speedway",
        "track_type": "intermediate",
        "is_drafting_pack": False,
    },
    {
        "Track": "Texas Motor Speedway",
        "track_id": "texas_motor_speedway",
        "canonical_name": "Texas Motor Speedway",
        "track_type": "intermediate",
        "is_drafting_pack": False,
    },
    {
        "Track": "Nashville Superspeedway",
        "track_id": "nashville_superspeedway",
        "canonical_name": "Nashville Superspeedway",
        "track_type": "intermediate",
        "is_drafting_pack": False,
    },
    {
        "Track": "Chicagoland Speedway",
        "track_id": "chicagoland_speedway",
        "canonical_name": "Chicagoland Speedway",
        "track_type": "intermediate",
        "is_drafting_pack": False,
    },
    {
        "Track": "Michigan International Speedway",
        "track_id": "michigan_speedway",
        "canonical_name": "Michigan International Speedway",
        "track_type": "intermediate",
        "is_drafting_pack": False,
    },
    {
        "Track": "Pocono Raceway",
        "track_id": "pocono_raceway",
        "canonical_name": "Pocono Raceway",
        "track_type": "intermediate",
        "is_drafting_pack": False,
    },

    # Short tracks
    {
        "Track": "Bristol Motor Speedway",
        "track_id": "bristol_oval",
        "canonical_name": "Bristol Motor Speedway",
        "track_type": "short_track",
        "is_drafting_pack": False,
    },
    {
        "Track": "Bristol Motor Speedway Dirt Track",
        "track_id": "bristol_dirt",
        "canonical_name": "Bristol Motor Speedway (Dirt)",
        "track_type": "short_track",
        "is_drafting_pack": False,
    },
    {
        "Track": "Phoenix Raceway",
        "track_id": "phoenix_raceway",
        "canonical_name": "Phoenix Raceway",
        "track_type": "short_track",
        "is_drafting_pack": False,
    },
    {
        "Track": "Richmond Raceway",
        "track_id": "richmond_raceway",
        "canonical_name": "Richmond Raceway",
        "track_type": "short_track",
        "is_drafting_pack": False,
    },
    {
        "Track": "Martinsville Speedway",
        "track_id": "martinsville_speedway",
        "canonical_name": "Martinsville Speedway",
        "track_type": "short_track",
        "is_drafting_pack": False,
    },
    {
        "Track": "Dover International Speedway",
        "track_id": "dover_speedway",
        "canonical_name": "Dover Motor Speedway",
        "track_type": "short_track",
        "is_drafting_pack": False,
    },
    {
        "Track": "World Wide Technology Raceway at Gateway",
        "track_id": "wwt_gateway",
        "canonical_name": "World Wide Technology Raceway",
        "track_type": "short_track",
        "is_drafting_pack": False,
    },
    {
        "Track": "New Hampshire Motor Speedway",
        "track_id": "new_hampshire_speedway",
        "canonical_name": "New Hampshire Motor Speedway",
        "track_type": "short_track",
        "is_drafting_pack": False,
    },
    {
        "Track": "Iowa Speedway",
        "track_id": "iowa_speedway",
        "canonical_name": "Iowa Speedway",
        "track_type": "short_track",
        "is_drafting_pack": False,
    },
    {
        "Track": "North Wilkesboro Speedway",
        "track_id": "north_wilkesboro_speedway",
        "canonical_name": "North Wilkesboro Speedway",
        "track_type": "short_track",
        "is_drafting_pack": False,
    },

    # Road courses
    {
        "Track": "Charlotte Motor Speedway Road Course",
        "track_id": "charlotte_roval",
        "canonical_name": "Charlotte Motor Speedway (ROVAL)",
        "track_type": "road_course",
        "is_drafting_pack": False,
    },
    {
        "Track": "Indianapolis Motor Speedway Road Course",
        "track_id": "indianapolis_road",
        "canonical_name": "Indianapolis Motor Speedway (Road Course)",
        "track_type": "road_course",
        "is_drafting_pack": False,
    },
    {
        "Track": "Circuit of the Americas",
        "track_id": "cota",
        "canonical_name": "Circuit of the Americas",
        "track_type": "road_course",
        "is_drafting_pack": False,
    },
    {
        "Track": "Sonoma Raceway",
        "track_id": "sonoma_raceway",
        "canonical_name": "Sonoma Raceway",
        "track_type": "road_course",
        "is_drafting_pack": False,
    },
    {
        "Track": "Road America",
        "track_id": "road_america",
        "canonical_name": "Road America",
        "track_type": "road_course",
        "is_drafting_pack": False,
    },
    {
        "Track": "Watkins Glen International",
        "track_id": "watkins_glen",
        "canonical_name": "Watkins Glen International",
        "track_type": "road_course",
        "is_drafting_pack": False,
    },
    {
        "Track": "Autodromo Hermanos Rodriguez",
        "track_id": "hermanos_rodriguez",
        "canonical_name": "Autodromo Hermanos Rodriguez",
        "track_type": "road_course",
        "is_drafting_pack": False,
    },

    # Street courses
    {
        "Track": "Chicago Street Course",
        "track_id": "chicago_street_course",
        "canonical_name": "Chicago Street Course",
        "track_type": "street_course",
        "is_drafting_pack": False,
    },
    {
        "Track": "Naval Base Coronado",
        "track_id": "naval_base_coronado",
        "canonical_name": "Naval Base Coronado",
        "track_type": "street_course",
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


def _is_crown_jewel(row: pd.Series) -> bool:
    track_id = row["track_id"]
    race_name = str(row.get("race_name", "")).lower()

    if track_id == "daytona_oval" and "500" in race_name:
        return True
    if track_id == "charlotte_oval" and ("600" in race_name or "coca-cola" in race_name):
        return True
    if track_id == "indianapolis_oval" and ("400" in race_name or "brickyard" in race_name):
        return True
    if track_id == "darlington_raceway" and "southern 500" in race_name:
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


def build_dim_tracks(sliced: pd.DataFrame) -> pd.DataFrame:
    raw_tracks = (
        sliced[["Track", "Length", "Surface"]]
        .drop_duplicates()
        .rename(columns={"Length": "length_miles", "Surface": "surface"})
    )

    merged = raw_tracks.merge(TRACK_LOOKUP, on="Track", how="left")
    if len(merged) != len(raw_tracks):
        raise ValueError("Merge changed track row count!")
    if merged["track_id"].isna().any():
        raise ValueError("Unmapped Track found in TRACK_LOOKUP!")

    for track_name, override_length in CANONICAL_LENGTH_OVERRIDES.items():
        merged.loc[merged["Track"] == track_name, "length_miles"] = override_length

    # Confirm all merged rows for a given track_id agree on length_miles and surface before deduplicating.
    conflicts = merged.groupby("track_id", as_index=False).agg(
        distinct_lengths=("length_miles", "nunique"),
        distinct_surfaces=("surface", "nunique"),
    )
    bad_conflicts = conflicts[
        (conflicts["distinct_lengths"] > 1) | (conflicts["distinct_surfaces"] > 1)
    ]
    if not bad_conflicts.empty:
        raise ValueError(
            f"Conflicting length_miles or surface within track_id: {bad_conflicts.to_dict(orient='records')}"
        )

    merged = merged.drop_duplicates(subset=["track_id"], keep="last").reset_index(drop=True)
    if not merged["track_id"].is_unique:
        raise ValueError("Duplicate track_id generated!")
    if merged[DIM_TRACK_COLS].isna().any().any():
        raise ValueError("Null value in dim_tracks columns!")
    if not set(merged["track_type"]).issubset(ALLOWED_TRACK_TYPES):
        invalid_types = sorted(set(merged["track_type"]) - ALLOWED_TRACK_TYPES)
        raise ValueError(f"Invalid track_type values found: {invalid_types}")

    return merged[DIM_TRACK_COLS].sort_values("track_id").reset_index(drop=True)


def build_dim_races(sliced: pd.DataFrame, dim_tracks_df: pd.DataFrame) -> pd.DataFrame:
    track_id_map = dict(zip(TRACK_LOOKUP["Track"], TRACK_LOOKUP["track_id"]))
    races = sliced[["Season", "Race", "Track", "Name"]].drop_duplicates().copy()
    races["track_id"] = races["Track"].map(track_id_map)
    races["season_year"] = races["Season"].astype(int)
    races["race_number"] = races["Race"].astype(int)
    races["race_id"] = races.apply(
        lambda r: f"{int(r['season_year'])}_{int(r['race_number']):02d}", axis=1
    )
    races["race_name"] = races["Name"].astype(str)
    races["is_playoff"] = races["race_number"].between(27, 36)
    races["is_crown_jewel"] = races.apply(_is_crown_jewel, axis=1)

    valid_track_ids = set(dim_tracks_df["track_id"])
    if races["track_id"].isna().any():
        raise ValueError("Unmapped Track in dim_races!")
    if not set(races["track_id"]).issubset(valid_track_ids):
        raise ValueError("Foreign key mismatch with dim_tracks!")
    if not races["race_id"].is_unique:
        raise ValueError("Duplicate race_id generated!")
    if races.duplicated(subset=["season_year", "race_number"]).any():
        raise ValueError("Duplicate (season_year, race_number) found!")
    if races[DIM_RACE_COLS].isna().any().any():
        raise ValueError("Null value in dim_races columns!")

    return (
        races[DIM_RACE_COLS]
        .sort_values(["season_year", "race_number"])
        .reset_index(drop=True)
    )


def init_and_load_warehouse(
    db_path: Path,
    schema_path: Path,
    dim_tracks_df: pd.DataFrame,
    dim_races_df: pd.DataFrame,
) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    schema_sql = schema_path.read_text(encoding="utf-8")

    with duckdb.connect(str(db_path)) as conn:
        conn.register("dim_tracks_df", dim_tracks_df)
        conn.register("dim_races_df", dim_races_df)

        conn.execute("BEGIN TRANSACTION;")
        try:
            # Drop child tables before parent tables so FK constraints never block reloads,
            # then recreate exact tables/constraints from schema.sql and insert fresh rows.
            conn.execute("DROP TABLE IF EXISTS fact_broadcast_metrics;")
            conn.execute("DROP TABLE IF EXISTS dim_races;")
            conn.execute("DROP TABLE IF EXISTS dim_tracks;")
            conn.execute(schema_sql)

            conn.execute(
                """
                INSERT INTO dim_tracks (
                    track_id,
                    canonical_name,
                    surface,
                    length_miles,
                    track_type,
                    is_drafting_pack
                )
                SELECT
                    track_id,
                    canonical_name,
                    surface,
                    length_miles,
                    track_type,
                    is_drafting_pack
                FROM dim_tracks_df;
                """
            )

            conn.execute(
                """
                INSERT INTO dim_races (
                    race_id,
                    season_year,
                    race_number,
                    track_id,
                    race_name,
                    is_playoff,
                    is_crown_jewel
                )
                SELECT
                    race_id,
                    season_year,
                    race_number,
                    track_id,
                    race_name,
                    is_playoff,
                    is_crown_jewel
                FROM dim_races_df;
                """
            )
            conn.execute("COMMIT;")
        except Exception:
            conn.execute("ROLLBACK;")
            raise

        track_count = conn.execute("SELECT COUNT(*) FROM dim_tracks;").fetchone()[0]
        race_count = conn.execute("SELECT COUNT(*) FROM dim_races;").fetchone()[0]
        print(f"Loaded {track_count} rows into dim_tracks and {race_count} rows into dim_races.")

def main() -> None:
    sliced = load_source_slice(PARQUET_PATH, min_season=2022)
    dim_tracks_df = build_dim_tracks(sliced)
    dim_races_df = build_dim_races(sliced, dim_tracks_df)
    init_and_load_warehouse(DB_PATH, SCHEMA_PATH, dim_tracks_df, dim_races_df)


if __name__ == "__main__":
    main()