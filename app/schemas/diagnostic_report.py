import uuid
from datetime import datetime
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

ReportStatus = Literal[
    "registered", "partial", "preliminary", "final", "amended", "cancelled"
]


class DiagnosticReportCreate(BaseModel):
    encounter_id: uuid.UUID | None = None
    title: str = Field(min_length=1, max_length=200)
    status: ReportStatus = "final"
    conclusion: str = Field(min_length=1)
    performer: str | None = Field(default=None, max_length=200)
    issued_at: datetime


class DiagnosticReportUpdate(BaseModel):
    encounter_id: uuid.UUID | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    status: ReportStatus | None = None
    conclusion: str | None = Field(default=None, min_length=1)
    performer: str | None = Field(default=None, max_length=200)
    issued_at: datetime | None = None

    @model_validator(mode="after")
    def reject_null_for_required_fields(self) -> Self:
        for field in ("title", "status", "conclusion", "issued_at"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class DiagnosticReportRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    patient_id: uuid.UUID
    encounter_id: uuid.UUID | None
    title: str
    status: ReportStatus
    conclusion: str
    performer: str | None
    issued_at: datetime
    created_at: datetime
