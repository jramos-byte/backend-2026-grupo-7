from fastapi import APIRouter, Depends, status
from application.services.auth_service import AuthServicio
from presentation.dependencies import get_auth_service
from presentation.schemas.dtos.auth import (
    RegistroRequest,
    UsuarioResponse,
)
from infrastructure.models.models import Usuario
from presentation.dependencies import get_current_user
from fastapi import Response
from presentation.schemas.dtos.auth import (
    LoginRequest,
    TokenResponse,
)
from presentation.security.cookies import set_refresh_cookie
from presentation.security.csrf import validate_origin
from fastapi import Cookie, HTTPException
from presentation.security.cookies import COOKIE_NAME
from presentation.security.cookies import delete_refresh_cookie
from presentation.schemas.dtos.auth import MensajeResponse

router = APIRouter(
    prefix="/auth",
    tags=["Autenticacion"],
)


@router.post(
    "/register",
    response_model=UsuarioResponse,
    status_code=status.HTTP_201_CREATED,
)
def registrar(
    datos: RegistroRequest,
    servicio: AuthServicio = Depends(get_auth_service),
):
    return servicio.registrar(datos)

@router.get(
    "/me",
    response_model=UsuarioResponse,
)
def obtener_usuario_actual(
    usuario: Usuario = Depends(get_current_user),
):
    return UsuarioResponse(
        id=usuario.id,
        email=usuario.email,
        full_name=usuario.full_name,
        rol=usuario.role.name,
        is_active=usuario.is_active,
    )

@router.post(
    "/login",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(validate_origin)],
)
def login(
    datos: LoginRequest,
    response: Response,
    servicio: AuthServicio = Depends(get_auth_service),
):
    tokens, refresh_token = servicio.login(datos)

    set_refresh_cookie(response, refresh_token)

    response.headers["Cache-Control"] = "no-store"

    return tokens

@router.post(
    "/refresh",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(validate_origin)],
)
def refresh(
    response: Response,
    refresh_token: str | None = Cookie(
        default=None,
        alias=COOKIE_NAME,
    ),
    servicio: AuthServicio = Depends(get_auth_service),
):
    if not refresh_token:
        raise HTTPException(
            status_code=401,
            detail="Refresh token requerido",
        )

    tokens, nuevo_refresh = servicio.refresh(refresh_token)

    set_refresh_cookie(response, nuevo_refresh)

    response.headers["Cache-Control"] = "no-store"

    return tokens

@router.post(
    "/logout",
    response_model=MensajeResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(validate_origin)],
)
def logout(
    response: Response,
    refresh_token: str | None = Cookie(
        default=None,
        alias=COOKIE_NAME,
    ),
    servicio: AuthServicio = Depends(get_auth_service),
):
    if refresh_token:
        servicio.logout(refresh_token)

    delete_refresh_cookie(response)

    response.headers["Cache-Control"] = "no-store"

    return MensajeResponse(
        mensaje="Sesion cerrada correctamente"
    )