import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.conditions import check_encounter_belongs_to_patient
from app.api.patients import get_patient_or_404
from app.db import get_db
from app.models import Observation
from app.schemas.observation import (
    ObservationCreate,
    ObservationRead,
    ObservationUpdate,
)

router = APIRouter(tags=["observations"])

DbSession = Annotated[Session, Depends(get_db)]


def get_observation_or_404(db: Session, observation_id: uuid.UUID) -> Observation:
    observation = db.get(Observation, observation_id)
    if observation is None:
        raise HTTPException(status_code=404, detail="Observation not found")
    return observation


@router.post(
    "/patients/{patient_id}/observations",
    response_model=ObservationRead,
    status_code=201,
)
def create_observation(
    patient_id: uuid.UUID, data: ObservationCreate, db: DbSession
) -> Observation:
    get_patient_or_404(db, patient_id)
    if data.encounter_id is not None:
        check_encounter_belongs_to_patient(db, data.encounter_id, patient_id)
    observation = Observation(patient_id=patient_id, **data.model_dump())
    db.add(observation)
    db.commit()
    db.refresh(observation)
    return observation


@router.get(
    "/patients/{patient_id}/observations", response_model=list[ObservationRead]
)
def list_observations(
    patient_id: uuid.UUID,
    db: DbSession,
    code: str | None = None,
    encounter_id: uuid.UUID | None = None,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[Observation]:
    get_patient_or_404(db, patient_id)
    query = select(Observation).where(Observation.patient_id == patient_id)
    if code is not None:
        query = query.where(Observation.code == code)
    if encounter_id is not None:
        query = query.where(Observation.encounter_id == encounter_id)
    query = query.order_by(Observation.observed_at.desc()).offset(skip).limit(limit)
    return list(db.scalars(query))


@router.get("/observations/{observation_id}", response_model=ObservationRead)
def get_observation(observation_id: uuid.UUID, db: DbSession) -> Observation:
    return get_observation_or_404(db, observation_id)


@router.patch("/observations/{observation_id}", response_model=ObservationRead)
def update_observation(
    observation_id: uuid.UUID, data: ObservationUpdate, db: DbSession
) -> Observation:
    observation = get_observation_or_404(db, observation_id)
    changes = data.model_dump(exclude_unset=True)
    if changes.get("encounter_id") is not None:
        check_encounter_belongs_to_patient(
            db, changes["encounter_id"], observation.patient_id
        )
    for field, value in changes.items():
        setattr(observation, field, value)
    if observation.value_number is None and observation.value_text is None:
        raise HTTPException(
            status_code=422, detail="either value_number or value_text is required"
        )
    db.commit()
    db.refresh(observation)
    return observation


@router.delete("/observations/{observation_id}", status_code=204)
def delete_observation(observation_id: uuid.UUID, db: DbSession) -> None:
    observation = get_observation_or_404(db, observation_id)
    db.delete(observation)
    db.commit()
