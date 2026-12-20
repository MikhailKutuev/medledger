import uuid
from datetime import UTC, datetime

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import Consent


def has_active_consent(
    db: Session,
    clinician_id: uuid.UUID,
    patient_id: uuid.UUID,
    now: datetime | None = None,
) -> bool:
    moment = now or datetime.now(UTC)
    query = (
        select(Consent.id)
        .where(
            Consent.clinician_id == clinician_id,
            Consent.patient_id == patient_id,
            Consent.revoked_at.is_(None),
            or_(Consent.expires_at.is_(None), Consent.expires_at > moment),
        )
        .limit(1)
    )
    return db.scalar(query) is not None
