# SPDX-FileCopyrightText: 2026 Mark G. Russell
# SPDX-License-Identifier: MIT

"""! @brief Source contract for normalized ground-motion updates."""

from abc import ABC, abstractmethod
from collections.abc import Callable

from navigationforge.navigation_state import GroundMotionState

GroundMotionStateCallback = Callable[[GroundMotionState], None]


class GroundMotionSourceIf(ABC):
    """! @brief Publish ground motion independently of the underlying provider."""

    @abstractmethod
    def start(self, callback: GroundMotionStateCallback) -> None:
        """! @brief Start publishing normalized ground-motion snapshots.

        @param self Ground-motion provider.
        @param callback Callback invoked for each normalized ground-motion update.
        """
        ...

    @abstractmethod
    def stop(self) -> None:
        """! @brief Stop publishing ground-motion snapshots.

        @param self Ground-motion provider.
        """
        ...
