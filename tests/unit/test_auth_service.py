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
from datetime import datetime, timedelta, timezone
from infrastructure.models.models import SessionUsuario
from infrastructure.security.jwt import verify_access_token
from infrastructure.security.refresh import hash_refresh_token

@pytest.fixture
def repo():
    repositorio = MagicMock()

    repositorio.get_by_email.return_value = None
    repositorio.get_by_email_for_update.return_value = None

    repositorio.obtener_rol_por_nombre.return_value = Rol(
        id=3,
        name="estudiante",
    )

    def create(usuario):
        usuario.id = 1
        return usuario

    repositorio.create.side_effect = create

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

    repo.create.assert_called_once()


def test_registro_password_hasheada(repo, datos):
    servicio = AuthServicio(repo)

    servicio.registrar(datos)

    usuario = repo.create.call_args.args[0]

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

    usuario = repo.create.call_args.args[0]

    assert usuario.role_id == 3

    repo.obtener_rol_por_nombre.assert_called_once_with(
        "estudiante"
    )


def test_registro_correo_duplicado(repo, datos):
    repo.get_by_email.return_value = MagicMock()

    servicio = AuthServicio(repo)

    with pytest.raises(HTTPException) as exc:
        servicio.registrar(datos)

    assert exc.value.status_code == 409

    repo.create.assert_not_called()


def test_registro_sin_rol_configurado(repo, datos):
    repo.obtener_rol_por_nombre.return_value = None

    servicio = AuthServicio(repo)

    with pytest.raises(HTTPException) as exc:
        servicio.registrar(datos)

    assert exc.value.status_code == 500

    repo.create.assert_not_called()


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

    repo.get_by_email.assert_called_once_with(
        "test@example.com"
    )


def test_registro_nombre_solo_espacios(repo, datos):
    datos.full_name = "   "

    servicio = AuthServicio(repo)

    with pytest.raises(HTTPException) as exc:
        servicio.registrar(datos)

    assert exc.value.status_code == 422

    repo.create.assert_not_called()

@pytest.fixture
def usuario_login():
    return Usuario(
        id=1,
        email="test@example.com",
        full_name="Usuario de prueba",
        hashed_password=hash_password("Veterinaria123"),
        is_active=True,
        role_id=3,
        token_version=0,
        failed_attempts=0,
        locked_until=None,
    )

def test_login_credenciales_correctas(repo, usuario_login):
    repo.get_by_email_for_update.return_value = usuario_login

    servicio = AuthServicio(repo)

    resultado = servicio.autenticar(
        LoginRequest(
            email="test@example.com",
            password="Veterinaria123",
        )
    )

    assert resultado.id == usuario_login.id


def test_login_password_incorrecta(repo, usuario_login):
    repo.get_by_email_for_update.return_value = usuario_login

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
    repo.get_by_email_for_update.return_value = usuario_login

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
    repo.get_by_email_for_update.return_value = usuario_login

    servicio = AuthServicio(repo)

    servicio.autenticar(
        LoginRequest(
            email="TEST@example.com",
            password="Veterinaria123",
        )
    )

    repo.get_by_email_for_update.assert_called_once_with(
        "test@example.com"
    )

def test_login_incrementa_intentos_fallidos(repo, usuario_login):
    repo.get_by_email_for_update.return_value = usuario_login

    servicio = AuthServicio(repo)

    with pytest.raises(HTTPException) as exc:
        servicio.autenticar(
            LoginRequest(
                email="test@example.com",
                password="Incorrecta123",
            )
        )

    assert exc.value.status_code == 401

    repo.increment_failed_attempts.assert_called_once_with(
    usuario_login,
    locked_until=None,
    commit=True,
)


def test_login_bloquea_al_quinto_intento(repo, usuario_login):
    usuario_login.failed_attempts = 4
    repo.get_by_email_for_update.return_value = usuario_login

    servicio = AuthServicio(repo)

    with pytest.raises(HTTPException) as exc:
        servicio.autenticar(
            LoginRequest(
                email="test@example.com",
                password="Incorrecta123",
            )
        )

    assert exc.value.status_code == 401

    bloqueo = repo.increment_failed_attempts.call_args.kwargs[
        "locked_until"
    ]

    assert bloqueo is not None
    assert bloqueo > datetime.now(timezone.utc)


def test_login_cuenta_bloqueada(repo, usuario_login):
    usuario_login.failed_attempts = 5
    usuario_login.locked_until = datetime.now(
        timezone.utc
    ) + timedelta(minutes=15)

    repo.get_by_email_for_update.return_value = usuario_login

    servicio = AuthServicio(repo)

    with pytest.raises(HTTPException) as exc:
        servicio.autenticar(
            LoginRequest(
                email="test@example.com",
                password="Veterinaria123",
            )
        )

    assert exc.value.status_code == 401

    repo.reset_failed_attempts.assert_not_called()
    repo.increment_failed_attempts.assert_not_called()


