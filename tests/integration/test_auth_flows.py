from sqlalchemy import inspect, select
from sqlalchemy.orm import sessionmaker

from infrastructure.models.models import SessionUsuario, Usuario

ORIGIN = "http://testserver"


def test_alembic_migra_esquema_completo(migrated_client):
    _client, engine = migrated_client
    tables = set(inspect(engine).get_table_names())
    assert {
        "estudiantes",
        "duenos",
        "mascotas",
        "consultas",
        "usuarios",
        "rol",
        "sesiones_de_usuario",
        "password_reset_tokens",
        "alembic_version",
    } <= tables


def test_registro_persiste_usuario_estudiante_y_no_expone_hash(migrated_client):
    client, engine = migrated_client
    response = client.post(
        "/auth/register",
        json={
            "email": "nuevo@example.com",
            "full_name": "  Nuevo Usuario  ",
            "password": "StrongPass123!",
        },
    )
    assert response.status_code == 201
    assert response.json()["rol"] == "estudiante"
    assert response.json()["full_name"] == "Nuevo Usuario"
    assert "hashed_password" not in response.json()
    with sessionmaker(bind=engine)() as session:
        user = session.execute(
            select(Usuario).where(Usuario.email == "nuevo@example.com")
        ).scalar_one()
        assert user.hashed_password != "StrongPass123!"
        assert user.role.name == "estudiante"
    role_escalation = client.post(
        "/auth/register",
        json={
            "email": "escalation@example.com",
            "full_name": "Role Escalation",
            "password": "StrongPass123!",
            "role": "admin",
        },
    )
    assert role_escalation.status_code == 422


def test_login_y_endpoint_me_rechazan_credenciales_incorrectas(registered_user):
    client, user = registered_user
    wrong = client.post(
        "/auth/login",
        headers={"Origin": ORIGIN},
        json={"email": user["email"], "password": "WrongPassword123!"},
    )
    assert wrong.status_code == 401

    login = client.post(
        "/auth/login",
        headers={"Origin": ORIGIN},
        json={"email": user["email"], "password": "StrongPass123!"},
    )
    assert login.status_code == 200
    assert login.headers["cache-control"] == "no-store"
    access_token = login.json()["access_token"]
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {access_token}"})
    assert me.status_code == 200 and me.json()["email"] == user["email"]
    assert client.get("/auth/me").status_code == 401


def test_refresh_rotado_si_se_reutiliza_revoca_toda_la_familia(
    registered_user, migrated_client
):
    client, user = registered_user
    _client, engine = migrated_client
    login = client.post(
        "/auth/login",
        headers={"Origin": ORIGIN},
        json={"email": user["email"], "password": "StrongPass123!"},
    )
    old_refresh = client.cookies.get("refresh_token")
    assert login.status_code == 200 and old_refresh

    rotated = client.post("/auth/refresh", headers={"Origin": ORIGIN})
    assert rotated.status_code == 200
    new_refresh = client.cookies.get("refresh_token")
    assert new_refresh and new_refresh != old_refresh

    replay = client.post(
        "/auth/refresh",
        headers={"Origin": ORIGIN, "Cookie": f"refresh_token={old_refresh}"},
    )
    assert replay.status_code == 401
    with sessionmaker(bind=engine)() as session:
        sessions = (
            session.execute(
                select(SessionUsuario).where(SessionUsuario.user_id == user["id"])
            )
            .scalars()
            .all()
        )
        assert len(sessions) == 2
        assert all(session.is_revoked for session in sessions)


def test_estudiante_puede_leer_pero_no_escribir_o_eliminar(registered_user):
    client, user = registered_user
    login = client.post(
        "/auth/login",
        headers={"Origin": ORIGIN},
        json={"email": user["email"], "password": "StrongPass123!"},
    )
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/v1/owners", headers=headers).status_code == 200
    assert (
        client.post(
            "/api/v1/owners",
            headers=headers,
            json={
                "rut": "19123456-7",
                "nombre_completo": "Test Owner",
                "telefono": "+56912345678",
                "direccion": "Calle 1",
            },
        ).status_code
        == 403
    )
    assert client.delete("/api/v1/owners/1", headers=headers).status_code == 403


def test_recuperacion_cambia_password_es_de_un_solo_uso_e_invalida_sesiones(
    registered_user, monkeypatch
):
    client, user = registered_user
    old_login = client.post(
        "/auth/login",
        headers={"Origin": ORIGIN},
        json={"email": user["email"], "password": "StrongPass123!"},
    )
    access_token = old_login.json()["access_token"]
    old_refresh = client.cookies.get("refresh_token")

    monkeypatch.setenv("RESET_DELIVERY", "json")
    requested = client.post(
        "/auth/password-reset/request", json={"correo": user["email"]}
    )
    assert requested.status_code == 202
    assert requested.json()["reset_link"]
    reset_token = requested.json()["reset_link"].split("token=", 1)[1]
    payload = {"token": reset_token, "nueva_password": "ChangedPass456!"}

    confirmed = client.post("/auth/password-reset/confirm", json=payload)
    assert confirmed.status_code == 200
    assert client.post("/auth/password-reset/confirm", json=payload).status_code == 400
    assert (
        client.get(
            "/auth/me", headers={"Authorization": f"Bearer {access_token}"}
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/auth/refresh",
            headers={"Origin": ORIGIN, "Cookie": f"refresh_token={old_refresh}"},
        ).status_code
        == 401
    )
    new_login = client.post(
        "/auth/login",
        headers={"Origin": ORIGIN},
        json={"email": user["email"], "password": "ChangedPass456!"},
    )
    assert new_login.status_code == 200
