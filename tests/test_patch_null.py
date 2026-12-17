import pytest

PATIENT = {
    "given_name": "Anna",
    "family_name": "Example",
    "birth_date": "1990-05-17",
}


@pytest.fixture
def ids(client):
    patient = client.post("/patients", json=PATIENT).json()["id"]
    encounter = client.post(
        f"/patients/{patient}/encounters",
        json={"reason": "Cough", "started_at": "2026-12-01T09:00:00Z"},
    ).json()["id"]
    condition = client.post(
        f"/patients/{patient}/conditions",
        json={"description": "Bronchitis", "notes": "initial note"},
    ).json()["id"]
    observation = client.post(
        f"/patients/{patient}/observations",
        json={
            "name": "Hemoglobin",
            "value_number": 135.0,
            "observed_at": "2026-12-01T09:30:00Z",
        },
    ).json()["id"]
    report = client.post(
        f"/patients/{patient}/reports",
        json={
            "title": "X-ray",
            "conclusion": "Normal",
            "issued_at": "2026-12-02T14:00:00Z",
        },
    ).json()["id"]
    return {
        "patients": patient,
        "encounters": encounter,
        "conditions": condition,
        "observations": observation,
        "reports": report,
    }


REQUIRED_FIELDS = [
    ("patients", "given_name"),
    ("patients", "family_name"),
    ("patients", "birth_date"),
    ("encounters", "status"),
    ("encounters", "reason"),
    ("encounters", "started_at"),
    ("conditions", "description"),
    ("conditions", "clinical_status"),
    ("observations", "name"),
    ("observations", "status"),
    ("observations", "observed_at"),
    ("reports", "title"),
    ("reports", "status"),
    ("reports", "conclusion"),
    ("reports", "issued_at"),
]


@pytest.mark.parametrize(("resource", "field"), REQUIRED_FIELDS)
def test_patch_rejects_null_for_required_field(client, ids, resource, field):
    response = client.patch(f"/{resource}/{ids[resource]}", json={field: None})
    assert response.status_code == 422


def test_patch_allows_null_for_optional_field(client, ids):
    response = client.patch(
        f"/conditions/{ids['conditions']}", json={"notes": None}
    )
    assert response.status_code == 200
    assert response.json()["notes"] is None
