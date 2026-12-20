import uuid
from datetime import UTC, datetime, timedelta

import jwt

from app.config import settings
from app.security import create_access_token, hash_password, verify_password

REGISTRATION = {
    "email": "anna@example.org",
    "password": "correct horse battery",
    "given_name": "Anna",
    "family_name": "Example",
    "birth_date": "1990-05-17",
}


def register(client, **overrides):
    return client.post("/auth/register", json={**REGISTRATION, **overrides})


def login(client, email=REGISTRATION["email"], password=REGISTRATION["password"]):
    return client.post("/auth/token", data={"username": email, "password": password})


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def test_register_creates_user_and_linked_patient(client):
    response = register(client)
    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "anna@example.org"
    assert body["role"] == "patient"
    assert "password" not in body
    assert "password_hash" not in body
    patient = client.get(f"/patients/{body['patient_id']}").json()
    assert patient["given_name"] == "Anna"


def test_register_normalizes_email(client):
    response = register(client, email="  Anna@Example.ORG ")
    assert response.status_code == 201
    assert response.json()["email"] == "anna@example.org"


def test_register_rejects_duplicate_email(client):
    assert register(client).status_code == 201
    assert register(client, email="ANNA@example.org").status_code == 409


def test_register_rejects_short_password(client):
    assert register(client, password="short").status_code == 422


def test_register_rejects_invalid_email(client):
    assert register(client, email="not-an-email").status_code == 422


def test_login_returns_bearer_token(client):
    register(client)
    response = login(client)
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]


def test_login_email_is_case_insensitive(client):
    register(client)
    assert login(client, email="ANNA@EXAMPLE.ORG").status_code == 200


def test_login_with_wrong_password_returns_401(client):
    register(client)
    response = login(client, password="wrong password here")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_login_failures_do_not_reveal_whether_email_exists(client):
    register(client)
    wrong_password = login(client, password="wrong password here")
    unknown_email = login(client, email="nobody@example.org")
    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()


def test_me_returns_current_user(client):
    register(client)
    token = login(client).json()["access_token"]
    response = client.get("/auth/me", headers=bearer(token))
    assert response.status_code == 200
    assert response.json()["email"] == REGISTRATION["email"]


def test_me_without_token_returns_401(client):
    assert client.get("/auth/me").status_code == 401


def test_me_rejects_garbage_token(client):
    assert client.get("/auth/me", headers=bearer("not-a-token")).status_code == 401


def test_me_rejects_expired_token(client):
    user_id = register(client).json()["id"]
    token = create_access_token(user_id, expires_delta=timedelta(minutes=-1))
    assert client.get("/auth/me", headers=bearer(token)).status_code == 401


def test_me_rejects_token_signed_with_another_key(client):
    user_id = register(client).json()["id"]
    forged = jwt.encode(
        {"sub": user_id, "exp": datetime.now(UTC) + timedelta(hours=1)},
        "x" * 32,
        algorithm="HS256",
    )
    assert client.get("/auth/me", headers=bearer(forged)).status_code == 401


def test_me_rejects_token_without_expiry(client):
    user_id = register(client).json()["id"]
    token = jwt.encode({"sub": user_id}, settings.secret_key, algorithm="HS256")
    assert client.get("/auth/me", headers=bearer(token)).status_code == 401


def test_me_rejects_token_for_unknown_user(client):
    token = create_access_token(str(uuid.uuid4()))
    assert client.get("/auth/me", headers=bearer(token)).status_code == 401


def test_passwords_are_hashed():
    hashed = hash_password("correct horse battery")
    assert hashed != "correct horse battery"
    assert verify_password("correct horse battery", hashed)
    assert not verify_password("wrong password", hashed)
