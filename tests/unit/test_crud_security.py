import pytest
from fastapi.testclient import TestClient
from app.main import app
from infrastructure.models.models import Usuario, Rol
from presentation.dependencies import get_current_user, get_db

ENDPOINTS = [
    (metodo, f"/api/v1/{recurso}{ruta}")
    for recurso in ("students", "owners", "pets", "consultations")
    for metodo, ruta in [
        ("GET", ""),
        ("GET", "/1"),
        ("POST", ""),
        ("PATCH" if recurso == "consultations" else "PUT", "/1"),
        ("DELETE", "/1"),
    ]
]


@pytest.fixture
def client():
    def override_get_db():
        yield None

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


def simular_usuario(rol):
    def override_current_user():
        return Usuario(
            id=1,
            email="test@example.com",
            full_name="Usuario de prueba",
            is_active=True,
            role=Rol(id=1, name=rol),
        )

    app.dependency_overrides[get_current_user] = (
        override_current_user
    )


@pytest.mark.parametrize("metodo,ruta", ENDPOINTS)
def test_endpoint_sin_autenticacion(client, metodo, ruta):
    response = client.request(metodo, ruta)

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


@pytest.mark.parametrize(
    "metodo,ruta",
    [
        (metodo, ruta)
        for metodo, ruta in ENDPOINTS
        if metodo != "GET"
    ],
)
def test_estudiante_no_puede_modificar(client, metodo, ruta):
    simular_usuario("estudiante")

    response = client.request(metodo, ruta)

    assert response.status_code == 403


@pytest.mark.parametrize(
    "metodo,ruta",
    [
        (metodo, ruta)
        for metodo, ruta in ENDPOINTS
        if metodo == "DELETE"
    ],
)
def test_veterinario_no_puede_eliminar(client, metodo, ruta):
    simular_usuario("veterinario")

    response = client.request(metodo, ruta)

    assert response.status_code == 403


def test_health_es_publico(client):
    response = client.get("/health")

    assert response.status_code == 200