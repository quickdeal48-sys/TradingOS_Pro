from __future__ import annotations

from typing import Any

from .default_parameters import DEFAULT_PARAMETERS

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

        endpoint_path = endpoint_info.get("path")

        if endpoint_path in DEFAULT_PARAMETERS:
            resolved.update(
                DEFAULT_PARAMETERS[endpoint_path]
            )

        for parameter in endpoint_info.get("parameters", []):

            name = parameter.get("name")

            if not name:
                continue

            if "default" in parameter:
                resolved.setdefault(
                    name,
                    parameter["default"],
                )

        if overrides:
            resolved.update(overrides)

        return resolved

