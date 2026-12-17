import uuid

PATIENT = {
    "given_name": "Anna",
    "family_name": "Example",
    "birth_date": "1990-05-17",
}

OBSERVATION = {
    "name": "Hemoglobin",
    "code": "718-7",
    "value_number": 135.0,
    "unit": "g/L",
    "observed_at": "2026-12-01T09:30:00Z",
}


def create_patient(client):
    return client.post("/patients", json=PATIENT).json()["id"]


def create_encounter(client, patient_id):
    response = client.post(
        f"/patients/{patient_id}/encounters",
        json={"reason": "Checkup", "started_at": "2026-12-01T09:00:00Z"},
    )
    return response.json()["id"]


def create_observation(client, patient_id, **overrides):
    response = client.post(
        f"/patients/{patient_id}/observations", json={**OBSERVATION, **overrides}
    )
    assert response.status_code == 201
    return response.json()


def test_create_observation(client):
    patient_id = create_patient(client)
    body = create_observation(client, patient_id)
    assert body["patient_id"] == patient_id
    assert body["value_number"] == 135.0
    assert body["unit"] == "g/L"
    assert body["status"] == "final"
    assert body["encounter_id"] is None


def test_create_text_observation(client):
    patient_id = create_patient(client)
    body = create_observation(
        client,
        patient_id,
        name="Urine appearance",
        code=None,
        value_number=None,
        value_text="clear",
        unit=None,
    )
    assert body["value_text"] == "clear"
    assert body["value_number"] is None


def test_create_observation_linked_to_encounter(client):
    patient_id = create_patient(client)
    encounter_id = create_encounter(client, patient_id)
    body = create_observation(client, patient_id, encounter_id=encounter_id)
    assert body["encounter_id"] == encounter_id


def test_create_observation_rejects_encounter_of_another_patient(client):
    patient_id = create_patient(client)
    other_encounter = create_encounter(client, create_patient(client))
    response = client.post(
        f"/patients/{patient_id}/observations",
        json={**OBSERVATION, "encounter_id": other_encounter},
    )
    assert response.status_code == 422


def test_create_observation_for_unknown_patient_returns_404(client):
    response = client.post(
        f"/patients/{uuid.uuid4()}/observations", json=OBSERVATION
    )
    assert response.status_code == 404


def test_create_observation_requires_a_value(client):
    patient_id = create_patient(client)
    payload = {k: v for k, v in OBSERVATION.items() if k != "value_number"}
    response = client.post(f"/patients/{patient_id}/observations", json=payload)
    assert response.status_code == 422


def test_create_observation_rejects_unknown_status(client):
    patient_id = create_patient(client)
    response = client.post(
        f"/patients/{patient_id}/observations",
        json={**OBSERVATION, "status": "banana"},
    )
    assert response.status_code == 422


def test_list_observations_filters_by_code(client):
    patient_id = create_patient(client)
    create_observation(client, patient_id)
    create_observation(client, patient_id, name="Glucose", code="2345-7")
    everything = client.get(f"/patients/{patient_id}/observations").json()
    only_hb = client.get(
        f"/patients/{patient_id}/observations", params={"code": "718-7"}
    ).json()
    assert len(everything) == 2
    assert [o["name"] for o in only_hb] == ["Hemoglobin"]


def test_list_observations_newest_first(client):
    patient_id = create_patient(client)
    create_observation(client, patient_id, observed_at="2026-11-01T08:00:00Z")
    create_observation(client, patient_id, observed_at="2026-12-01T08:00:00Z")
    result = client.get(f"/patients/{patient_id}/observations").json()
    assert result[0]["observed_at"].startswith("2026-12-01")


def test_get_observation(client):
    created = create_observation(client, create_patient(client))
    response = client.get(f"/observations/{created['id']}")
    assert response.status_code == 200
    assert response.json() == created


def test_get_unknown_observation_returns_404(client):
    assert client.get(f"/observations/{uuid.uuid4()}").status_code == 404


def test_update_observation_changes_only_given_fields(client):
    created = create_observation(client, create_patient(client))
    response = client.patch(
        f"/observations/{created['id']}", json={"status": "amended"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "amended"
    assert body["value_number"] == 135.0


def test_update_observation_cannot_remove_the_only_value(client):
    created = create_observation(client, create_patient(client))
    response = client.patch(
        f"/observations/{created['id']}", json={"value_number": None}
    )
    assert response.status_code == 422
    unchanged = client.get(f"/observations/{created['id']}").json()
    assert unchanged["value_number"] == 135.0


def test_delete_observation(client):
    created = create_observation(client, create_patient(client))
    assert client.delete(f"/observations/{created['id']}").status_code == 204
    assert client.get(f"/observations/{created['id']}").status_code == 404


def test_deleting_encounter_keeps_observation(client):
    patient_id = create_patient(client)
    encounter_id = create_encounter(client, patient_id)
    created = create_observation(client, patient_id, encounter_id=encounter_id)
    assert client.delete(f"/encounters/{encounter_id}").status_code == 204
    kept = client.get(f"/observations/{created['id']}").json()
    assert kept["encounter_id"] is None


def test_deleting_patient_deletes_their_observations(client):
    patient_id = create_patient(client)
    created = create_observation(client, patient_id)
    assert client.delete(f"/patients/{patient_id}").status_code == 204
    assert client.get(f"/observations/{created['id']}").status_code == 404
