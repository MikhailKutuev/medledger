import uuid

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import Encounter


def check_encounter_belongs_to_patient(
    db: Session, encounter_id: uuid.UUID, patient_id: uuid.UUID
) -> None:
    encounter = db.get(Encounter, encounter_id)
    if encounter is None or encounter.patient_id != patient_id:
        raise HTTPException(
            status_code=422, detail="Encounter not found for this patient"
        )
