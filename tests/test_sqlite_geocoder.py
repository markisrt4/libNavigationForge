# SPDX-FileCopyrightText: 2026 Mark G. Russell
# SPDX-License-Identifier: MIT

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from navigationforge.geocoding import GeocoderIf
from navigationforge.geospatial import GeoPoint
from navigationforge.sqlite_geocoder import SqliteGeocoder


def test_resolves_existing_address_and_place_tables(tmp_path: Path) -> None:
    database = tmp_path / "search #1.sqlite"
    with closing(sqlite3.connect(database)) as connection:
        # Relevant tables and indexes from ORC's poi_index._create_schema.
        connection.executescript("""
            CREATE TABLE address (
                id TEXT PRIMARY KEY, house_number TEXT, street TEXT, unit TEXT,
                city TEXT, state TEXT, postcode TEXT, country TEXT,
                latitude REAL NOT NULL, longitude REAL NOT NULL
            );
            CREATE INDEX address_street_house ON address(street COLLATE NOCASE, house_number);
            CREATE INDEX address_city ON address(city COLLATE NOCASE);
            CREATE INDEX address_lat_lon ON address(latitude, longitude);
            CREATE TABLE place (
                id TEXT PRIMARY KEY, name TEXT NOT NULL, kind TEXT, state TEXT, country TEXT,
                latitude REAL NOT NULL, longitude REAL NOT NULL
            );
            CREATE INDEX place_name ON place(name COLLATE NOCASE);
            CREATE INDEX place_kind ON place(kind);
            INSERT INTO address VALUES (
                'a1', '10', 'Main St', NULL, 'Detroit', 'MI', '48201', 'US', 42.3, -83.1
            );
            INSERT INTO place VALUES ('p1', 'Detroit', 'village', 'TX', 'US', 33.7, -95.3);
            INSERT INTO place VALUES ('p2', 'Detroit', 'city', 'MI', 'US', 42.33, -83.04);
        """)

    geocoder: GeocoderIf = SqliteGeocoder(database)
    address = geocoder.geocode(" 10 main st, detroit, mi ")
    assert address is not None
    assert address.formatted_address == "10 Main St, Detroit, MI, 48201"
    assert address.position == GeoPoint.from_degrees(42.3, -83.1)
    place = geocoder.geocode("detroit")
    assert place is not None
    assert place.formatted_address == "Detroit, MI, US"
    assert place.position == GeoPoint.from_degrees(42.33, -83.04)
    assert geocoder.geocode("10 Main St, Detroit, TX") is None
    assert geocoder.geocode("   ") is None


def test_missing_search_database_is_not_created(tmp_path: Path) -> None:
    database = tmp_path / "missing.sqlite"
    with pytest.raises(sqlite3.OperationalError):
        SqliteGeocoder(database).geocode("Detroit")
    assert not database.exists()
