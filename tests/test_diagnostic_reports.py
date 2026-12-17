import uuid

PATIENT = {
    "given_name": "Anna",
    "family_name": "Example",
    "birth_date": "1990-05-17",
}

REPORT = {
    "title": "Chest X-ray report",
    "conclusion": "No focal infiltrates. Heart size within normal limits.",
    "performer": "Dr. Example",
    "issued_at": "2026-12-02T14:00:00Z",
}


def create_patient(client):
    return client.post("/patients", json=PATIENT).json()["id"]


def create_encounter(client, patient_id):
    response = client.post(
        f"/patients/{patient_id}/encounters",
        json={"reason": "Cough", "started_at": "2026-12-01T09:00:00Z"},
    )
    return response.json()["id"]


def create_report(client, patient_id, **overrides):
    response = client.post(
        f"/patients/{patient_id}/reports", json={**REPORT, **overrides}
    )
    assert response.status_code == 201
    return response.json()


def test_create_report(client):
    patient_id = create_patient(client)
    body = create_report(client, patient_id)
    assert body["patient_id"] == patient_id
    assert body["title"] == "Chest X-ray report"
    assert body["status"] == "final"
    assert body["encounter_id"] is None


def test_create_report_linked_to_encounter(client):
    patient_id = create_patient(client)
    encounter_id = create_encounter(client, patient_id)
    body = create_report(client, patient_id, encounter_id=encounter_id)
    assert body["encounter_id"] == encounter_id


def test_create_report_rejects_encounter_of_another_patient(client):
    patient_id = create_patient(client)
    other_encounter = create_encounter(client, create_patient(client))
    response = client.post(
        f"/patients/{patient_id}/reports",
        json={**REPORT, "encounter_id": other_encounter},
    )
    assert response.status_code == 422


def test_create_report_for_unknown_patient_returns_404(client):
    response = client.post(f"/patients/{uuid.uuid4()}/reports", json=REPORT)
    assert response.status_code == 404


def test_create_report_requires_conclusion(client):
    patient_id = create_patient(client)
    payload = {k: v for k, v in REPORT.items() if k != "conclusion"}
    response = client.post(f"/patients/{patient_id}/reports", json=payload)
    assert response.status_code == 422


def test_create_report_rejects_empty_conclusion(client):
    patient_id = create_patient(client)
    response = client.post(
        f"/patients/{patient_id}/reports", json={**REPORT, "conclusion": ""}
    )
    assert response.status_code == 422


def test_create_report_rejects_unknown_status(client):
    patient_id = create_patient(client)
    response = client.post(
        f"/patients/{patient_id}/reports", json={**REPORT, "status": "banana"}
    )
    assert response.status_code == 422


def test_list_reports_filters_by_status(client):
    patient_id = create_patient(client)
    create_report(client, patient_id)
    create_report(client, patient_id, title="Draft", status="preliminary")
    everything = client.get(f"/patients/{patient_id}/reports").json()
    final_only = client.get(
        f"/patients/{patient_id}/reports", params={"status": "final"}
    ).json()
    assert len(everything) == 2
    assert [r["title"] for r in final_only] == ["Chest X-ray report"]


def test_list_reports_newest_first(client):
    patient_id = create_patient(client)
    create_report(client, patient_id, issued_at="2026-11-01T08:00:00Z")
    create_report(client, patient_id, issued_at="2026-12-01T08:00:00Z")
    result = client.get(f"/patients/{patient_id}/reports").json()
    assert result[0]["issued_at"].startswith("2026-12-01")


def test_get_report(client):
    created = create_report(client, create_patient(client))
    response = client.get(f"/reports/{created['id']}")
    assert response.status_code == 200
    assert response.json() == created


def test_get_unknown_report_returns_404(client):
    assert client.get(f"/reports/{uuid.uuid4()}").status_code == 404


def test_update_report_changes_only_given_fields(client):
    created = create_report(client, create_patient(client))
    response = client.patch(f"/reports/{created['id']}", json={"status": "amended"})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "amended"
    assert body["title"] == "Chest X-ray report"


def test_update_report_rejects_null_conclusion(client):
    created = create_report(client, create_patient(client))
    response = client.patch(f"/reports/{created['id']}", json={"conclusion": None})
    assert response.status_code == 422
    unchanged = client.get(f"/reports/{created['id']}").json()
    assert unchanged["conclusion"] == REPORT["conclusion"]


def test_delete_report(client):
    created = create_report(client, create_patient(client))
    assert client.delete(f"/reports/{created['id']}").status_code == 204
    assert client.get(f"/reports/{created['id']}").status_code == 404


def test_deleting_encounter_keeps_report(client):
    patient_id = create_patient(client)
    encounter_id = create_encounter(client, patient_id)
    created = create_report(client, patient_id, encounter_id=encounter_id)
    assert client.delete(f"/encounters/{encounter_id}").status_code == 204
    kept = client.get(f"/reports/{created['id']}").json()
    assert kept["encounter_id"] is None


def test_deleting_patient_deletes_their_reports(client):
    patient_id = create_patient(client)
    created = create_report(client, patient_id)
    assert client.delete(f"/patients/{patient_id}").status_code == 204
    assert client.get(f"/reports/{created['id']}").status_code == 404
