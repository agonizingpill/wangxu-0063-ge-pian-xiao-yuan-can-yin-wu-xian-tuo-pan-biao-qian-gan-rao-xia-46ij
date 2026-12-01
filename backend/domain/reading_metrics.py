"""Bound already-collected scanner summaries without controlling any device."""
from datetime import datetime

from pydantic import BaseModel, Field, model_validator

from domain.catalog import Code


class Metrics(BaseModel):
    polls: int = Field(ge=2,le=2000)
    successes: int = Field(ge=0,le=2000)
    elapsed_gap: float = Field(ge=0,le=5000,allow_inf_nan=False)
    variation: float = Field(ge=0,le=120,allow_inf_nan=False)

    @model_validator(mode="after")
    def poll_consistency(self):
        if self.successes>self.polls:
            raise ValueError("Successful reports exceed samples")
        return self


class History(Metrics):
    code: str = Field(pattern=Code)
    lane: str = Field(pattern=Code)
    receiver_key: str | None = Field(default=None, pattern=Code)
    recorded_at: datetime | None = None


class Scan(Metrics):
    code: str = Field(pattern=Code)
    lane: str = Field(pattern=Code)
    tag: str = Field(pattern=Code)
    receiver_key: str = Field(pattern=Code)
    recorded_at: datetime | None = None
    replaces: str | None = Field(default=None, pattern=Code)


def vector(row):
    return [1-row["successes"]/row["polls"],row["elapsed_gap"],row["variation"]]
