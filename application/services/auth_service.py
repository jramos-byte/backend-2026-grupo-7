from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from infrastructure.models.models import Usuario
from infrastructure.repositories.user_repository import UserRepo
from infrastructure.security.password import hash_password
from presentation.schemas.dtos.auth import (
    RegistroRequest,
    UsuarioResponse,
)
from infrastructure.security.password import verify_password
from presentation.schemas.dtos.auth import LoginRequest

class AuthServicio:

    def __init__(self, user_repo: UserRepo):
        self.user_repo = user_repo

    def registrar(self, datos: RegistroRequest) -> UsuarioResponse:
        email = str(datos.email).lower()
        full_name = datos.full_name.strip()

        if not full_name:
            raise HTTPException(
                status_code=422,
                detail="El nombre no puede estar vacio",
            )

        if self.user_repo.obtener_por_email(email):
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
            usuario = self.user_repo.crear_usuario(usuario)

        except IntegrityError:
            self.user_repo.db.rollback()

            if self.user_repo.obtener_por_email(email):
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

        usuario = self.user_repo.obtener_por_email(email)

        if usuario is None:
            raise HTTPException(
                status_code=401,
                detail="Credenciales invalidas",
            )

        if not verify_password(
            datos.password,
            usuario.hashed_password,
        ):
            raise HTTPException(
                status_code=401,
                detail="Credenciales invalidas",
            )

        if not usuario.is_active:
            raise HTTPException(
                status_code=401,
                detail="Credenciales invalidas",
            )

        return usuario