import pytest

from app.cli import create_admin

PASSWORD = "correct horse battery"


def test_create_admin_creates_admin_who_can_log_in(client, session_factory):
    with session_factory() as db:
        user = create_admin(db, "root@example.org", PASSWORD)
        assert user.role == "admin"
        assert user.is_active
        assert user.patient_id is None
    response = client.post(
        "/auth/token", data={"username": "root@example.org", "password": PASSWORD}
    )
    assert response.status_code == 200


def test_create_admin_normalizes_email(session_factory):
    with session_factory() as db:
        user = create_admin(db, "Root@Example.ORG", PASSWORD)
        assert user.email == "root@example.org"


def test_create_admin_rejects_duplicate_email(session_factory):
    with session_factory() as db:
        create_admin(db, "root@example.org", PASSWORD)
        with pytest.raises(ValueError, match="already registered"):
            create_admin(db, "ROOT@example.org", PASSWORD)


def test_create_admin_rejects_short_password(session_factory):
    with session_factory() as db, pytest.raises(ValueError, match="at least"):
        create_admin(db, "root@example.org", "short")


def test_create_admin_rejects_invalid_email(session_factory):
    with session_factory() as db, pytest.raises(ValueError):
        create_admin(db, "not-an-email", PASSWORD)
