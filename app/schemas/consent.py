import uuid
from datetime import UTC, datetime
from typing import Self

from pydantic import BaseModel, ConfigDict, field_validator, model_validator


class ConsentCreate(BaseModel):
    clinician_id: uuid.UUID
    expires_at: datetime | None = None
    open_ended: bool = False

    @field_validator("expires_at")
    @classmethod
    def check_expiry(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("expires_at must include a timezone")
        value = value.astimezone(UTC)
        if value <= datetime.now(UTC):
            raise ValueError("expires_at must be in the future")
        return value

    @model_validator(mode="after")
    def check_term_is_explicit(self) -> Self:
        if self.open_ended and self.expires_at is not None:
            raise ValueError("open_ended consent must not have expires_at")
        if not self.open_ended and self.expires_at is None:
            raise ValueError("either expires_at or open_ended=true is required")
        return self


class ConsentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    patient_id: uuid.UUID
    clinician_id: uuid.UUID
    granted_at: datetime
    expires_at: datetime | None
    revoked_at: datetime | None
    open_ended: bool
    is_active: bool


class ClinicianRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
