# SPDX-FileCopyrightText: 2026 Mark G. Russell
# SPDX-License-Identifier: MIT

"""! @brief Source contract for normalized geographic position updates."""

from abc import ABC, abstractmethod
from collections.abc import Callable

from navigationforge.navigation_state import PositionState

PositionStateCallback = Callable[[PositionState], None]


class PositionSourceIf(ABC):
    """! @brief Publish positions independently of the underlying provider."""

    @abstractmethod
    def start(self, callback: PositionStateCallback) -> None:
        """! @brief Start publishing normalized position snapshots.

        @param self Position provider instance.
        @param callback Consumer invoked for each available position snapshot.
        """
        ...

    @abstractmethod
    def stop(self) -> None:
        """! @brief Stop publishing position snapshots.

        @param self Position provider instance.
        """
        ...
