from typing import Optional

from pydantic import BaseModel, EmailStr, Field


class PasswordResetRequestDTO(BaseModel):
    correo: EmailStr = Field(..., max_length=100)


class PasswordResetRequestResponse(BaseModel):
    message: str
    # Solo se llena con RESET_DELIVERY=json (pruebas/demo).
    reset_link: Optional[str] = None


class PasswordResetConfirmDTO(BaseModel):
    token: str = Field(..., min_length=20, max_length=2048)
    nueva_password: str = Field(..., min_length=12, max_length=128)


class PasswordResetConfirmResponse(BaseModel):
    message: str
