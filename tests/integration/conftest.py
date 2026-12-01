from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

import infrastructure.database as database
from infrastructure.models.models import Rol
from presentation.dependencies import get_db


@pytest.fixture
def migrated_client(tmp_path, monkeypatch):
    db_path = (tmp_path / "integration.db").resolve()
    database_url = f"sqlite:///{db_path.as_posix()}"
    monkeypatch.setattr(database, "DATABASE_URL", database_url)
    config = Config(str(Path(__file__).resolve().parents[2] / "alembic.ini"))
    command.upgrade(config, "head")

    engine = create_engine(database_url, connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    session_factory = sessionmaker(autoflush=False, autocommit=False, bind=engine)
    with session_factory() as db:
        db.add_all(
            [
                Rol(name="admin", description="Administrador de pruebas"),
                Rol(name="veterinario", description="Veterinario de pruebas"),
                Rol(name="estudiante", description="Estudiante de pruebas"),
            ]
        )
        db.commit()

    def override_get_db():
        with session_factory() as db:
            yield db

    from app.main import app

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            yield client, engine
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


@pytest.fixture(autouse=True)
def reset_password_reset_limiter():
    from presentation.routers.password_reset import get_limiter

    get_limiter().reset()
    yield
    get_limiter().reset()


@pytest.fixture
def registered_user(migrated_client):
    client, _engine = migrated_client
    response = client.post(
        "/auth/register",
        json={
            "email": "int-user@example.com",
            "full_name": "Integration User",
            "password": "StrongPass123!",
        },
    )
    assert response.status_code == 201
    return client, response.json()
