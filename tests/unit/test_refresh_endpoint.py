from unittest.mock import MagicMock
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from app.main import app
from presentation.dependencies import get_auth_service
from presentation.schemas.dtos.auth import TokenResponse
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


def test_refresh_devuelve_access_token(client, servicio, headers):
    servicio.refresh.return_value = (
        TokenResponse(access_token="nuevo_access"),
        "nuevo_refresh",
    )

    client.cookies.set("refresh_token", "refresh_original")

    response = client.post("/auth/refresh", headers=headers)

    assert response.status_code == 200
    assert response.json()["access_token"] == "nuevo_access"
    assert response.json()["token_type"] == "bearer"
    assert "refresh_token" not in response.json()

    servicio.refresh.assert_called_once_with("refresh_original")


def test_refresh_renueva_cookie(client, servicio, headers):
    servicio.refresh.return_value = (
        TokenResponse(access_token="nuevo_access"),
        "nuevo_refresh",
    )

    client.cookies.set("refresh_token", "refresh_original")

    response = client.post("/auth/refresh", headers=headers)

    cookie = response.headers["set-cookie"]

    assert response.status_code == 200
    assert "refresh_token=nuevo_refresh" in cookie
    assert "httponly" in cookie.lower()
    assert "Path=/auth" in cookie


def test_refresh_sin_cookie(client, servicio, headers):
    response = client.post("/auth/refresh", headers=headers)

    assert response.status_code == 401

    servicio.refresh.assert_not_called()


def test_refresh_token_invalido(client, servicio, headers):
    servicio.refresh.side_effect = HTTPException(
        status_code=401,
        detail="Refresh token invalido o expirado",
    )

    client.cookies.set("refresh_token", "token_invalido")

    response = client.post("/auth/refresh", headers=headers)

    assert response.status_code == 401
    assert "set-cookie" not in response.headers


def test_refresh_origen_no_autorizado(client, servicio):
    client.cookies.set("refresh_token", "refresh_original")

    response = client.post(
        "/auth/refresh",
        headers={"Origin": "https://sitio-no-autorizado.com"},
    )

    assert response.status_code == 403

    servicio.refresh.assert_not_called()


def test_refresh_sin_origen(client, servicio):
    client.cookies.set("refresh_token", "refresh_original")

    response = client.post("/auth/refresh")

    assert response.status_code == 403

    servicio.refresh.assert_not_called()


def test_refresh_no_permite_cache(client, servicio, headers):
    servicio.refresh.return_value = (
        TokenResponse(access_token="nuevo_access"),
        "nuevo_refresh",
    )

    client.cookies.set("refresh_token", "refresh_original")

    response = client.post("/auth/refresh", headers=headers)

    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
