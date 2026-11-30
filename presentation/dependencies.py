import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from infrastructure.database import SessionLocal
from infrastructure.security.jwt import verify_access_token
from infrastructure.repositories.consultation_repository import ConsultationRepo
from infrastructure.repositories.owner_repository import OwnerRepo
from infrastructure.repositories.pet_repository import PetRepo
from infrastructure.repositories.student_repository import StudentRepo
from application.services.consultation_service import ConsultationServicio
from application.services.owner_service import OwnerServicio
from application.services.pet_service import PetServicio
from application.services.student_service import StudentServicio
from infrastructure.repositories.user_repository import UserRepository
from application.services.auth_service import AuthServicio
from infrastructure.models.models import Usuario
from infrastructure.repositories.session_repository import SessionRepository


bearer_scheme = HTTPBearer(auto_error=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_token_payload(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> dict:

    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Credenciales requeridas",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        return verify_access_token(credentials.credentials)

    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=401,
            detail="Token invalido o expirado",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None


def get_owner_service(db: Session = Depends(get_db)) -> OwnerServicio:
    return OwnerServicio(OwnerRepo(db))


def get_student_service(db: Session = Depends(get_db)) -> StudentServicio:
    return StudentServicio(StudentRepo(db))


def get_pet_service(db: Session = Depends(get_db)) -> PetServicio:
    return PetServicio(PetRepo(db), OwnerRepo(db))


def get_consultation_service(
    db: Session = Depends(get_db),
) -> ConsultationServicio:
    return ConsultationServicio(
        ConsultationRepo(db), PetRepo(db), StudentRepo(db)
    )

def get_auth_service(
    db: Session = Depends(get_db),
) -> AuthServicio:
    return AuthServicio(
        UserRepository(db),
        SessionRepository(db),
    )

def get_current_user(
    payload: dict = Depends(get_token_payload),
    db: Session = Depends(get_db),
) -> Usuario:

    repo = UserRepository(db)

    usuario = repo.get_by_id(int(payload["sub"]))

    if usuario is None or not usuario.is_active:
        raise HTTPException(
            status_code=401,
            detail="Usuario no autorizado",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if (
        type(payload.get("version")) is not int
        or payload["version"] != usuario.token_version
    ):
        raise HTTPException(
            status_code=401,
            detail="Token invalidado",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return usuario

def require_roles(*roles: str):

    def verificar_rol(
        usuario: Usuario = Depends(get_current_user),
    ) -> Usuario:

        if usuario.role is None or usuario.role.name not in roles:
            raise HTTPException(
                status_code=403,
                detail="Permisos insuficientes",
            )

        return usuario

    return verificar_rol

require_read = require_roles(
    "admin",
    "veterinario",
    "estudiante",
)

require_write = require_roles(
    "admin",
    "veterinario",
)

require_delete = require_roles("admin")