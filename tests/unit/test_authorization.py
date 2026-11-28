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
        role=Rol(id=3, name="estudiante"),
    )


@pytest.fixture
def repo():
    with patch("presentation.dependencies.UserRepo") as mock:
        yield mock.return_value


def test_usuario_autenticado(repo, usuario):
    repo.obtener_por_id.return_value = usuario

    resultado = get_current_user(
        payload={"sub": "1"},
        db=MagicMock(),
    )

    assert resultado.id == 1
    repo.obtener_por_id.assert_called_once_with(1)


def test_usuario_inexistente(repo):
    repo.obtener_por_id.return_value = None

    with pytest.raises(HTTPException) as exc:
        get_current_user(
            payload={"sub": "1"},
            db=MagicMock(),
        )

    assert exc.value.status_code == 401


def test_usuario_inactivo(repo, usuario):
    usuario.is_active = False
    repo.obtener_por_id.return_value = usuario

    with pytest.raises(HTTPException) as exc:
        get_current_user(
            payload={"sub": "1"},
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