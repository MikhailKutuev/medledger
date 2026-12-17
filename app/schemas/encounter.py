import uuid
from datetime import datetime
from typing import ClassVar, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.base import PatchModel

EncounterStatus = Literal["planned", "in-progress", "finished", "cancelled"]


class EncounterCreate(BaseModel):
    status: EncounterStatus = "in-progress"
    reason: str = Field(min_length=1, max_length=500)
    notes: str | None = None
    started_at: datetime
    ended_at: datetime | None = None

    @model_validator(mode="after")
    def check_time_range(self) -> Self:
        if self.ended_at is not None and self.ended_at < self.started_at:
            raise ValueError("ended_at must not be earlier than started_at")
        return self


class EncounterUpdate(PatchModel):
    non_nullable: ClassVar[frozenset[str]] = frozenset(
        {"status", "reason", "started_at"}
    )

    status: EncounterStatus | None = None
    reason: str | None = Field(default=None, min_length=1, max_length=500)
    notes: str | None = None
    started_at: datetime | None = None
    ended_at: datetime | None = None


class EncounterRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    patient_id: uuid.UUID
    status: EncounterStatus
    reason: str
    notes: str | None
    started_at: datetime
    ended_at: datetime | None
    created_at: datetime
