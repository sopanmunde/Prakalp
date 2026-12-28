"""Pytest fixtures providing isolated DB sessions and FastAPI TestClient."""

from __future__ import annotations

import os
import shutil
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

os.environ.setdefault("AUTO_INIT_DB", "false")
os.environ.setdefault("AUTO_SEED_DEMO", "false")
os.environ.setdefault("JWT_SECRET", "test-secret-minimum-32-characters-long-123")
os.environ.setdefault("DATABASE_URL", "sqlite:///./test.db")
os.environ.setdefault("BCRYPT_ROUNDS", "4")

from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.seed import DEMO_PASSWORD, seed_demo_data  # noqa: E402


@pytest.fixture(scope="session")
def seeded_template_db(tmp_path_factory) -> Generator:
    """Create and seed one template SQLite database for the whole test session."""
    template = tmp_path_factory.mktemp("prakalp-template") / "seed.db"
    engine = create_engine(f"sqlite:///{template}", connect_args={"check_same_thread": False})
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with Session(engine, expire_on_commit=False) as session:
        seed_demo_data(session)
    engine.dispose()
    yield template
    template.unlink(missing_ok=True)


@pytest.fixture()
def db_session(seeded_template_db, tmp_path) -> Generator[Session, None, None]:
    external_url = os.environ.get("TEST_DATABASE_URL")
    if external_url:
        connect_args = {"check_same_thread": False} if external_url.startswith("sqlite") else {}
        engine = create_engine(external_url, connect_args=connect_args)
        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)
        db_path = None
    else:
        db_path = tmp_path / "test.db"
        shutil.copyfile(seeded_template_db, db_path)
        engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})

    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    session = TestingSession()
    if external_url:
        seed_demo_data(session)
    try:
        yield session
    finally:
        session.close()
        engine.dispose()
        if db_path is not None:
            db_path.unlink(missing_ok=True)


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    def _override_get_db() -> Generator[Session, None, None]:
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def login_as(client: TestClient, email: str, password: str = DEMO_PASSWORD) -> dict[str, str]:
    response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
