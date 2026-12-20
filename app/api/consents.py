import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.access import has_active_consent
from app.api.deps import CurrentUser
from app.db import get_db
from app.models import Consent, User
from app.schemas.consent import ClinicianRead, ConsentCreate, ConsentRead

router = APIRouter(tags=["consents"])

DbSession = Annotated[Session, Depends(get_db)]


def patient_id_of(user: User) -> uuid.UUID:
    if user.role != "patient" or user.patient_id is None:
        raise HTTPException(
            status_code=403, detail="Only patients can manage their consents"
        )
    return user.patient_id


@router.get("/clinicians", response_model=list[ClinicianRead])
def list_clinicians(_user: CurrentUser, db: DbSession) -> list[User]:
    query = (
        select(User)
        .where(User.role == "clinician", User.is_active.is_(True))
        .order_by(User.email)
    )
    return list(db.scalars(query))


@router.post("/consents", response_model=ConsentRead, status_code=201)
def grant_consent(data: ConsentCreate, user: CurrentUser, db: DbSession) -> Consent:
    patient_id = patient_id_of(user)
    clinician = db.get(User, data.clinician_id)
    if clinician is None or clinician.role != "clinician" or not clinician.is_active:
        raise HTTPException(status_code=404, detail="Clinician not found")
    if has_active_consent(db, clinician.id, patient_id):
        raise HTTPException(
            status_code=409,
            detail="An active consent for this clinician already exists",
        )
    consent = Consent(
        patient_id=patient_id,
        clinician_id=clinician.id,
        expires_at=data.expires_at,
    )
    db.add(consent)
    db.commit()
    db.refresh(consent)
    return consent


@router.get("/consents", response_model=list[ConsentRead])
def list_consents(
    user: CurrentUser,
    db: DbSession,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[Consent]:
    if user.role == "patient" and user.patient_id is not None:
        scope = Consent.patient_id == user.patient_id
    elif user.role == "clinician":
        scope = Consent.clinician_id == user.id
    else:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    query = (
        select(Consent)
        .where(scope)
        .order_by(Consent.granted_at.desc())
        .offset(skip)
        .limit(limit)
    )
    return list(db.scalars(query))


@router.post("/consents/{consent_id}/revoke", response_model=ConsentRead)
def revoke_consent(consent_id: uuid.UUID, user: CurrentUser, db: DbSession) -> Consent:
    patient_id = patient_id_of(user)
    consent = db.get(Consent, consent_id)
    if consent is None or consent.patient_id != patient_id:
        raise HTTPException(status_code=404, detail="Consent not found")
    if consent.revoked_at is None:
        consent.revoked_at = datetime.now(UTC)
        db.commit()
        db.refresh(consent)
    return consent
