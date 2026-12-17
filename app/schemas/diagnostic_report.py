import uuid
from datetime import datetime
from typing import ClassVar, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.base import PatchModel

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


class DiagnosticReportUpdate(PatchModel):
    non_nullable: ClassVar[frozenset[str]] = frozenset(
        {"title", "status", "conclusion", "issued_at"}
    )

    encounter_id: uuid.UUID | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    status: ReportStatus | None = None
    conclusion: str | None = Field(default=None, min_length=1)
    performer: str | None = Field(default=None, max_length=200)
    issued_at: datetime | None = None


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
