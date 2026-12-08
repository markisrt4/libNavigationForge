# SPDX-FileCopyrightText: 2026 Mark G. Russell
# SPDX-License-Identifier: MIT

"""! @brief Domain models and contracts for resolving street addresses."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from navigationforge.geospatial import GeoPoint


@dataclass(frozen=True, slots=True)
class GeocodedLocation:
    """! @brief A geographic location resolved from a human-readable address."""

    formatted_address: str
    position: GeoPoint

    def __post_init__(self) -> None:
        """! @brief Reject an empty formatted address.

        @param self Resolved location being validated.
        """
        if not self.formatted_address.strip():
            raise ValueError("formatted_address must not be empty")


class GeocoderIf(Protocol):
    """! @brief Resolve a human-readable address to a geographic location."""

    def geocode(self, address: str) -> GeocodedLocation | None:
        """! @brief Resolve address, returning None when no suitable match exists.

        @param self Geocoder implementation receiving the request.
        @param address Human-readable address to resolve.
        @return Matching geographic location or None.
        """
        ...
