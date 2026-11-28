from fastapi import APIRouter, Depends, status
from application.services.auth_service import AuthServicio
from presentation.dependencies import get_auth_service
from presentation.schemas.dtos.auth import (
    RegistroRequest,
    UsuarioResponse,
)
from infrastructure.models.models import Usuario
from presentation.dependencies import get_current_user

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