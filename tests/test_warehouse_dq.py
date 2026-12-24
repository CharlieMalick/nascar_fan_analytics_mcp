from pathlib import Path
import re
import duckdb
import pytest

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "nascar_analytics.duckdb"

ALLOWED_TRACK_TYPES = {
    "Superspeedway",
    "Intermediate",
    "Short_Track",
    "Road_Course",
    "Unique_Oval_or_Dirt",
}

EXPECTED_UNIQUE_OVAL_OR_DIRT = {"POCONO", "INDY_OVAL", "BRISTOL_DIRT"}
UPPER_SNAKE_RE = re.compile(r"^[A-Z0-9]+(?:_[A-Z0-9]+)*$")
RACE_ID_RE = re.compile(r"^\d{4}_R\d{2}$")


@pytest.fixture(scope="module")
def conn():
    con = duckdb.connect(str(DB_PATH), read_only=True)
    yield con
    con.close()


def test_row_counts_and_id_conventions(conn):
    track_ids = [r[0] for r in conn.execute("SELECT track_id FROM dim_tracks").fetchall()]
    race_count = conn.execute("SELECT COUNT(*) FROM dim_races").fetchone()[0]

    assert len(track_ids) == 34
    assert race_count == 180
    assert "ATLANTA" in track_ids
    assert "GATEWAY" in track_ids

    for tid in track_ids:
        assert UPPER_SNAKE_RE.match(tid), f"track_id not UPPER_SNAKE_CASE: {tid}"


def test_track_type_and_mileage_rules(conn):
    tracks = conn.execute(
        """
        SELECT track_id, track_type, length_miles, surface, is_drafting_pack
        FROM dim_tracks
        """
    ).fetchall()

    actual_unique_tracks = set()

    for track_id, track_type, length_miles, surface, is_drafting_pack in tracks:
        assert track_type in ALLOWED_TRACK_TYPES, f"Invalid track_type on {track_id}: {track_type}"
        assert length_miles is not None and length_miles > 0, f"Invalid mileage on {track_id}: {length_miles}"

        if track_type == "Superspeedway":
            assert surface == "paved"
            assert length_miles >= 2.50, f"Superspeedway < 2.50 mi: {track_id} ({length_miles})"
            assert is_drafting_pack is True

        elif track_type == "Intermediate":
            assert surface == "paved"
            assert 1.25 <= length_miles <= 2.00, f"Intermediate outside [1.25, 2.00] mi: {track_id} ({length_miles})"
            assert is_drafting_pack is (track_id == "ATLANTA")

        elif track_type == "Short_Track":
            assert surface == "paved"
            assert length_miles < 1.10, f"Short_Track >= 1.10 mi: {track_id} ({length_miles})"
            assert is_drafting_pack is False

        elif track_type == "Road_Course":
            assert surface == "road"
            assert is_drafting_pack is False

        elif track_type == "Unique_Oval_or_Dirt":
            actual_unique_tracks.add(track_id)
            assert is_drafting_pack is False
            if track_id == "BRISTOL_DIRT":
                assert surface == "dirt"
            else:
                assert surface == "paved"

    assert actual_unique_tracks == EXPECTED_UNIQUE_OVAL_OR_DIRT


def test_crown_jewels(conn):
    rows = conn.execute(
        """
        SELECT race_id, season_year, track_id, race_name
        FROM dim_races
        WHERE is_crown_jewel = TRUE
        ORDER BY season_year, race_number
        """
    ).fetchall()

    # 5 Daytona 500s + 5 Coca-Cola 600s + 5 Southern 500s + 3 oval Brickyard 400s (2024-2026) = 18
    assert len(rows) == 18
    assert all(r[2] in {"DAYTONA", "CHARLOTTE_OVAL", "INDY_OVAL", "DARLINGTON"} for r in rows)


def test_keys_foreign_keys_and_non_nulls(conn):
    null_track_cols = conn.execute(
        """
        SELECT COUNT(*)
        FROM dim_tracks
        WHERE track_id IS NULL
           OR canonical_name IS NULL
           OR surface IS NULL
           OR length_miles IS NULL
           OR track_type IS NULL
           OR is_drafting_pack IS NULL
        """
    ).fetchone()[0]
    assert null_track_cols == 0

    orphan_races = conn.execute(
        """
        SELECT COUNT(*)
        FROM dim_races r
        LEFT JOIN dim_tracks t ON r.track_id = t.track_id
        WHERE t.track_id IS NULL
           OR r.race_id IS NULL
           OR r.season_year IS NULL
           OR r.race_number IS NULL
           OR r.track_id IS NULL
           OR r.race_name IS NULL
           OR r.is_playoff IS NULL
           OR r.is_crown_jewel IS NULL
        """
    ).fetchone()[0]
    assert orphan_races == 0

    distinct_race_ids = conn.execute("SELECT COUNT(DISTINCT race_id) FROM dim_races").fetchone()[0]
    distinct_season_race = conn.execute(
        "SELECT COUNT(DISTINCT (season_year, race_number)) FROM dim_races"
    ).fetchone()[0]
    assert distinct_race_ids == 180
    assert distinct_season_race == 180

    race_ids = [r[0] for r in conn.execute("SELECT race_id FROM dim_races").fetchall()]
    assert all(RACE_ID_RE.match(rid) for rid in race_ids)


def test_playoff_window_flag(conn):
    mismatches = conn.execute(
        """
        SELECT COUNT(*)
        FROM dim_races
        WHERE is_playoff != (race_number BETWEEN 27 AND 36)
        """
    ).fetchone()[0]
    assert mismatches == 0



def test_fact_broadcast_metrics_integrity(conn):
    fact_count, distinct_races, null_req, unexplained_short, stale_notes = conn.execute(
        """
        SELECT
            COUNT(*),
            COUNT(DISTINCT race_id),
            COUNT(*) FILTER (
                WHERE race_id IS NULL
                   OR distinct_leaders IS NULL
                   OR field_size IS NULL
                   OR scheduled_laps IS NULL
                   OR actual_laps IS NULL
            ),
            COUNT(*) FILTER (WHERE actual_laps < scheduled_laps AND broadcast_notes IS NULL),
            COUNT(*) FILTER (WHERE broadcast_notes IS NOT NULL AND actual_laps >= scheduled_laps)
        FROM fact_broadcast_metrics
        """
    ).fetchone()

    orphan_facts = conn.execute(
        """
        SELECT COUNT(*)
        FROM fact_broadcast_metrics f
        LEFT JOIN dim_races r ON f.race_id = r.race_id
        WHERE r.race_id IS NULL
        """
    ).fetchone()[0]

    assert fact_count == 180
    assert distinct_races == 180
    assert null_req == 0
    assert unexplained_short == 0, "A short race has no explanation in broadcast_notes"
    assert stale_notes == 0, "A broadcast_notes entry exists on a race that was not short"
    assert orphan_facts == 0