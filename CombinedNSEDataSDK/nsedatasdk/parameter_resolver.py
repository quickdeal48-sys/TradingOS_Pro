from __future__ import annotations

from typing import Any


class ParameterResolver:
    """
    Resolves request parameters for NSE endpoints.

    Version 1:
    - Reads parameter definitions from endpoint intelligence.
    - Applies default values.
    - Applies user overrides.
    """

    def __init__(self, endpoint_intelligence: dict[str, Any]) -> None:
        self.endpoint_intelligence = endpoint_intelligence

    def resolve(
        self,
        endpoint_info: dict[str, Any],
        overrides: dict[str, Any] | None = None,
    ) -> dict[str, Any]:

        resolved: dict[str, Any] = {}

        for parameter in endpoint_info.get("parameters", []):

            name = parameter.get("name")

            if not name:
                continue

            if "default" in parameter:
                resolved[name] = parameter["default"]

        if overrides:
            resolved.update(overrides)

        return resolved

