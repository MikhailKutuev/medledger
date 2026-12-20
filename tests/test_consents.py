import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.access import has_active_consent
from app.models import User

PASSWORD = "correct horse battery"


def in_days(days: int) -> str:
    return (datetime.now(UTC) + timedelta(days=days)).isoformat()


def register_patient(client, email="anna@example.org"):
    response = client.post(
        "/auth/register",
        json={
            "email": email,
            "password": PASSWORD,
            "given_name": "Anna",
            "family_name": "Example",
            "birth_date": "1990-05-17",
        },
    )
    assert response.status_code == 201
    return response.json()


def grant(client, headers, clinician_id, days=30):
    return client.post(
        "/consents",
        json={"clinician_id": clinician_id, "expires_at": in_days(days)},
        headers=headers,
    )


def grant_open_ended(client, headers, clinician_id):
    return client.post(
        "/consents",
        json={"clinician_id": clinician_id, "open_ended": True},
        headers=headers,
    )


def deactivate(session_factory, user_id):
    with session_factory() as db:
        user = db.get(User, uuid.UUID(user_id))
        user.is_active = False
        db.commit()


@pytest.fixture
def patient(client):
    return register_patient(client)


@pytest.fixture
def doctor(create_user):
    return create_user("doctor@example.org", role="clinician")


@pytest.fixture
def patient_headers(patient, auth_headers):
    return auth_headers("anna@example.org")


@pytest.fixture
def doctor_headers(doctor, auth_headers):
    return auth_headers("doctor@example.org")


def test_list_clinicians_returns_active_clinicians_only(
    client, create_user, session_factory, patient_headers, doctor
):
    retired = create_user("retired@example.org", role="clinician")
    deactivate(session_factory, retired)
    create_user("root@example.org", role="admin")
    response = client.get("/clinicians", headers=patient_headers)
    assert response.status_code == 200
    assert [c["email"] for c in response.json()] == ["doctor@example.org"]
    assert set(response.json()[0]) == {"id", "email"}


def test_list_clinicians_requires_authentication(client):
    assert client.get("/clinicians").status_code == 401


def test_patient_can_grant_consent(client, patient, patient_headers, doctor):
    response = grant(client, patient_headers, doctor)
    assert response.status_code == 201
    body = response.json()
    assert body["patient_id"] == patient["patient_id"]
    assert body["clinician_id"] == doctor
    assert body["is_active"] is True
    assert body["open_ended"] is False
    assert body["revoked_at"] is None


def test_grant_requires_authentication(client, doctor):
    assert grant(client, {}, doctor).status_code == 401


def test_clinician_cannot_grant_consent(client, doctor, doctor_headers):
    assert grant(client, doctor_headers, doctor).status_code == 403


def test_admin_cannot_grant_consent(client, create_user, auth_headers, doctor):
    create_user("root@example.org", role="admin")
    headers = auth_headers("root@example.org")
    assert grant(client, headers, doctor).status_code == 403


def test_grant_rejects_unknown_clinician(client, patient_headers):
    response = grant(client, patient_headers, str(uuid.uuid4()))
    assert response.status_code == 404


def test_grant_rejects_target_that_is_not_a_clinician(
    client, create_user, patient_headers
):
    admin_id = create_user("root@example.org", role="admin")
    assert grant(client, patient_headers, admin_id).status_code == 404


def test_grant_rejects_inactive_clinician(
    client, create_user, session_factory, patient_headers
):
    retired = create_user("retired@example.org", role="clinician")
    deactivate(session_factory, retired)
    assert grant(client, patient_headers, retired).status_code == 404


def test_grant_rejects_expiry_in_the_past(client, patient_headers, doctor):
    assert grant(client, patient_headers, doctor, days=-1).status_code == 422


def test_grant_rejects_expiry_without_timezone(client, patient_headers, doctor):
    response = client.post(
        "/consents",
        json={"clinician_id": doctor, "expires_at": "2030-01-01T00:00:00"},
        headers=patient_headers,
    )
    assert response.status_code == 422


def test_grant_rejects_duplicate_active_consent(client, patient_headers, doctor):
    assert grant(client, patient_headers, doctor).status_code == 201
    assert grant(client, patient_headers, doctor).status_code == 409


def test_grant_allowed_again_after_revoke(client, patient_headers, doctor):
    consent_id = grant(client, patient_headers, doctor).json()["id"]
    client.post(f"/consents/{consent_id}/revoke", headers=patient_headers)
    assert grant(client, patient_headers, doctor).status_code == 201


def test_patient_lists_only_own_consents(
    client, auth_headers, patient, patient_headers, doctor
):
    other = register_patient(client, "ivan@example.org")
    other_headers = auth_headers("ivan@example.org")
    grant(client, patient_headers, doctor)
    grant(client, other_headers, doctor)
    response = client.get("/consents", headers=patient_headers)
    assert response.status_code == 200
    assert [c["patient_id"] for c in response.json()] == [patient["patient_id"]]
    assert other["patient_id"] != patient["patient_id"]


def test_clinician_lists_consents_granted_to_them(
    client, create_user, patient_headers, doctor, doctor_headers
):
    other_doctor = create_user("other@example.org", role="clinician")
    grant(client, patient_headers, doctor)
    grant(client, patient_headers, other_doctor)
    response = client.get("/consents", headers=doctor_headers)
    assert response.status_code == 200
    assert [c["clinician_id"] for c in response.json()] == [doctor]


