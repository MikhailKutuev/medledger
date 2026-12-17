import uuid

PATIENT = {
    "given_name": "Anna",
    "family_name": "Example",
    "birth_date": "1990-05-17",
}

CONDITION = {
    "description": "Acute bronchitis",
    "code": "J20.9",
    "onset_date": "2026-12-01",
}


def create_patient(client):
    return client.post("/patients", json=PATIENT).json()["id"]


def create_encounter(client, patient_id):
    response = client.post(
        f"/patients/{patient_id}/encounters",
        json={"reason": "Cough", "started_at": "2026-12-01T09:00:00Z"},
    )
    return response.json()["id"]


def create_condition(client, patient_id, **overrides):
    response = client.post(
        f"/patients/{patient_id}/conditions", json={**CONDITION, **overrides}
    )
    assert response.status_code == 201
    return response.json()


def test_create_condition(client):
    patient_id = create_patient(client)
    body = create_condition(client, patient_id)
    assert body["patient_id"] == patient_id
    assert body["description"] == "Acute bronchitis"
    assert body["clinical_status"] == "active"
    assert body["encounter_id"] is None


def test_create_condition_linked_to_encounter(client):
    patient_id = create_patient(client)
    encounter_id = create_encounter(client, patient_id)
    body = create_condition(client, patient_id, encounter_id=encounter_id)
    assert body["encounter_id"] == encounter_id


def test_create_condition_rejects_encounter_of_another_patient(client):
    patient_id = create_patient(client)
    other_encounter = create_encounter(client, create_patient(client))
    response = client.post(
        f"/patients/{patient_id}/conditions",
        json={**CONDITION, "encounter_id": other_encounter},
    )
    assert response.status_code == 422


def test_create_condition_for_unknown_patient_returns_404(client):
    response = client.post(f"/patients/{uuid.uuid4()}/conditions", json=CONDITION)
    assert response.status_code == 404


def test_create_condition_rejects_abatement_before_onset(client):
    patient_id = create_patient(client)
    response = client.post(
        f"/patients/{patient_id}/conditions",
        json={**CONDITION, "abatement_date": "2026-11-01"},
    )
    assert response.status_code == 422


def test_create_condition_rejects_unknown_status(client):
    patient_id = create_patient(client)
    response = client.post(
        f"/patients/{patient_id}/conditions",
        json={**CONDITION, "clinical_status": "banana"},
    )
    assert response.status_code == 422


def test_list_conditions_filters_by_status(client):
    patient_id = create_patient(client)
    create_condition(client, patient_id)
    create_condition(client, patient_id, description="Flu", clinical_status="resolved")
    everything = client.get(f"/patients/{patient_id}/conditions").json()
    active = client.get(
        f"/patients/{patient_id}/conditions", params={"clinical_status": "active"}
    ).json()
    assert len(everything) == 2
    assert [c["description"] for c in active] == ["Acute bronchitis"]


def test_list_conditions_filters_by_encounter(client):
    patient_id = create_patient(client)
    encounter_id = create_encounter(client, patient_id)
    create_condition(client, patient_id, encounter_id=encounter_id)
    create_condition(client, patient_id, description="Other")
    response = client.get(
        f"/patients/{patient_id}/conditions", params={"encounter_id": encounter_id}
    )
    assert len(response.json()) == 1


def test_get_condition(client):
    created = create_condition(client, create_patient(client))
    response = client.get(f"/conditions/{created['id']}")
    assert response.status_code == 200
    assert response.json() == created


def test_get_unknown_condition_returns_404(client):
    assert client.get(f"/conditions/{uuid.uuid4()}").status_code == 404


def test_update_condition_changes_only_given_fields(client):
    created = create_condition(client, create_patient(client))
    response = client.patch(
        f"/conditions/{created['id']}", json={"clinical_status": "resolved"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["clinical_status"] == "resolved"
    assert body["description"] == "Acute bronchitis"


def test_update_condition_rejects_bad_date_range(client):
    created = create_condition(client, create_patient(client))
    response = client.patch(
        f"/conditions/{created['id']}", json={"abatement_date": "2026-11-01"}
    )
    assert response.status_code == 422
    unchanged = client.get(f"/conditions/{created['id']}").json()
    assert unchanged["abatement_date"] is None


def test_delete_condition(client):
    created = create_condition(client, create_patient(client))
    assert client.delete(f"/conditions/{created['id']}").status_code == 204
    assert client.get(f"/conditions/{created['id']}").status_code == 404


def test_deleting_encounter_keeps_condition(client):
    patient_id = create_patient(client)
    encounter_id = create_encounter(client, patient_id)
    created = create_condition(client, patient_id, encounter_id=encounter_id)
    assert client.delete(f"/encounters/{encounter_id}").status_code == 204
    kept = client.get(f"/conditions/{created['id']}").json()
    assert kept["encounter_id"] is None


def test_deleting_patient_deletes_their_conditions(client):
    patient_id = create_patient(client)
    created = create_condition(client, patient_id)
    assert client.delete(f"/patients/{patient_id}").status_code == 204
    assert client.get(f"/conditions/{created['id']}").status_code == 404
