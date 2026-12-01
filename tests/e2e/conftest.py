import os

import httpx
import pytest


@pytest.fixture
def api_client():
    base_url = os.getenv("E2E_API_URL")
    if not base_url:
        pytest.skip("Configura E2E_API_URL para ejecutar pruebas HTTP E2E")
    if os.getenv("E2E_ALLOW_MUTATION", "").lower() not in {"1", "true", "yes"}:
        pytest.skip(
            "E2E modifica registros: habilítalo con E2E_ALLOW_MUTATION=1 en una BD desechable"
        )

    with httpx.Client(base_url=base_url.rstrip("/"), timeout=15.0) as client:
        yield client


@pytest.fixture
def origin(api_client):
    return str(api_client.base_url).rstrip("/")


@pytest.fixture
def admin_headers(api_client, origin):
    email = os.getenv("E2E_ADMIN_EMAIL")
    password = os.getenv("E2E_ADMIN_PASSWORD")
    if not email or not password:
        pytest.skip("Configura E2E_ADMIN_EMAIL y E2E_ADMIN_PASSWORD")
    response = api_client.post(
        "/auth/login",
        headers={"Origin": origin},
        json={"email": email, "password": password},
    )
    assert (
        response.status_code == 200
    ), "No fue posible autenticar la cuenta E2E administradora"
    return {"Authorization": f"Bearer {response.json()['access_token']}"}
