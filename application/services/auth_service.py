from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from infrastructure.models.models import Usuario
from infrastructure.repositories.user_repository import UserRepository
from infrastructure.security.password import hash_password
from presentation.schemas.dtos.auth import (
    RegistroRequest,
    UsuarioResponse,
)
from infrastructure.security.password import verify_password
from presentation.schemas.dtos.auth import LoginRequest
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from infrastructure.models.models import SessionUsuario
from infrastructure.repositories.session_repository import SessionRepository
from infrastructure.security.jwt import create_access_token
from infrastructure.security.refresh import (
    create_refresh_token,
    hash_refresh_token,
    get_refresh_expiration,
)
from presentation.schemas.dtos.auth import TokenResponse

MAX_FAILED_ATTEMPTS = 5
LOCKOUT_MINUTES = 15

class AuthServicio:

    def __init__(
        self,
        user_repo: UserRepository,
        session_repo: SessionRepository | None = None,
    ):
        self.user_repo = user_repo
        self.session_repo = session_repo

    def registrar(self, datos: RegistroRequest) -> UsuarioResponse:
        email = str(datos.email).lower()
        full_name = datos.full_name.strip()

        if not full_name:
            raise HTTPException(
                status_code=422,
                detail="El nombre no puede estar vacio",
            )

        if self.user_repo.get_by_email(email):
            raise HTTPException(
                status_code=409,
                detail="El correo ya se encuentra registrado",
            )

        rol = self.user_repo.obtener_rol_por_nombre("estudiante")

        if rol is None:
            raise HTTPException(
                status_code=500,
                detail="No se encuentra configurado el rol predeterminado",
            )

        usuario = Usuario(
            email=email,
            full_name=full_name,
            hashed_password=hash_password(datos.password),
            is_active=True,
            role_id=rol.id,
        )

        try:
            usuario = self.user_repo.create(usuario)

        except IntegrityError:
            self.user_repo.db.rollback()

            if self.user_repo.get_by_email(email):
                raise HTTPException(
                    status_code=409,
                    detail="El correo ya se encuentra registrado",
                ) from None

            raise

        return UsuarioResponse(
            id=usuario.id,
            email=usuario.email,
            full_name=usuario.full_name,
            rol=rol.name,
            is_active=usuario.is_active,
        )

    def autenticar(self, datos: LoginRequest) -> Usuario:
        email = str(datos.email).lower()

        usuario = self.user_repo.get_by_email_for_update(email)

        ahora = datetime.now(timezone.utc)

        error_credenciales = HTTPException(
            status_code=401,
            detail="Credenciales invalidas",
            headers={"WWW-Authenticate": "Bearer"},
        )

        if usuario is None or not usuario.is_active:
            self.user_repo.db.rollback()
            raise error_credenciales

        if usuario.locked_until is not None:
            locked_until = usuario.locked_until

            if locked_until.tzinfo is None:
                locked_until = locked_until.replace(
                    tzinfo=timezone.utc
                )

            if locked_until > ahora:
                self.user_repo.db.rollback()
                raise error_credenciales

            usuario = self.user_repo.reset_failed_attempts(
                usuario,
                commit=False,
            )

        if not verify_password(
            datos.password,
            usuario.hashed_password,
        ):
            intentos = (usuario.failed_attempts or 0) + 1
            bloqueo = None

            if intentos >= MAX_FAILED_ATTEMPTS:
                bloqueo = ahora + timedelta(
                    minutes=LOCKOUT_MINUTES
                )

            self.user_repo.increment_failed_attempts(
                usuario,
                locked_until=bloqueo,
                commit=True,
            )

            raise error_credenciales

        self.user_repo.reset_failed_attempts(
            usuario,
            commit=False,
        )

        return usuario

    def login(self, datos: LoginRequest) -> tuple[TokenResponse, str]:
        if self.session_repo is None:
            raise RuntimeError(
                "Repositorio de sesiones no configurado"
            )

        try:
            usuario = self.autenticar(datos)

            access_token = create_access_token(
                user_id=usuario.id,
                token_version=usuario.token_version,
            )

            refresh_token = create_refresh_token()

            sesion = SessionUsuario(
                user_id=usuario.id,
                family_id=str(uuid4()),
                refresh_token=hash_refresh_token(refresh_token),
                expires_at=get_refresh_expiration(),
                used_at=None,
                is_revoked=False,
            )

            self.session_repo.create(sesion)

            return (
                TokenResponse(access_token=access_token),
                refresh_token,
            )

        except Exception:
            self.user_repo.db.rollback()
            raise

    def refresh(
        self, refresh_token: str
    ) -> tuple[TokenResponse, str]:

        if self.session_repo is None:
            raise RuntimeError(
                "Repositorio de sesiones no configurado"
            )

        error_token = HTTPException(
            status_code=401,
            detail="Refresh token invalido o expirado",
        )

        token_hash = hash_refresh_token(refresh_token)

        sesion = self.session_repo.get_by_refresh_token_for_update(
            token_hash
        )

        if sesion is None:
            raise error_token

        if sesion.used_at is not None:
            self.session_repo.revoke_family(sesion.family_id)
            raise error_token

        if sesion.is_revoked:
            raise error_token

        ahora = datetime.now(timezone.utc)
        expiracion = sesion.expires_at

        if expiracion.tzinfo is None:
            expiracion = expiracion.replace(tzinfo=timezone.utc)

        if expiracion <= ahora:
            raise error_token

        usuario = self.user_repo.get_by_id(sesion.user_id)

        if usuario is None or not usuario.is_active:
            self.session_repo.revoke_family(sesion.family_id)
            raise error_token

        nuevo_refresh = create_refresh_token()

        nueva_sesion = SessionUsuario(
            user_id=usuario.id,
            family_id=sesion.family_id,
            refresh_token=hash_refresh_token(nuevo_refresh),
            expires_at=get_refresh_expiration(),
            used_at=None,
            is_revoked=False,
        )

        access_token = create_access_token(
            user_id=usuario.id,
            token_version=usuario.token_version,
        )

        self.session_repo.rotate(
            sesion,
            nueva_sesion,
        )

        return (
            TokenResponse(access_token=access_token),
            nuevo_refresh,
        )

    def logout(self, refresh_token: str) -> None:
        if self.session_repo is None:
            raise RuntimeError(
                "Repositorio de sesiones no configurado"
            )

        token_hash = hash_refresh_token(refresh_token)

        sesion = self.session_repo.get_by_refresh_token_for_update(
            token_hash
        )

        if sesion is None:
            return

        self.session_repo.revoke_family(sesion.family_id)
