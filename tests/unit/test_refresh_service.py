from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from application.services.auth_service import AuthServicio
from infrastructure.models.models import Usuario, SessionUsuario
from infrastructure.security.refresh import hash_refresh_token
from infrastructure.security.jwt import verify_access_token


@pytest.fixture
def usuario():
    return Usuario(
        id=1,
        email="test@example.com",
        full_name="Usuario de prueba",
        is_active=True,
        role_id=3,
        token_version=0,
    )


@pytest.fixture
def sesion():
    return SessionUsuario(
        id=1,
        user_id=1,
        family_id="familia-prueba",
        refresh_token=hash_refresh_token("refresh-original"),
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        used_at=None,
        is_revoked=False,
    )


@pytest.fixture
def repositorios(usuario, sesion):
    user_repo = MagicMock()
    session_repo = MagicMock()

    user_repo.get_by_id.return_value = usuario
    session_repo.get_by_refresh_token_for_update.return_value = sesion

    return user_repo, session_repo


def test_refresh_genera_access_token(repositorios, usuario):
    user_repo, session_repo = repositorios
    servicio = AuthServicio(user_repo, session_repo)

    tokens, nuevo_refresh = servicio.refresh("refresh-original")

    payload = verify_access_token(tokens.access_token)

    assert payload["sub"] == str(usuario.id)
    assert payload["version"] == usuario.token_version
    assert payload["type"] == "access"


def test_refresh_rota_token(repositorios, sesion):
    user_repo, session_repo = repositorios
    servicio = AuthServicio(user_repo, session_repo)

    _, nuevo_refresh = servicio.refresh("refresh-original")

    session_repo.rotate.assert_called_once()

    anterior, nueva = session_repo.rotate.call_args.args

    assert anterior is sesion
    assert nuevo_refresh != "refresh-original"
    assert nueva.refresh_token == hash_refresh_token(nuevo_refresh)
    assert nueva.refresh_token != nuevo_refresh
    assert nueva.used_at is None
    assert nueva.is_revoked is False


def test_refresh_conserva_familia(repositorios, sesion):
    user_repo, session_repo = repositorios
    servicio = AuthServicio(user_repo, session_repo)

    servicio.refresh("refresh-original")

    nueva = session_repo.rotate.call_args.args[1]

    assert nueva.family_id == sesion.family_id
    assert nueva.user_id == sesion.user_id


def test_refresh_busca_por_hash(repositorios):
    user_repo, session_repo = repositorios
    servicio = AuthServicio(user_repo, session_repo)

    servicio.refresh("refresh-original")

    session_repo.get_by_refresh_token_for_update.assert_called_once_with(
        hash_refresh_token("refresh-original")
    )


def test_refresh_inexistente(repositorios):
    user_repo, session_repo = repositorios
    session_repo.get_by_refresh_token_for_update.return_value = None

    servicio = AuthServicio(user_repo, session_repo)

    with pytest.raises(HTTPException) as exc:
        servicio.refresh("token-inexistente")

    assert exc.value.status_code == 401
    session_repo.rotate.assert_not_called()


def test_refresh_expirado(repositorios, sesion):
    user_repo, session_repo = repositorios
    sesion.expires_at = datetime.now(timezone.utc) - timedelta(days=1)

    servicio = AuthServicio(user_repo, session_repo)

    with pytest.raises(HTTPException) as exc:
        servicio.refresh("refresh-original")

    assert exc.value.status_code == 401
    session_repo.rotate.assert_not_called()


def test_refresh_revocado(repositorios, sesion):
    user_repo, session_repo = repositorios
    sesion.is_revoked = True

    servicio = AuthServicio(user_repo, session_repo)

    with pytest.raises(HTTPException) as exc:
        servicio.refresh("refresh-original")

    assert exc.value.status_code == 401
    session_repo.rotate.assert_not_called()


def test_refresh_reutilizado_revoca_familia(repositorios, sesion):
    user_repo, session_repo = repositorios
    sesion.used_at = datetime.now(timezone.utc)

    servicio = AuthServicio(user_repo, session_repo)

    with pytest.raises(HTTPException) as exc:
        servicio.refresh("refresh-original")

    assert exc.value.status_code == 401

    session_repo.revoke_family.assert_called_once_with(
        sesion.family_id
    )

    session_repo.rotate.assert_not_called()


def test_refresh_usuario_inactivo(repositorios, usuario, sesion):
    user_repo, session_repo = repositorios
    usuario.is_active = False

    servicio = AuthServicio(user_repo, session_repo)

    with pytest.raises(HTTPException) as exc:
        servicio.refresh("refresh-original")

    assert exc.value.status_code == 401

    session_repo.revoke_family.assert_called_once_with(
        sesion.family_id
    )

    session_repo.rotate.assert_not_called()


def test_refresh_usuario_inexistente(repositorios, sesion):
    user_repo, session_repo = repositorios
    user_repo.get_by_id.return_value = None

    servicio = AuthServicio(user_repo, session_repo)

    with pytest.raises(HTTPException) as exc:
        servicio.refresh("refresh-original")

    assert exc.value.status_code == 401

    session_repo.revoke_family.assert_called_once_with(
        sesion.family_id
    )

    session_repo.rotate.assert_not_called()