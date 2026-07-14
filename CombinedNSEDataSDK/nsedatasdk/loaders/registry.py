"""
Loader registry.
"""

from __future__ import annotations

from .base import BaseLoader


class LoaderRegistry:

    def __init__(self):

        self._loaders: list[BaseLoader] = []

    def register(
        self,
        loader: BaseLoader,
    ) -> None:

        self._loaders.append(loader)

    def find(
        self,
        endpoint: str,
    ) -> BaseLoader | None:

        for loader in self._loaders:

            if loader.can_load(endpoint):
                return loader

        return None

