from fastapi import FastAPI

from app.api import conditions, encounters, observations, patients

app = FastAPI(title="MedLedger")
app.include_router(patients.router)
app.include_router(encounters.router)
app.include_router(conditions.router)
app.include_router(observations.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
