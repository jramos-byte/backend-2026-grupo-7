import pytest
from pydantic import ValidationError

from presentation.schemas.dtos.auth import (
    RegistroRequest,
    LoginRequest,
    UsuarioResponse,
)


def test_registro_valido():
    usuario = RegistroRequest(
        email="test@example.com",
        full_name="Usuario de prueba",
        password="Veterinaria123",
    )

    assert usuario.email == "test@example.com"
    assert usuario.full_name == "Usuario de prueba"


def test_correo_invalido():
    with pytest.raises(ValidationError):
        RegistroRequest(
            email="correo_invalido",
            full_name="Usuario de prueba",
            password="Veterinaria123",
        )


def test_password_corta():
    with pytest.raises(ValidationError):
        RegistroRequest(
            email="test@example.com",
            full_name="Usuario de prueba",
            password="1234",
        )


@pytest.mark.parametrize(
    "campo, valor",
    [
        ("rol", "admin"),
        ("role_id", 1),
        ("is_active", True),
    ],
)
def test_registro_no_permite_asignar_privilegios(campo, valor):
    with pytest.raises(ValidationError):
        RegistroRequest(
            email="test@example.com",
            full_name="Usuario de prueba",
            password="Veterinaria123",
            **{campo: valor},
        )


def test_registro_nombre_vacio():
    with pytest.raises(ValidationError):
        RegistroRequest(
            email="test@example.com",
            full_name="",
            password="Veterinaria123",
        )


def test_login_valido():
    login = LoginRequest(
        email="test@example.com",
        password="Veterinaria123",
    )

    assert login.email == "test@example.com"


def test_login_password_vacia():
    with pytest.raises(ValidationError):
        LoginRequest(
            email="test@example.com",
            password="",
        )


def test_usuario_no_expone_password():
    usuario = UsuarioResponse(
        id=1,
        email="test@example.com",
        full_name="Usuario de prueba",
        rol="estudiante",
        is_active=True,
        hashed_password="hash_de_prueba",
    )

    datos = usuario.model_dump()

    assert "password" not in datos
    assert "password_hash" not in datos
    assert "hashed_password" not in datos
