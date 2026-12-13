from pathlib import Path
import duckdb
import pytest

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "nascar_analytics.duckdb"

ALLOWED_TRACK_TYPES = {
    "superspeedway",
    "intermediate",
    "short_track",
    "road_course",
    "street_course",
}


@pytest.fixture(scope="module")
def conn():
    con = duckdb.connect(str(DB_PATH), read_only=True)
    yield con
    con.close()


def test_crown_jewel_count_and_seasons(conn):
    rows = conn.execute(
        """
        SELECT season_year, track_id, race_name
        FROM dim_races
        WHERE is_crown_jewel = TRUE
        ORDER BY season_year, race_number
        """
    ).fetchall()

    assert len(rows) == 18

    seasons = [r[0] for r in rows]
    for yr in range(2022, 2027):
        assert seasons.count(yr) >= 3


def test_track_type_allowed_and_mileage_rules(conn):
    tracks = conn.execute(
        """
        SELECT track_id, track_type, length_miles, surface, is_drafting_pack
        FROM dim_tracks
        """
    ).fetchall()

    assert len(tracks) == 34

    for track_id, track_type, length_miles, surface, is_drafting_pack in tracks:
        assert track_type in ALLOWED_TRACK_TYPES, f"Unexpected track_type for {track_id}: {track_type}"
        assert length_miles is not None and length_miles > 0, f"Invalid length for {track_id}: {length_miles}"

        if track_type == "short_track":
            assert length_miles <= 1.25, f"Short track too long: {track_id} ({length_miles})"
        elif track_type == "intermediate":
            assert 1.25 < length_miles <= 2.5, f"Intermediate out of range: {track_id} ({length_miles})"
        elif track_type == "superspeedway":
            assert length_miles >= 2.5, f"Superspeedway too short: {track_id} ({length_miles})"
            assert is_drafting_pack is True
        elif track_type in ("road_course", "street_course"):
            assert surface == "road", f"Expected road surface for {track_id}, got {surface}"