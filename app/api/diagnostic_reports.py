import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.common import check_encounter_belongs_to_patient
from app.api.patients import get_patient_or_404
from app.db import get_db
from app.models import DiagnosticReport
from app.schemas.diagnostic_report import (
    DiagnosticReportCreate,
    DiagnosticReportRead,
    DiagnosticReportUpdate,
    ReportStatus,
)

router = APIRouter(tags=["diagnostic reports"])

DbSession = Annotated[Session, Depends(get_db)]


def get_report_or_404(db: Session, report_id: uuid.UUID) -> DiagnosticReport:
    report = db.get(DiagnosticReport, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Diagnostic report not found")
    return report


@router.post(
    "/patients/{patient_id}/reports",
    response_model=DiagnosticReportRead,
    status_code=201,
)
def create_report(
    patient_id: uuid.UUID, data: DiagnosticReportCreate, db: DbSession
) -> DiagnosticReport:
    get_patient_or_404(db, patient_id)
    if data.encounter_id is not None:
        check_encounter_belongs_to_patient(db, data.encounter_id, patient_id)
    report = DiagnosticReport(patient_id=patient_id, **data.model_dump())
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


@router.get(
    "/patients/{patient_id}/reports", response_model=list[DiagnosticReportRead]
)
def list_reports(
    patient_id: uuid.UUID,
    db: DbSession,
    status: ReportStatus | None = None,
    encounter_id: uuid.UUID | None = None,
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[DiagnosticReport]:
    get_patient_or_404(db, patient_id)
    query = select(DiagnosticReport).where(DiagnosticReport.patient_id == patient_id)
    if status is not None:
        query = query.where(DiagnosticReport.status == status)
    if encounter_id is not None:
        query = query.where(DiagnosticReport.encounter_id == encounter_id)
    query = query.order_by(DiagnosticReport.issued_at.desc()).offset(skip).limit(limit)
    return list(db.scalars(query))


@router.get("/reports/{report_id}", response_model=DiagnosticReportRead)
def get_report(report_id: uuid.UUID, db: DbSession) -> DiagnosticReport:
    return get_report_or_404(db, report_id)


@router.patch("/reports/{report_id}", response_model=DiagnosticReportRead)
def update_report(
    report_id: uuid.UUID, data: DiagnosticReportUpdate, db: DbSession
) -> DiagnosticReport:
    report = get_report_or_404(db, report_id)
    changes = data.model_dump(exclude_unset=True)
    if changes.get("encounter_id") is not None:
        check_encounter_belongs_to_patient(
            db, changes["encounter_id"], report.patient_id
        )
    for field, value in changes.items():
        setattr(report, field, value)
    db.commit()
    db.refresh(report)
    return report


@router.delete("/reports/{report_id}", status_code=204)
def delete_report(report_id: uuid.UUID, db: DbSession) -> None:
    report = get_report_or_404(db, report_id)
    db.delete(report)
    db.commit()