def test_list_consents_forbidden_for_admin(client, create_user, auth_headers):
    create_user("root@example.org", role="admin")
    response = client.get("/consents", headers=auth_headers("root@example.org"))
    assert response.status_code == 403


def test_list_consents_requires_authentication(client):
    assert client.get("/consents").status_code == 401


def test_revoke_consent(client, patient_headers, doctor):
    consent_id = grant(client, patient_headers, doctor).json()["id"]
    response = client.post(f"/consents/{consent_id}/revoke", headers=patient_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["revoked_at"] is not None
    assert body["is_active"] is False


def test_revoke_is_idempotent(client, patient_headers, doctor):
    consent_id = grant(client, patient_headers, doctor).json()["id"]
    url = f"/consents/{consent_id}/revoke"
    first = client.post(url, headers=patient_headers).json()
    second = client.post(url, headers=patient_headers)
    assert second.status_code == 200
    assert second.json()["revoked_at"] == first["revoked_at"]


def test_revoke_consent_of_another_patient_returns_404(
    client, auth_headers, patient_headers, doctor
):
    register_patient(client, "ivan@example.org")
    other_headers = auth_headers("ivan@example.org")
    consent_id = grant(client, patient_headers, doctor).json()["id"]
    response = client.post(f"/consents/{consent_id}/revoke", headers=other_headers)
    assert response.status_code == 404


def test_clinician_cannot_revoke_consent(
    client, patient_headers, doctor, doctor_headers
):
    consent_id = grant(client, patient_headers, doctor).json()["id"]
    response = client.post(f"/consents/{consent_id}/revoke", headers=doctor_headers)
    assert response.status_code == 403


def test_revoke_unknown_consent_returns_404(client, patient_headers):
    response = client.post(
        f"/consents/{uuid.uuid4()}/revoke", headers=patient_headers
    )
    assert response.status_code == 404


def test_deleting_patient_deletes_their_consents(
    client, patient, patient_headers, doctor, doctor_headers
):
    grant(client, patient_headers, doctor)
    assert client.delete(f"/patients/{patient['patient_id']}").status_code == 204
    assert client.get("/consents", headers=doctor_headers).json() == []


def test_has_active_consent_true_for_valid_consent(
    client, session_factory, patient, patient_headers, doctor
):
    grant(client, patient_headers, doctor)
    with session_factory() as db:
        assert has_active_consent(
            db, uuid.UUID(doctor), uuid.UUID(patient["patient_id"])
        )


def test_has_active_consent_false_after_expiry(
    client, session_factory, patient, patient_headers, doctor
):
    grant(client, patient_headers, doctor, days=30)
    later = datetime.now(UTC) + timedelta(days=31)
    with session_factory() as db:
        assert not has_active_consent(
            db, uuid.UUID(doctor), uuid.UUID(patient["patient_id"]), now=later
        )


def test_has_active_consent_false_after_revocation(
    client, session_factory, patient, patient_headers, doctor
):
    consent_id = grant(client, patient_headers, doctor).json()["id"]
    client.post(f"/consents/{consent_id}/revoke", headers=patient_headers)
    with session_factory() as db:
        assert not has_active_consent(
            db, uuid.UUID(doctor), uuid.UUID(patient["patient_id"])
        )


def test_has_active_consent_false_for_another_patient(
    client, session_factory, patient_headers, doctor
):
    other = register_patient(client, "ivan@example.org")
    grant(client, patient_headers, doctor)
    with session_factory() as db:
        assert not has_active_consent(
            db, uuid.UUID(doctor), uuid.UUID(other["patient_id"])
        )


def test_patient_can_grant_open_ended_consent(client, patient_headers, doctor):
    response = grant_open_ended(client, patient_headers, doctor)
    assert response.status_code == 201
    body = response.json()
    assert body["expires_at"] is None
    assert body["open_ended"] is True
    assert body["is_active"] is True


def test_grant_requires_an_explicit_term(client, patient_headers, doctor):
    response = client.post(
        "/consents", json={"clinician_id": doctor}, headers=patient_headers
    )
    assert response.status_code == 422


def test_grant_rejects_both_expiry_and_open_ended(client, patient_headers, doctor):
    response = client.post(
        "/consents",
        json={"clinician_id": doctor, "expires_at": in_days(30), "open_ended": True},
        headers=patient_headers,
    )
    assert response.status_code == 422


def test_open_ended_consent_stays_active_far_in_the_future(
    client, session_factory, patient, patient_headers, doctor
):
    grant_open_ended(client, patient_headers, doctor)
    much_later = datetime.now(UTC) + timedelta(days=3650)
    with session_factory() as db:
        assert has_active_consent(
            db, uuid.UUID(doctor), uuid.UUID(patient["patient_id"]), now=much_later
        )


def test_open_ended_consent_can_be_revoked(
    client, session_factory, patient, patient_headers, doctor
):
    consent_id = grant_open_ended(client, patient_headers, doctor).json()["id"]
    response = client.post(f"/consents/{consent_id}/revoke", headers=patient_headers)
    assert response.status_code == 200
    assert response.json()["is_active"] is False
    with session_factory() as db:
        assert not has_active_consent(
            db, uuid.UUID(doctor), uuid.UUID(patient["patient_id"])
        )
