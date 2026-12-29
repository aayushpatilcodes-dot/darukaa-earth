from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from app.config import DEFAULT_JWT_SECRET, Settings
from app.database import SessionLocal
from app.models import Project, SiteMetric, User


def _start(client):
    resp = client.post("/api/auth/demo")
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_demo_accounts_have_their_own_sample_data(client):
    first, second = _start(client), _start(client)
    project = client.get("/api/projects", headers=first).json()[0]
    assert project["site_count"] == 2
    assert client.delete(f"/api/projects/{project['id']}", headers=second).status_code == 404
    assert client.delete(f"/api/projects/{project['id']}", headers=first).status_code == 204
    assert len(client.get("/api/projects", headers=second).json()) == 1


def test_expired_guests_are_removed_but_real_users_are_kept(client):
    _start(client)
    client.post(
        "/api/auth/register",
        json={"email": "real@example.com", "full_name": "Real", "password": "longpassword1"},
    )
    db = SessionLocal()
    db.query(User).update({User.created_at: datetime.now(UTC) - timedelta(days=8)})
    db.commit()
    _start(client)
    emails = [u.email for u in db.query(User).all()]
    assert len(emails) == 2 and "real@example.com" in emails
    assert db.query(Project).count() == 1
    assert db.query(SiteMetric).count() == 2 * 4 * 12
    db.close()


def test_guest_domain_cannot_be_registered(client):
    payload = {"email": "x@Guest.darukaa.earth", "full_name": "X", "password": "longpassword1"}
    assert client.post("/api/auth/register", json=payload).status_code == 422


def test_vercel_never_uses_the_public_default_secret(monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    settings = Settings(database_url="postgres://u:p@h/db")
    assert settings.database_url == "postgresql://u:p@h/db"
    assert settings.jwt_secret_key != DEFAULT_JWT_SECRET
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ValidationError):
        Settings()
