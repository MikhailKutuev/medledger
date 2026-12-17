import uuid
from datetime import datetime
from typing import ClassVar, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.base import PatchModel

ObservationStatus = Literal["registered", "preliminary", "final", "amended", "cancelled"]


class ObservationCreate(BaseModel):
    encounter_id: uuid.UUID | None = None
    name: str = Field(min_length=1, max_length=200)
    code: str | None = Field(default=None, max_length=30)
    status: ObservationStatus = "final"
    value_number: float | None = None
    value_text: str | None = Field(default=None, min_length=1, max_length=500)
    unit: str | None = Field(default=None, max_length=20)
    observed_at: datetime
    notes: str | None = None

    @model_validator(mode="after")
    def check_has_value(self) -> Self:
        if self.value_number is None and self.value_text is None:
            raise ValueError("either value_number or value_text is required")
        return self


class ObservationUpdate(PatchModel):
    non_nullable: ClassVar[frozenset[str]] = frozenset(
        {"name", "status", "observed_at"}
    )

    encounter_id: uuid.UUID | None = None
    name: str | None = Field(default=None, min_length=1, max_length=200)
    code: str | None = Field(default=None, max_length=30)
    status: ObservationStatus | None = None
    value_number: float | None = None
    value_text: str | None = Field(default=None, min_length=1, max_length=500)
    unit: str | None = Field(default=None, max_length=20)
    observed_at: datetime | None = None
    notes: str | None = None


class ObservationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    patient_id: uuid.UUID
    encounter_id: uuid.UUID | None
    name: str
    code: str | None
    status: ObservationStatus
    value_number: float | None
    value_text: str | None
    unit: str | None
    observed_at: datetime
    notes: str | None
    created_at: datetime
