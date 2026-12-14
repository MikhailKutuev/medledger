from fastapi import FastAPI

from app.api import patients

app = FastAPI(title="MedLedger")
app.include_router(patients.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
