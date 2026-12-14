import uuid

PATIENT = {
    "given_name": "Anna",
    "family_name": "Example",
    "birth_date": "1990-05-17",
    "gender": "female",
}


def create(client, **overrides):
    response = client.post("/patients", json={**PATIENT, **overrides})
    assert response.status_code == 201
    return response.json()


def test_create_patient(client):
    body = create(client)
    assert body["given_name"] == "Anna"
    assert body["birth_date"] == "1990-05-17"
    assert uuid.UUID(body["id"])
    assert "created_at" in body


def test_create_patient_rejects_empty_name(client):
    response = client.post("/patients", json={**PATIENT, "given_name": ""})
    assert response.status_code == 422


def test_create_patient_rejects_bad_date(client):
    response = client.post("/patients", json={**PATIENT, "birth_date": "not-a-date"})
    assert response.status_code == 422


def test_get_patient(client):
    created = create(client)
    response = client.get(f"/patients/{created['id']}")
    assert response.status_code == 200
    assert response.json() == created


def test_get_unknown_patient_returns_404(client):
    response = client.get(f"/patients/{uuid.uuid4()}")
    assert response.status_code == 404


def test_list_patients_with_pagination(client):
    for i in range(3):
        create(client, given_name=f"Name{i}")
    assert len(client.get("/patients").json()) == 3
    page = client.get("/patients", params={"skip": 1, "limit": 1}).json()
    assert len(page) == 1


def test_update_patient_changes_only_given_fields(client):
    created = create(client)
    response = client.patch(
        f"/patients/{created['id']}", json={"family_name": "Changed"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["family_name"] == "Changed"
    assert body["given_name"] == "Anna"


def test_delete_patient(client):
    created = create(client)
    assert client.delete(f"/patients/{created['id']}").status_code == 204
    assert client.get(f"/patients/{created['id']}").status_code == 404
