import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.patients import get_patient_or_404
from app.db import get_db
from app.models import Condition, Encounter
from app.schemas.condition import (
    ConditionCreate,
    ConditionRead,
    ConditionStatus,
    ConditionUpdate,
)

router = APIRouter(tags=["conditions"])

DbSession = Annotated[Session, Depends(get_db)]


def get_condition_or_404(db: Session, condition_id: uuid.UUID) -> Condition:
    condition = db.get(Condition, condition_id)
    if condition is None:
        raise HTTPException(status_code=404, detail="Condition not found")
    return condition


def check_encounter_belongs_to_patient(
    db: Session, encounter_id: uuid.UUID, patient_id: uuid.UUID
) -> None:
    encounter = db.get(Encounter, encounter_id)
    if encounter is None or encounter.patient_id != patient_id:
        raise HTTPException(
            status_code=422, detail="Encounter not found for this patient"
        )


def check_date_range(condition: Condition) -> None:
    if (
        condition.onset_date is not None
        and condition.abatement_date is not None
        and condition.abatement_date < condition.onset_date
    ):
        raise HTTPException(
            status_code=422,
            detail="abatement_date must not be earlier than onset_date",
        )


@router.post(
    "/patients/{patient_id}/conditions",
    response_model=ConditionRead,
    status_code=201,
)
def create_condition(
    patient_id: uuid.UUID, data: ConditionCreate, db: DbSession
) -> Condition:
    get_patient_or_404(db, patient_id)
    if data.encounter_id is not None:
        check_encounter_belongs_to_patient(db, data.encounter_id, patient_id)
    condition = Condition(patient_id=patient_id, **data.model_dump())
    db.add(condition)
    db.commit()
    db.refresh(condition)
    return condition


@router.get("/patients/{patient_id}/conditions", response_model=list[ConditionRead])
def list_conditions(
    patient_id: uuid.UUID,
    db: DbSession,
    clinical_status: ConditionStatus | None = None,
    encounter_id: uuid.UUID | None = None,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[Condition]:
    get_patient_or_404(db, patient_id)
    query = select(Condition).where(Condition.patient_id == patient_id)
    if clinical_status is not None:
        query = query.where(Condition.clinical_status == clinical_status)
    if encounter_id is not None:
        query = query.where(Condition.encounter_id == encounter_id)
    query = query.order_by(Condition.created_at.desc()).offset(skip).limit(limit)
    return list(db.scalars(query))


@router.get("/conditions/{condition_id}", response_model=ConditionRead)
def get_condition(condition_id: uuid.UUID, db: DbSession) -> Condition:
    return get_condition_or_404(db, condition_id)


@router.patch("/conditions/{condition_id}", response_model=ConditionRead)
def update_condition(
    condition_id: uuid.UUID, data: ConditionUpdate, db: DbSession
) -> Condition:
    condition = get_condition_or_404(db, condition_id)
    changes = data.model_dump(exclude_unset=True)
    if changes.get("encounter_id") is not None:
        check_encounter_belongs_to_patient(
            db, changes["encounter_id"], condition.patient_id
        )
    for field, value in changes.items():
        setattr(condition, field, value)
    check_date_range(condition)
    db.commit()
    db.refresh(condition)
    return condition


@router.delete("/conditions/{condition_id}", status_code=204)
def delete_condition(condition_id: uuid.UUID, db: DbSession) -> None:
    condition = get_condition_or_404(db, condition_id)
    db.delete(condition)
    db.commit()
