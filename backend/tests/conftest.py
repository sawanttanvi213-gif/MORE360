"""Tests run against a real PostgreSQL database, because row-level security is part of what is tested."""
import os
from datetime import date

BASE_URL = os.environ.get("TEST_DATABASE_URL", "postgresql+psycopg://more360:more360@localhost:5432/more360_test")
WORKER = os.environ.get("PYTEST_XDIST_WORKER")  # each parallel worker gets its own database
os.environ["DATABASE_URL"] = f"{BASE_URL}_{WORKER}" if WORKER else BASE_URL
os.environ.update(AI_PROVIDER="offline", APP_ENV="local", AUTH_PROVIDER="local", SCHEDULER_ENABLED="false", WEBHOOK_URL="", WEBHOOK_SECRET="", DEMO_LOGIN_ENABLED="true")

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text

from alembic import command
from app.core.db import engine, system_session
from app.core.security import hash_password
from app.main import app
from app.models import Organization, User
from app.seed.generator import create_organization_workspace, seed_demo
from app.seed.scenarios import seed_scenarios

AS_OF = date(2026, 6, 15)
PASSWORD = "demo-more360"


SEEDED: dict = {}


def ensure_database() -> None:
    if not WORKER:
        return
    with create_engine(BASE_URL, isolation_level="AUTOCOMMIT").connect() as c:
        if not c.execute(text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": engine.url.database}).scalar():
            c.execute(text(f'CREATE DATABASE "{engine.url.database}"'))


@pytest.fixture(scope="session")
def database():
    assert "test" in engine.url.database, "Refusing to reset a database that is not a test database"
    ensure_database()
    with engine.begin() as c:
        c.execute(text("DROP SCHEMA IF EXISTS analytics CASCADE; DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    command.upgrade(Config("alembic.ini"), "head")
    with system_session() as db:
        org = seed_demo(db, AS_OF, PASSWORD)
        db.commit()
        seed_scenarios(db, org)
        real = create_organization_workspace(db)
        for role in ("executive", "analyst", "admin"):
            db.add(User(org_id=real.id, data_origin=real.data_origin, email=f"{role}@org.example", name=f"Org {role}", role=role, password_hash=hash_password(PASSWORD)))
        db.commit()
    # Captured before any test changes a record.
    SEEDED["insights"] = sign_in("executive@demo.more360").get("/api/overview").json()["insights"]


def sign_in(email: str) -> TestClient:
    client = TestClient(app, headers={"x-more360": "1"})
    r = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    return client


@pytest.fixture(scope="session")
def clients(database):
    cache = {}

    def get(role: str, workspace: str = "demo") -> TestClient:
        key = (role, workspace)
        if key not in cache:
            cache[key] = sign_in(f"{role}@demo.more360" if workspace == "demo" else f"{role}@org.example")
        return cache[key]

    return get


@pytest.fixture
def executive(clients):
    return clients("executive")


@pytest.fixture
def analyst(clients):
    return clients("analyst")


@pytest.fixture(scope="session")
def ids(clients):
    c = clients("executive")
    projects = {p["name"]: p for p in c.get("/api/projects").json()}
    people = {p["name"]: p for p in c.get("/api/resources/people").json()}
    return {"projects": projects, "people": people, "departments": {d["code"]: d["id"] for d in c.get("/api/departments").json()}}


@pytest.fixture
def orgs(database):
    with system_session() as db:
        return {o.data_origin: o.id for o in db.scalars(select(Organization))}
