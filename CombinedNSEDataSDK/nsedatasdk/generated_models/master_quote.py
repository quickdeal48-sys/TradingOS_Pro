from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, RootModel

"""Generated from /api/master-quote samples."""

class MasterQuoteResponse(RootModel[list[str]]):
    root: list[str]

