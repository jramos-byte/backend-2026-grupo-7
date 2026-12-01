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
def datos():
    return {
        "email": "test@example.com",
        "password": "Veterinaria123",
    }


@pytest.fixture
def headers():
    return {"Origin": ALLOWED_ORIGINS[0]}


def test_login_devuelve_access_token(
    client, servicio, datos, headers
):
    servicio.login.return_value = (
        TokenResponse(access_token="access_de_prueba"),
        "refresh_de_prueba",
    )

    response = client.post(
        "/auth/login",
        json=datos,
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["access_token"] == "access_de_prueba"
    assert response.json()["token_type"] == "bearer"
    assert "refresh_token" not in response.json()


def test_login_entrega_cookie_httponly(
    client, servicio, datos, headers
):
    servicio.login.return_value = (
        TokenResponse(access_token="access_de_prueba"),
        "refresh_de_prueba",
    )

    response = client.post(
        "/auth/login",
        json=datos,
        headers=headers,
    )

    cookie = response.headers["set-cookie"]

    assert response.status_code == 200
    assert "refresh_token=refresh_de_prueba" in cookie
    assert "httponly" in cookie.lower()
    assert "Path=/auth" in cookie


def test_login_no_permite_cache(
    client, servicio, datos, headers
):
    servicio.login.return_value = (
        TokenResponse(access_token="access_de_prueba"),
        "refresh_de_prueba",
    )

    response = client.post(
        "/auth/login",
        json=datos,
        headers=headers,
    )

    assert response.headers["Cache-Control"] == "no-store"


def test_login_rechaza_origen_no_autorizado(
    client, servicio, datos
):
    response = client.post(
        "/auth/login",
        json=datos,
        headers={"Origin": "https://sitio-no-autorizado.com"},
    )

    assert response.status_code == 403
    servicio.login.assert_not_called()


def test_login_rechaza_solicitud_sin_origen(
    client, servicio, datos
):
    response = client.post(
        "/auth/login",
        json=datos,
    )

    assert response.status_code == 403
    servicio.login.assert_not_called()


def test_login_incorrecto_no_entrega_cookie(
    client, servicio, datos, headers
):
    servicio.login.side_effect = HTTPException(
        status_code=401,
        detail="Credenciales invalidas",
    )

    response = client.post(
        "/auth/login",
        json=datos,
        headers=headers,
    )

    assert response.status_code == 401
    assert "set-cookie" not in response.headers