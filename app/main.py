from fastapi import FastAPI

from app.api import (
    admin,
    auth,
    conditions,
    consents,
    diagnostic_reports,
    encounters,
    observations,
    patients,
)

app = FastAPI(title="MedLedger")
app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(consents.router)
app.include_router(patients.router)
app.include_router(encounters.router)
app.include_router(conditions.router)
app.include_router(observations.router)
app.include_router(diagnostic_reports.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