def test_login_exitoso_reinicia_intentos(repo, usuario_login):
    usuario_login.failed_attempts = 3
    repo.get_by_email_for_update.return_value = usuario_login

    servicio = AuthServicio(repo)

    resultado = servicio.autenticar(
        LoginRequest(
            email="test@example.com",
            password="Veterinaria123",
        )
    )

    assert resultado.id == usuario_login.id

    repo.reset_failed_attempts.assert_called_once_with(
    usuario_login,
    commit=False,
)

def test_login_bloqueo_expirado(repo, usuario_login):
    usuario_login.failed_attempts = 5
    usuario_login.locked_until = datetime.now(
        timezone.utc
    ) - timedelta(minutes=1)

    repo.get_by_email_for_update.return_value = usuario_login

    def resetear(usuario, commit=True):
        usuario.failed_attempts = 0
        usuario.locked_until = None
        return usuario

    repo.reset_failed_attempts.side_effect = resetear

    servicio = AuthServicio(repo)

    resultado = servicio.autenticar(
        LoginRequest(
            email="test@example.com",
            password="Veterinaria123",
        )
    )

    assert resultado.id == usuario_login.id
    assert resultado.failed_attempts == 0
    assert resultado.locked_until is None


def test_login_bloqueo_expirado_password_incorrecta(
    repo, usuario_login
):
    usuario_login.failed_attempts = 5
    usuario_login.locked_until = datetime.now(
        timezone.utc
    ) - timedelta(minutes=1)

    repo.get_by_email_for_update.return_value = usuario_login

    def resetear(usuario, commit=True):
        usuario.failed_attempts = 0
        usuario.locked_until = None
        return usuario

    repo.reset_failed_attempts.side_effect = resetear

    servicio = AuthServicio(repo)

    with pytest.raises(HTTPException) as exc:
        servicio.autenticar(
            LoginRequest(
                email="test@example.com",
                password="Incorrecta123",
            )
        )

    assert exc.value.status_code == 401

    repo.increment_failed_attempts.assert_called_once_with(
    usuario_login,
    locked_until=None,
    commit=True,
)

def test_login_genera_access_token(repo, usuario_login):
    repo.get_by_email_for_update.return_value = usuario_login
    session_repo = MagicMock()

    servicio = AuthServicio(repo, session_repo)

    tokens, refresh = servicio.login(
        LoginRequest(
            email="test@example.com",
            password="Veterinaria123",
        )
    )

    payload = verify_access_token(tokens.access_token)

    assert payload["sub"] == str(usuario_login.id)
    assert payload["type"] == "access"
    assert payload["version"] == usuario_login.token_version
    assert tokens.token_type == "bearer"


def test_login_persiste_refresh_hasheado(repo, usuario_login):
    repo.get_by_email_for_update.return_value = usuario_login
    session_repo = MagicMock()

    servicio = AuthServicio(repo, session_repo)

    tokens, refresh = servicio.login(
        LoginRequest(
            email="test@example.com",
            password="Veterinaria123",
        )
    )

    session_repo.create.assert_called_once()

    sesion = session_repo.create.call_args.args[0]

    assert isinstance(sesion, SessionUsuario)
    assert sesion.user_id == usuario_login.id
    assert sesion.refresh_token == hash_refresh_token(refresh)
    assert sesion.refresh_token != refresh


def test_login_crea_sesion_valida(repo, usuario_login):
    repo.get_by_email_for_update.return_value = usuario_login
    session_repo = MagicMock()

    servicio = AuthServicio(repo, session_repo)

    servicio.login(
        LoginRequest(
            email="test@example.com",
            password="Veterinaria123",
        )
    )

    sesion = session_repo.create.call_args.args[0]

    assert sesion.family_id
    assert sesion.is_revoked is False
    assert sesion.used_at is None
    assert sesion.expires_at > datetime.now(timezone.utc)


def test_login_incorrecto_no_crea_sesion(repo, usuario_login):
    repo.get_by_email_for_update.return_value = usuario_login
    session_repo = MagicMock()

    servicio = AuthServicio(repo, session_repo)

    with pytest.raises(HTTPException) as exc:
        servicio.login(
            LoginRequest(
                email="test@example.com",
                password="Incorrecta123",
            )
        )

    assert exc.value.status_code == 401

    session_repo.create.assert_not_called()


def test_login_genera_familias_distintas(repo, usuario_login):
    repo.get_by_email_for_update.return_value = usuario_login
    session_repo = MagicMock()

    servicio = AuthServicio(repo, session_repo)

    datos = LoginRequest(
        email="test@example.com",
        password="Veterinaria123",
    )

    _, refresh_1 = servicio.login(datos)
    _, refresh_2 = servicio.login(datos)

    sesion_1 = session_repo.create.call_args_list[0].args[0]
    sesion_2 = session_repo.create.call_args_list[1].args[0]

    assert refresh_1 != refresh_2
    assert sesion_1.family_id != sesion_2.family_id