import uuid

PATIENT = {
    "given_name": "Anna",
    "family_name": "Example",
    "birth_date": "1990-05-17",
}

ENCOUNTER = {
    "reason": "Persistent cough",
    "notes": "Two weeks, no fever",
    "started_at": "2026-12-01T09:00:00Z",
}


def create_patient(client):
    return client.post("/patients", json=PATIENT).json()["id"]


def create_encounter(client, patient_id, **overrides):
    response = client.post(
        f"/patients/{patient_id}/encounters", json={**ENCOUNTER, **overrides}
    )
    assert response.status_code == 201
    return response.json()


def test_create_encounter(client):
    patient_id = create_patient(client)
    body = create_encounter(client, patient_id)
    assert body["patient_id"] == patient_id
    assert body["reason"] == "Persistent cough"
    assert body["status"] == "in-progress"


def test_create_encounter_for_unknown_patient_returns_404(client):
    response = client.post(
        f"/patients/{uuid.uuid4()}/encounters", json=ENCOUNTER
    )
    assert response.status_code == 404


def test_create_encounter_rejects_end_before_start(client):
    patient_id = create_patient(client)
    response = client.post(
        f"/patients/{patient_id}/encounters",
        json={**ENCOUNTER, "ended_at": "2026-11-30T09:00:00Z"},
    )
    assert response.status_code == 422


def test_create_encounter_rejects_unknown_status(client):
    patient_id = create_patient(client)
    response = client.post(
        f"/patients/{patient_id}/encounters",
        json={**ENCOUNTER, "status": "banana"},
    )
    assert response.status_code == 422


def test_list_encounters_returns_only_this_patients(client):
    first = create_patient(client)
    second = create_patient(client)
    create_encounter(client, first)
    create_encounter(client, first, reason="Follow-up")
    create_encounter(client, second)
    assert len(client.get(f"/patients/{first}/encounters").json()) == 2
    assert len(client.get(f"/patients/{second}/encounters").json()) == 1


def test_get_encounter(client):
    created = create_encounter(client, create_patient(client))
    response = client.get(f"/encounters/{created['id']}")
    assert response.status_code == 200
    assert response.json() == created


def test_get_unknown_encounter_returns_404(client):
    assert client.get(f"/encounters/{uuid.uuid4()}").status_code == 404


def test_update_encounter_changes_only_given_fields(client):
    created = create_encounter(client, create_patient(client))
    response = client.patch(
        f"/encounters/{created['id']}", json={"status": "finished"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "finished"
    assert body["reason"] == "Persistent cough"


def test_delete_encounter(client):
    created = create_encounter(client, create_patient(client))
    assert client.delete(f"/encounters/{created['id']}").status_code == 204
    assert client.get(f"/encounters/{created['id']}").status_code == 404


def test_deleting_patient_deletes_their_encounters(client):
    patient_id = create_patient(client)
    created = create_encounter(client, patient_id)
    assert client.delete(f"/patients/{patient_id}").status_code == 204
    assert client.get(f"/encounters/{created['id']}").status_code == 404


def test_update_encounter_rejects_end_before_start(client):
    created = create_encounter(client, create_patient(client))
    response = client.patch(
        f"/encounters/{created['id']}", json={"ended_at": "2026-11-30T09:00:00Z"}
    )
    assert response.status_code == 422
    unchanged = client.get(f"/encounters/{created['id']}").json()
    assert unchanged["ended_at"] is None


def test_update_encounter_accepts_valid_end(client):
    created = create_encounter(client, create_patient(client))
    response = client.patch(
        f"/encounters/{created['id']}", json={"ended_at": "2026-12-01T10:00:00Z"}
    )
    assert response.status_code == 200
