import uuid
from datetime import date, datetime
from typing import ClassVar, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.base import PatchModel

ConditionStatus = Literal[
    "active", "recurrence", "relapse", "inactive", "remission", "resolved"
]


class ConditionCreate(BaseModel):
    encounter_id: uuid.UUID | None = None
    description: str = Field(min_length=1, max_length=500)
    code: str | None = Field(default=None, max_length=20)
    clinical_status: ConditionStatus = "active"
    onset_date: date | None = None
    abatement_date: date | None = None
    notes: str | None = None

    @model_validator(mode="after")
    def check_date_range(self) -> Self:
        if (
            self.onset_date is not None
            and self.abatement_date is not None
            and self.abatement_date < self.onset_date
        ):
            raise ValueError("abatement_date must not be earlier than onset_date")
        return self


class ConditionUpdate(PatchModel):
    non_nullable: ClassVar[frozenset[str]] = frozenset(
        {"description", "clinical_status"}
    )

    encounter_id: uuid.UUID | None = None
    description: str | None = Field(default=None, min_length=1, max_length=500)
    code: str | None = Field(default=None, max_length=20)
    clinical_status: ConditionStatus | None = None
    onset_date: date | None = None
    abatement_date: date | None = None
    notes: str | None = None


class ConditionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    patient_id: uuid.UUID
    encounter_id: uuid.UUID | None
    description: str
    code: str | None
    clinical_status: ConditionStatus
    onset_date: date | None
    abatement_date: date | None
    notes: str | None
    created_at: datetime
