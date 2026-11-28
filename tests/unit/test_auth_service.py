from unittest.mock import MagicMock
import pytest
from fastapi import HTTPException
from application.services.auth_service import AuthServicio
from infrastructure.models.models import Rol
from infrastructure.security.password import verify_password
from presentation.schemas.dtos.auth import RegistroRequest
from infrastructure.models.models import Usuario
from infrastructure.security.password import hash_password
from presentation.schemas.dtos.auth import LoginRequest


@pytest.fixture
def repo():
    repositorio = MagicMock()

    repositorio.obtener_por_email.return_value = None

    repositorio.obtener_rol_por_nombre.return_value = Rol(
        id=3,
        name="estudiante",
    )

    def crear_usuario(usuario):
        usuario.id = 1
        return usuario

    repositorio.crear_usuario.side_effect = crear_usuario

    return repositorio


@pytest.fixture
def datos():
    return RegistroRequest(
        email="test@example.com",
        full_name="Usuario de prueba",
        password="Veterinaria123",
    )


def test_registro_exitoso(repo, datos):
    servicio = AuthServicio(repo)

    resultado = servicio.registrar(datos)

    assert resultado.id == 1
    assert resultado.email == datos.email
    assert resultado.full_name == datos.full_name
    assert resultado.is_active is True

    repo.crear_usuario.assert_called_once()


def test_registro_password_hasheada(repo, datos):
    servicio = AuthServicio(repo)

    servicio.registrar(datos)

    usuario = repo.crear_usuario.call_args.args[0]

    assert usuario.hashed_password != datos.password
    assert usuario.hashed_password.startswith("$argon2id$")
    assert verify_password(
        datos.password,
        usuario.hashed_password,
    )


def test_registro_asigna_rol_estudiante(repo, datos):
    servicio = AuthServicio(repo)

    resultado = servicio.registrar(datos)

    assert resultado.rol == "estudiante"

    usuario = repo.crear_usuario.call_args.args[0]

    assert usuario.role_id == 3

    repo.obtener_rol_por_nombre.assert_called_once_with(
        "estudiante"
    )


def test_registro_correo_duplicado(repo, datos):
    repo.obtener_por_email.return_value = MagicMock()

    servicio = AuthServicio(repo)

    with pytest.raises(HTTPException) as exc:
        servicio.registrar(datos)

    assert exc.value.status_code == 409

    repo.crear_usuario.assert_not_called()


def test_registro_sin_rol_configurado(repo, datos):
    repo.obtener_rol_por_nombre.return_value = None

    servicio = AuthServicio(repo)

    with pytest.raises(HTTPException) as exc:
        servicio.registrar(datos)

    assert exc.value.status_code == 500

    repo.crear_usuario.assert_not_called()


def test_registro_no_expone_password(repo, datos):
    servicio = AuthServicio(repo)

    resultado = servicio.registrar(datos).model_dump()

    assert "password" not in resultado
    assert "hashed_password" not in resultado
    assert datos.password not in str(resultado)


def test_registro_normaliza_correo(repo, datos):
    datos.email = "TEST@example.com"

    servicio = AuthServicio(repo)

    resultado = servicio.registrar(datos)

    assert resultado.email == "test@example.com"

    repo.obtener_por_email.assert_called_once_with(
        "test@example.com"
    )


def test_registro_nombre_solo_espacios(repo, datos):
    datos.full_name = "   "

    servicio = AuthServicio(repo)

    with pytest.raises(HTTPException) as exc:
        servicio.registrar(datos)

    assert exc.value.status_code == 422

    repo.crear_usuario.assert_not_called()

@pytest.fixture
def usuario_login():
    return Usuario(
        id=1,
        email="test@example.com",
        full_name="Usuario de prueba",
        hashed_password=hash_password("Veterinaria123"),
        is_active=True,
        role_id=3,
    )


def test_login_credenciales_correctas(repo, usuario_login):
    repo.obtener_por_email.return_value = usuario_login

    servicio = AuthServicio(repo)

    resultado = servicio.autenticar(
        LoginRequest(
            email="test@example.com",
            password="Veterinaria123",
        )
    )

    assert resultado.id == usuario_login.id


def test_login_password_incorrecta(repo, usuario_login):
    repo.obtener_por_email.return_value = usuario_login

    servicio = AuthServicio(repo)

    with pytest.raises(HTTPException) as exc:
        servicio.autenticar(
            LoginRequest(
                email="test@example.com",
                password="Incorrecta123",
            )
        )

    assert exc.value.status_code == 401
    assert exc.value.detail == "Credenciales invalidas"


def test_login_usuario_inexistente(repo):
    servicio = AuthServicio(repo)

    with pytest.raises(HTTPException) as exc:
        servicio.autenticar(
            LoginRequest(
                email="noexiste@example.com",
                password="Veterinaria123",
            )
        )

    assert exc.value.status_code == 401
    assert exc.value.detail == "Credenciales invalidas"


def test_login_usuario_inactivo(repo, usuario_login):
    usuario_login.is_active = False
    repo.obtener_por_email.return_value = usuario_login

    servicio = AuthServicio(repo)

    with pytest.raises(HTTPException) as exc:
        servicio.autenticar(
            LoginRequest(
                email="test@example.com",
                password="Veterinaria123",
            )
        )

    assert exc.value.status_code == 401


def test_login_normaliza_correo(repo, usuario_login):
    repo.obtener_por_email.return_value = usuario_login

    servicio = AuthServicio(repo)

    servicio.autenticar(
        LoginRequest(
            email="TEST@example.com",
            password="Veterinaria123",
        )
    )

    repo.obtener_por_email.assert_called_once_with(
        "test@example.com"
    )