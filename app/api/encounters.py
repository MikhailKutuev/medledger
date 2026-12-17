import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.patients import get_patient_or_404
from app.db import get_db
from app.models import Encounter
from app.schemas.encounter import EncounterCreate, EncounterRead, EncounterUpdate

router = APIRouter(tags=["encounters"])

DbSession = Annotated[Session, Depends(get_db)]


def get_encounter_or_404(db: Session, encounter_id: uuid.UUID) -> Encounter:
    encounter = db.get(Encounter, encounter_id)
    if encounter is None:
        raise HTTPException(status_code=404, detail="Encounter not found")
    return encounter


def as_utc(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def check_time_range(encounter: Encounter) -> None:
    if encounter.ended_at is not None and as_utc(encounter.ended_at) < as_utc(
        encounter.started_at
    ):
        raise HTTPException(
            status_code=422,
            detail="ended_at must not be earlier than started_at",
        )


@router.post(
    "/patients/{patient_id}/encounters",
    response_model=EncounterRead,
    status_code=201,
)
def create_encounter(
    patient_id: uuid.UUID, data: EncounterCreate, db: DbSession
) -> Encounter:
    get_patient_or_404(db, patient_id)
    encounter = Encounter(patient_id=patient_id, **data.model_dump())
    db.add(encounter)
    db.commit()
    db.refresh(encounter)
    return encounter


@router.get(
    "/patients/{patient_id}/encounters", response_model=list[EncounterRead]
)
def list_encounters(
    patient_id: uuid.UUID,
    db: DbSession,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[Encounter]:
    get_patient_or_404(db, patient_id)
    query = (
        select(Encounter)
        .where(Encounter.patient_id == patient_id)
        .order_by(Encounter.started_at.desc())
        .offset(skip)
        .limit(limit)
    )
    return list(db.scalars(query))


@router.get("/encounters/{encounter_id}", response_model=EncounterRead)
def get_encounter(encounter_id: uuid.UUID, db: DbSession) -> Encounter:
    return get_encounter_or_404(db, encounter_id)


@router.patch("/encounters/{encounter_id}", response_model=EncounterRead)
def update_encounter(
    encounter_id: uuid.UUID, data: EncounterUpdate, db: DbSession
) -> Encounter:
    encounter = get_encounter_or_404(db, encounter_id)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(encounter, field, value)
    check_time_range(encounter)
    db.commit()
    db.refresh(encounter)
    return encounter


@router.delete("/encounters/{encounter_id}", status_code=204)
def delete_encounter(encounter_id: uuid.UUID, db: DbSession) -> None:
    encounter = get_encounter_or_404(db, encounter_id)
    db.delete(encounter)
    db.commit()
