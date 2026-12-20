import uuid

ADMIN_EMAIL = "admin@example.org"
PASSWORD = "correct horse battery"
CLINICIAN_EMAIL = "doctor@example.org"
CLINICIAN_PASSWORD = "another long password"

NEW_CLINICIAN = {
    "email": CLINICIAN_EMAIL,
    "password": CLINICIAN_PASSWORD,
    "role": "clinician",
}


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


def create_clinician(client, admin_headers):
    response = client.post("/admin/users", json=NEW_CLINICIAN, headers=admin_headers)
    assert response.status_code == 201
    return response.json()


def test_admin_can_create_clinician(client, create_user, auth_headers):
    create_user(ADMIN_EMAIL)
    response = client.post(
        "/admin/users", json=NEW_CLINICIAN, headers=auth_headers(ADMIN_EMAIL)
    )
    assert response.status_code == 201
    body = response.json()
    assert body["email"] == CLINICIAN_EMAIL
    assert body["role"] == "clinician"
    assert body["patient_id"] is None
    assert "password_hash" not in body


def test_created_clinician_can_log_in(client, create_user, auth_headers):
    create_user(ADMIN_EMAIL)
    create_clinician(client, auth_headers(ADMIN_EMAIL))
    headers = auth_headers(CLINICIAN_EMAIL, CLINICIAN_PASSWORD)
    me = client.get("/auth/me", headers=headers).json()
    assert me["role"] == "clinician"


def test_create_user_requires_authentication(client):
    assert client.post("/admin/users", json=NEW_CLINICIAN).status_code == 401


def test_create_user_forbidden_for_patient(client, auth_headers):
    register_patient(client)
    response = client.post(
        "/admin/users",
        json=NEW_CLINICIAN,
        headers=auth_headers("anna@example.org", PASSWORD),
    )
    assert response.status_code == 403


def test_create_user_forbidden_for_clinician(client, create_user, auth_headers):
    create_user(CLINICIAN_EMAIL, role="clinician")
    response = client.post(
        "/admin/users", json=NEW_CLINICIAN, headers=auth_headers(CLINICIAN_EMAIL)
    )
    assert response.status_code == 403


def test_create_user_rejects_duplicate_email(client, create_user, auth_headers):
    create_user(ADMIN_EMAIL)
    headers = auth_headers(ADMIN_EMAIL)
    create_clinician(client, headers)
    duplicate = {**NEW_CLINICIAN, "email": "DOCTOR@example.org"}
    response = client.post("/admin/users", json=duplicate, headers=headers)
    assert response.status_code == 409


def test_create_user_rejects_patient_and_unknown_roles(
    client, create_user, auth_headers
):
    create_user(ADMIN_EMAIL)
    headers = auth_headers(ADMIN_EMAIL)
    for role in ("patient", "superuser"):
        response = client.post(
            "/admin/users", json={**NEW_CLINICIAN, "role": role}, headers=headers
        )
        assert response.status_code == 422


def test_create_user_rejects_short_password(client, create_user, auth_headers):
    create_user(ADMIN_EMAIL)
    response = client.post(
        "/admin/users",
        json={**NEW_CLINICIAN, "password": "short"},
        headers=auth_headers(ADMIN_EMAIL),
    )
    assert response.status_code == 422


def test_list_users_as_admin(client, create_user, auth_headers):
    create_user(ADMIN_EMAIL)
    headers = auth_headers(ADMIN_EMAIL)
    create_clinician(client, headers)
    response = client.get("/admin/users", headers=headers)
    assert response.status_code == 200
    emails = {user["email"] for user in response.json()}
    assert emails == {ADMIN_EMAIL, CLINICIAN_EMAIL}


def test_list_users_forbidden_for_patient(client, auth_headers):
    register_patient(client)
    response = client.get(
        "/admin/users", headers=auth_headers("anna@example.org", PASSWORD)
    )
    assert response.status_code == 403


def test_deactivated_user_cannot_log_in(client, create_user, auth_headers):
    create_user(ADMIN_EMAIL)
    admin_headers = auth_headers(ADMIN_EMAIL)
    user_id = create_clinician(client, admin_headers)["id"]
    response = client.patch(
        f"/admin/users/{user_id}", json={"is_active": False}, headers=admin_headers
    )
    assert response.status_code == 200
    assert response.json()["is_active"] is False
    login = client.post(
        "/auth/token",
        data={"username": CLINICIAN_EMAIL, "password": CLINICIAN_PASSWORD},
    )
    assert login.status_code == 401


def test_deactivated_user_existing_token_stops_working(
    client, create_user, auth_headers
):
    create_user(ADMIN_EMAIL)
    admin_headers = auth_headers(ADMIN_EMAIL)
    user_id = create_clinician(client, admin_headers)["id"]
    clinician_headers = auth_headers(CLINICIAN_EMAIL, CLINICIAN_PASSWORD)
    assert client.get("/auth/me", headers=clinician_headers).status_code == 200
    client.patch(
        f"/admin/users/{user_id}", json={"is_active": False}, headers=admin_headers
    )
    assert client.get("/auth/me", headers=clinician_headers).status_code == 401


def test_reactivated_user_can_log_in_again(client, create_user, auth_headers):
    create_user(ADMIN_EMAIL)
    admin_headers = auth_headers(ADMIN_EMAIL)
    user_id = create_clinician(client, admin_headers)["id"]
    url = f"/admin/users/{user_id}"
    client.patch(url, json={"is_active": False}, headers=admin_headers)
    client.patch(url, json={"is_active": True}, headers=admin_headers)
    login = client.post(
        "/auth/token",
        data={"username": CLINICIAN_EMAIL, "password": CLINICIAN_PASSWORD},
    )
    assert login.status_code == 200


def test_admin_cannot_deactivate_self(client, create_user, auth_headers):
    admin_id = create_user(ADMIN_EMAIL)
    headers = auth_headers(ADMIN_EMAIL)
    response = client.patch(
        f"/admin/users/{admin_id}", json={"is_active": False}, headers=headers
    )
    assert response.status_code == 400
    assert client.get("/auth/me", headers=headers).status_code == 200


def test_deactivate_unknown_user_returns_404(client, create_user, auth_headers):
    create_user(ADMIN_EMAIL)
    response = client.patch(
        f"/admin/users/{uuid.uuid4()}",
        json={"is_active": False},
        headers=auth_headers(ADMIN_EMAIL),
    )
    assert response.status_code == 404


def test_patient_cannot_deactivate_users(client, create_user, auth_headers):
    admin_id = create_user(ADMIN_EMAIL)
    register_patient(client)
    response = client.patch(
        f"/admin/users/{admin_id}",
        json={"is_active": False},
        headers=auth_headers("anna@example.org", PASSWORD),
    )
    assert response.status_code == 403
