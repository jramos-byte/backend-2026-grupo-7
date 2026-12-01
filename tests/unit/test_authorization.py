from unittest.mock import MagicMock, patch
import pytest
from fastapi import HTTPException
from infrastructure.models.models import Usuario, Rol
from presentation.dependencies import (
    get_current_user,
    require_roles,
)


@pytest.fixture
def usuario():
    return Usuario(
        id=1,
        email="test@example.com",
        full_name="Usuario de prueba",
        is_active=True,
        token_version=0,
        role=Rol(id=3, name="estudiante"),
    )


@pytest.fixture
def repo():
    with patch("presentation.dependencies.UserRepository") as mock:
        yield mock.return_value


def test_usuario_autenticado(repo, usuario):
    repo.get_by_id.return_value = usuario

    resultado = get_current_user(
        payload={"sub": "1", "version": 0},
        db=MagicMock(),
    )

    assert resultado.id == 1
    repo.get_by_id.assert_called_once_with(1)


def test_usuario_inexistente(repo):
    repo.get_by_id.return_value = None

    with pytest.raises(HTTPException) as exc:
        get_current_user(
            payload={"sub": "1", "version": 0},
            db=MagicMock(),
        )

    assert exc.value.status_code == 401


def test_usuario_inactivo(repo, usuario):
    usuario.is_active = False
    repo.get_by_id.return_value = usuario

    with pytest.raises(HTTPException) as exc:
        get_current_user(
            payload={"sub": "1", "version": 0},
            db=MagicMock(),
        )

    assert exc.value.status_code == 401


def test_rol_permitido(usuario):
    verificar = require_roles("estudiante")

    resultado = verificar(usuario)

    assert resultado.id == usuario.id


def test_rol_no_permitido(usuario):
    verificar = require_roles("admin", "veterinario")

    with pytest.raises(HTTPException) as exc:
        verificar(usuario)

    assert exc.value.status_code == 403


def test_admin_permitido(usuario):
    usuario.role = Rol(id=1, name="admin")

    verificar = require_roles("admin")

    resultado = verificar(usuario)

    assert resultado.role.name == "admin"


def test_usuario_sin_rol(usuario):
    usuario.role = None

    verificar = require_roles("admin")

    with pytest.raises(HTTPException) as exc:
        verificar(usuario)

    assert exc.value.status_code == 403


def test_multiples_roles_permitidos(usuario):
    verificar = require_roles(
        "admin",
        "veterinario",
        "estudiante",
    )

    resultado = verificar(usuario)

    assert resultado.id == usuario.id


def test_token_version_valida(repo, usuario):
    usuario.token_version = 2
    repo.get_by_id.return_value = usuario

    resultado = get_current_user(
        payload={"sub": "1", "version": 2},
        db=MagicMock(),
    )

    assert resultado.id == usuario.id


def test_token_version_antigua(repo, usuario):
    usuario.token_version = 2
    repo.get_by_id.return_value = usuario

    with pytest.raises(HTTPException) as exc:
        get_current_user(
            payload={"sub": "1", "version": 1},
            db=MagicMock(),
        )

    assert exc.value.status_code == 401
    assert exc.value.detail == "Token invalidado"


def test_token_sin_version(repo, usuario):
    repo.get_by_id.return_value = usuario

    with pytest.raises(HTTPException) as exc:
        get_current_user(
            payload={"sub": "1"},
            db=MagicMock(),
        )

    assert exc.value.status_code == 401
