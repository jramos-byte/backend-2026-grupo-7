from unittest.mock import MagicMock
import pytest
from fastapi.testclient import TestClient
from app.main import app
from presentation.dependencies import get_auth_service
from presentation.security.csrf import ALLOWED_ORIGINS


@pytest.fixture
def servicio():
    return MagicMock()


@pytest.fixture
def client(servicio):
    app.dependency_overrides[get_auth_service] = lambda: servicio

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def headers():
    return {"Origin": ALLOWED_ORIGINS[0]}


def test_logout_exitoso(client, servicio, headers):
    client.cookies.set("refresh_token", "refresh-original")

    response = client.post("/auth/logout", headers=headers)

    assert response.status_code == 200

    assert response.json()["mensaje"] == (
        "Sesion cerrada correctamente"
    )

    servicio.logout.assert_called_once_with(
        "refresh-original"
    )


def test_logout_elimina_cookie(client, headers):
    client.cookies.set("refresh_token", "refresh-original")

    response = client.post("/auth/logout", headers=headers)

    cookie = response.headers["set-cookie"]

    assert response.status_code == 200
    assert "Max-Age=0" in cookie
    assert "Path=/auth" in cookie
    assert "httponly" in cookie.lower()


def test_logout_sin_cookie(client, servicio, headers):
    response = client.post("/auth/logout", headers=headers)

    assert response.status_code == 200

    servicio.logout.assert_not_called()


def test_logout_origen_no_autorizado(client, servicio):
    client.cookies.set("refresh_token", "refresh-original")

    response = client.post(
        "/auth/logout",
        headers={"Origin": "https://sitio-no-autorizado.com"},
    )

    assert response.status_code == 403

    servicio.logout.assert_not_called()


def test_logout_sin_origen(client, servicio):
    client.cookies.set("refresh_token", "refresh-original")

    response = client.post("/auth/logout")

    assert response.status_code == 403

    servicio.logout.assert_not_called()


def test_logout_no_permite_cache(client, headers):
    response = client.post("/auth/logout", headers=headers)

    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"