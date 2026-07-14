"""
Base classes for database loaders.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any


class BaseLoader(ABC):
    """
    Base class for all Information Asset loaders.
    """

    @abstractmethod
    def can_load(self, endpoint: str) -> bool:
        """Return True if this loader handles the endpoint."""
        ...

    @abstractmethod
    def parse(
        self,
        payload: dict[str, Any],
        metadata: dict[str, Any],
    ) -> list[dict[str, Any]]:
        """
        Convert one payload into database-ready rows.
        """
        ...

    @abstractmethod
    def table_name(self) -> str:
        """
        Target database table.
        """
        ...

