from datetime import datetime, timedelta
from urllib.parse import parse_qs, urlparse
from uuid import uuid4


def _unique_rut():
    return f"{uuid4().int % 100_000_000:08d}-0"


def test_flujo_http_de_acceso_y_agendamiento(api_client, admin_headers, origin):
    suffix = uuid4().hex[:10]
    email = f"access-{suffix}@example.com"
    password = "StrongPass123!"

    registered = api_client.post(
        "/auth/register",
        json={
            "email": email,
            "full_name": "E2E Access",
            "password": password,
        },
    )
    assert registered.status_code == 201
    assert registered.json()["rol"] == "estudiante"

    login = api_client.post(
        "/auth/login",
        headers={"Origin": origin},
        json={"email": email, "password": password},
    )
    assert login.status_code == 200

    access_token = login.json()["access_token"]
    refresh_token = api_client.cookies.get("refresh_token")
    assert refresh_token

    user_headers = {"Authorization": f"Bearer {access_token}"}

    me = api_client.get("/auth/me", headers=user_headers)
    assert me.status_code == 200
    assert me.json()["email"] == email

    created = {
        "consultation": None,
        "pet": None,
        "owner": None,
        "student": None,
    }

    owner = api_client.post(
        "/api/v1/owners",
        headers=admin_headers,
        json={
            "rut": _unique_rut(),
            "nombre_completo": "E2E Owner",
            "telefono": "+56912345678",
            "direccion": "Calle E2E 1",
        },
    )
    assert owner.status_code == 201
    created["owner"] = owner.json()["id"]

    try:
        student = api_client.post(
            "/api/v1/students",
            headers=admin_headers,
            json={
                "rut": _unique_rut(),
                "nombre_completo": "E2E Student",
                "correo": f"e2e-{suffix}@example.com",
                "anio_ingreso": datetime.now().year,
            },
        )
        assert student.status_code == 201
        created["student"] = student.json()["id"]

        pet = api_client.post(
            "/api/v1/pets",
            headers=admin_headers,
            json={
                "nombre": "E2E Pet",
                "especie": "Perro",
                "raza": "Mestizo",
                "peso_kg": 10.5,
                "dueno_id": created["owner"],
            },
        )
        assert pet.status_code == 201
        created["pet"] = pet.json()["id"]

        consultation = api_client.post(
            "/api/v1/consultations",
            headers=admin_headers,
            json={
                "fecha_hora": (datetime.now() + timedelta(days=2)).isoformat(),
                "motivo": "Control E2E",
                "mascota_id": created["pet"],
                "estudiante_id": created["student"],
            },
        )
        assert consultation.status_code == 201
        created["consultation"] = consultation.json()["id"]

        persisted = api_client.get(
            f"/api/v1/consultations/{created['consultation']}",
            headers=user_headers,
        )
        assert persisted.status_code == 200
        assert persisted.json()["mascota_id"] == created["pet"]
        assert persisted.json()["estudiante_id"] == created["student"]

        logout = api_client.post(
            "/auth/logout",
            headers={"Origin": origin},
        )
        assert logout.status_code == 200
        assert api_client.cookies.get("refresh_token") is None

        rejected = api_client.post(
            "/auth/refresh",
            headers={
                "Origin": origin,
                "Cookie": f"refresh_token={refresh_token}",
            },
        )
        assert rejected.status_code == 401

    finally:
        for resource, endpoint in (
            ("consultation", "consultations"),
            ("pet", "pets"),
            ("owner", "owners"),
            ("student", "students"),
        ):
            if created[resource] is not None:
                api_client.delete(
                    f"/api/v1/{endpoint}/{created[resource]}",
                    headers=admin_headers,
                )


def test_flujo_http_de_recuperacion_un_uso_y_cierre_de_sesiones(api_client, origin):
    email = f"reset-{uuid4().hex[:12]}@example.com"
    old_password = "StrongPass123!"
    new_password = "ChangedPass456!"

    registered = api_client.post(
        "/auth/register",
        json={
            "email": email,
            "full_name": "E2E Recovery",
            "password": old_password,
        },
    )
    assert registered.status_code == 201

    login = api_client.post(
        "/auth/login",
        headers={"Origin": origin},
        json={"email": email, "password": old_password},
    )
    assert login.status_code == 200

    old_access = login.json()["access_token"]
    old_refresh = api_client.cookies.get("refresh_token")
    assert old_refresh

    requested = api_client.post(
        "/auth/password-reset/request",
        json={"correo": email},
    )
    assert requested.status_code == 202
    assert requested.json()["reset_link"]

    reset_token = parse_qs(urlparse(requested.json()["reset_link"]).query)["token"][0]

    confirmation = {
        "token": reset_token,
        "nueva_password": new_password,
    }

    confirmed = api_client.post(
        "/auth/password-reset/confirm",
        json=confirmation,
    )
    assert confirmed.status_code == 200

    reused = api_client.post(
        "/auth/password-reset/confirm",
        json=confirmation,
    )
    assert reused.status_code == 400

    old_access_response = api_client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {old_access}"},
    )
    assert old_access_response.status_code == 401

    old_refresh_response = api_client.post(
        "/auth/refresh",
        headers={
            "Origin": origin,
            "Cookie": f"refresh_token={old_refresh}",
        },
    )
    assert old_refresh_response.status_code == 401

    old_login = api_client.post(
        "/auth/login",
        headers={"Origin": origin},
        json={"email": email, "password": old_password},
    )
    assert old_login.status_code == 401

    new_login = api_client.post(
        "/auth/login",
        headers={"Origin": origin},
        json={"email": email, "password": new_password},
    )
    assert new_login.status_code == 200


def test_flujo_http_de_permisos_para_cuenta_estudiante(api_client, origin):
    unauthorized = api_client.get("/api/v1/owners")
    assert unauthorized.status_code == 401

    email = f"permissions-{uuid4().hex[:12]}@example.com"

    registered = api_client.post(
        "/auth/register",
        json={
            "email": email,
            "full_name": "E2E Student",
            "password": "StrongPass123!",
        },
    )
    assert registered.status_code == 201

    login = api_client.post(
        "/auth/login",
        headers={"Origin": origin},
        json={
            "email": email,
            "password": "StrongPass123!",
        },
    )
    assert login.status_code == 200

    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    allowed = api_client.get(
        "/api/v1/owners",
        headers=headers,
    )
    assert allowed.status_code == 200

    forbidden = api_client.post(
        "/api/v1/owners",
        headers=headers,
        json={
            "rut": _unique_rut(),
            "nombre_completo": "Forbidden Owner",
            "telefono": "+56912345678",
            "direccion": "Calle 2",
        },
    )
    assert forbidden.status_code == 403

    deleted = api_client.delete(
        "/api/v1/owners/1",
        headers=headers,
    )
    assert deleted.status_code == 403
