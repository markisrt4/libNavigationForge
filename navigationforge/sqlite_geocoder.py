# SPDX-FileCopyrightText: 2026 Mark G. Russell
# SPDX-License-Identifier: MIT

"""! @brief Resolve addresses and places from a local SQLite search database."""

from __future__ import annotations

import re
import sqlite3
from contextlib import closing
from pathlib import Path

from navigationforge.geocoding import GeocodedLocation
from navigationforge.geospatial import GeoPoint

_ADDRESS_RE = re.compile(
    r"^\s*(?P<number>\S+)\s+(?P<street>[^,]+?)"
    r"(?:\s*,\s*(?P<city>[^,]+))?"
    r"(?:\s*,\s*(?P<state>[^,]+))?\s*$"
)


class SqliteGeocoder:
    """! @brief Query the address and place tables in a deployed ORC search index."""

    def __init__(self, database: str | Path) -> None:
        """! @brief Configure the database path without opening the database.

        @param self Geocoder being initialized.
        @param database Path to the deployed SQLite search index.
        """
        self._database = Path(database).absolute()

    def geocode(self, address: str) -> GeocodedLocation | None:
        """! @brief Resolve a case-insensitive address or exact place name.

        @param self Geocoder receiving the query.
        @param address Street address with optional comma-separated city and state, or place name.
        @return A formatted address and position, or None if the query has no match.
        """
        query = address.strip()
        if not query:
            return None

        match = _ADDRESS_RE.match(query)
        if match:
            result = self._find_address(
                match.group("number"),
                match.group("street"),
                match.group("city"),
                match.group("state"),
            )
            if result is not None:
                return result
        return self._find_place(query)

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(
            f"{self._database.as_uri()}?mode=ro",
            uri=True,
        )
        connection.row_factory = sqlite3.Row
        return connection

    def _find_address(
        self,
        number: str,
        street: str,
        city: str | None,
        state: str | None,
    ) -> GeocodedLocation | None:
        clauses = [
            "house_number = ? COLLATE NOCASE",
            "street = ? COLLATE NOCASE",
        ]
        values: list[str] = [number.strip(), street.strip()]
        if city:
            clauses.append("city = ? COLLATE NOCASE")
            values.append(city.strip())
        if state:
            clauses.append("state = ? COLLATE NOCASE")
            values.append(state.strip())

        sql = "SELECT * FROM address WHERE " + " AND ".join(clauses) + " LIMIT 1"
        with closing(self._connect()) as connection:
            row = connection.execute(sql, values).fetchone()
        if row is None:
            return None

        parts = [
            f"{row['house_number']} {row['street']}",
            row["city"],
            row["state"],
            row["postcode"],
        ]
        return GeocodedLocation(
            formatted_address=", ".join(str(part) for part in parts if part),
            position=GeoPoint.from_degrees(float(row["latitude"]), float(row["longitude"])),
        )

    def _find_place(self, query: str) -> GeocodedLocation | None:
        with closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT * FROM place WHERE name = ? COLLATE NOCASE "
                "ORDER BY CASE kind "
                "WHEN 'city' THEN 0 WHEN 'town' THEN 1 "
                "WHEN 'village' THEN 2 ELSE 3 END LIMIT 1",
                (query,),
            ).fetchone()
        if row is None:
            return None

        parts = [row["name"], row["state"], row["country"]]
        return GeocodedLocation(
            formatted_address=", ".join(str(part) for part in parts if part),
            position=GeoPoint.from_degrees(float(row["latitude"]), float(row["longitude"])),
        )
