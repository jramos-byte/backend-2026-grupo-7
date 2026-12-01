"""Integración de recuperación de contraseña: rutas reales, migraciones y BD temporal.

Complementan la prueba de tests/integration/test_auth_flows.py comprobando directamente
lo que queda guardado en la base de datos.
"""

from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from infrastructure.models.models import SessionUsuario, Usuario
from infrastructure.models.password_reset import PasswordResetToken

ORIGIN = "http://testserver"
OLD_PASSWORD = "StrongPass123!"
NEW_PASSWORD = "ChangedPass456!"


def _login(client, email, password):
    return client.post(
        "/auth/login",
        headers={"Origin": ORIGIN},
        json={"email": email, "password": password},
    )


def _request_token(client, email, monkeypatch):
    monkeypatch.setenv("RESET_DELIVERY", "json")
    response = client.post("/auth/password-reset/request", json={"correo": email})
    assert response.status_code == 202
    return response.json()["reset_link"].split("token=", 1)[1]


def _user(engine, email):
    with sessionmaker(bind=engine)() as db:
        user = db.execute(select(Usuario).where(Usuario.email == email)).scalar_one()
        return {
            "id": user.id,
            "hashed_password": user.hashed_password,
            "token_version": user.token_version,
        }


def _sessions(engine, user_id):
    with sessionmaker(bind=engine)() as db:
        rows = db.execute(
            select(SessionUsuario).where(SessionUsuario.user_id == user_id)
        )
        return [row.is_revoked for row in rows.scalars()]


def _reset_tokens(engine, user_id):
    with sessionmaker(bind=engine)() as db:
        rows = db.execute(
            select(PasswordResetToken).where(PasswordResetToken.usuario_id == user_id)
        )
        return [row.used_at for row in rows.scalars()]


def test_restablecer_guarda_argon2id_sube_token_version_y_revoca_todas_las_sesiones(
    registered_user, migrated_client, monkeypatch
):
    client, user = registered_user
    _client, engine = migrated_client
    assert _login(client, user["email"], OLD_PASSWORD).status_code == 200
    assert _login(client, user["email"], OLD_PASSWORD).status_code == 200
    before = _user(engine, user["email"])
    sessions_before = _sessions(engine, before["id"])
    assert len(sessions_before) == 2
    assert not any(sessions_before)

    token = _request_token(client, user["email"], monkeypatch)
    response = client.post(
        "/auth/password-reset/confirm",
        json={"token": token, "nueva_password": NEW_PASSWORD},
    )
    assert response.status_code == 200

    after = _user(engine, user["email"])
    assert after["hashed_password"].startswith("$argon2id$")
    assert after["hashed_password"] != before["hashed_password"]
    assert NEW_PASSWORD not in after["hashed_password"]
    assert after["token_version"] == before["token_version"] + 1
    assert all(_sessions(engine, before["id"]))


def test_token_de_recuperacion_es_de_un_solo_uso_y_queda_marcado_en_la_bd(
    registered_user, migrated_client, monkeypatch
):
    client, user = registered_user
    _client, engine = migrated_client
    token = _request_token(client, user["email"], monkeypatch)
    user_id = _user(engine, user["email"])["id"]
    assert _reset_tokens(engine, user_id) == [None]

    first = client.post(
        "/auth/password-reset/confirm",
        json={"token": token, "nueva_password": NEW_PASSWORD},
    )
    assert first.status_code == 200
    saved_hash = _user(engine, user["email"])["hashed_password"]
    assert all(used_at is not None for used_at in _reset_tokens(engine, user_id))

    second = client.post(
        "/auth/password-reset/confirm",
        json={"token": token, "nueva_password": "OtherPass789!x"},
    )
    assert second.status_code == 400
    assert _user(engine, user["email"])["hashed_password"] == saved_hash
    assert _login(client, user["email"], NEW_PASSWORD).status_code == 200
    assert _login(client, user["email"], "OtherPass789!x").status_code == 401


def test_clave_debil_no_consume_el_token_y_no_cambia_nada(
    registered_user, migrated_client, monkeypatch
):
    client, user = registered_user
    _client, engine = migrated_client
    token = _request_token(client, user["email"], monkeypatch)
    before = _user(engine, user["email"])

    for weak in ("corta", "a" * 129):
        rejected = client.post(
            "/auth/password-reset/confirm",
            json={"token": token, "nueva_password": weak},
        )
        assert rejected.status_code == 422

    unchanged = _user(engine, user["email"])
    assert unchanged["hashed_password"] == before["hashed_password"]
    assert unchanged["token_version"] == before["token_version"]
    assert _reset_tokens(engine, before["id"]) == [None]

    accepted = client.post(
        "/auth/password-reset/confirm",
        json={"token": token, "nueva_password": NEW_PASSWORD},
    )
    assert accepted.status_code == 200
    assert _login(client, user["email"], NEW_PASSWORD).status_code == 200
