from fastapi import APIRouter, Depends, status
from application.services.auth_service import AuthServicio
from presentation.dependencies import get_auth_service
from presentation.schemas.dtos.auth import (
    RegistroRequest,
    UsuarioResponse,
)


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