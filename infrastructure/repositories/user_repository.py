from datetime import datetime
from typing import Optional
from sqlalchemy.orm import Session
from infrastructure.models.models import Usuario, Rol
from sqlalchemy import select


class UserRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, user_id: int) -> Optional[Usuario]:
        return self.db.query(Usuario).filter(Usuario.id == user_id).first()

    def get_by_email(self, email: str) -> Optional[Usuario]:
        return self.db.query(Usuario).filter(Usuario.email == email).first()

    def create(self, user: Usuario) -> Usuario:
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        return user

    def update_password(self, user: Usuario, new_hashed_password: str) -> Usuario:
        user.hashed_password = new_hashed_password
        user.token_version += 1
        self.db.commit()
        self.db.refresh(user)
        return user

    def increment_failed_attempts(
        self,
        user: Usuario,
        locked_until: Optional[datetime] = None,
        commit: bool = True,
    ) -> Usuario:

        user.failed_attempts += 1

        if locked_until is not None:
            user.locked_until = locked_until

        if commit:
            self.db.commit()
            self.db.refresh(user)
        else:
            self.db.flush()

        return user

    def reset_failed_attempts(
        self,
        user: Usuario,
        commit: bool = True,
    ) -> Usuario:

        user.failed_attempts = 0
        user.locked_until = None

        if commit:
            self.db.commit()
            self.db.refresh(user)
        else:
            self.db.flush()

        return user

    def increment_token_version(self, user: Usuario) -> Usuario:
        user.token_version += 1
        self.db.commit()
        self.db.refresh(user)
        return user
    
    def obtener_rol_por_nombre(self, name: str) -> Rol | None:
        return (
            self.db.query(Rol)
            .filter(Rol.name == name)
            .first()
        )

    def get_by_email_for_update(
        self, email: str
    ) -> Optional[Usuario]:
        consulta = (
            select(Usuario)
            .where(Usuario.email == email)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        return self.db.execute(
            consulta
        ).scalar_one_or_none()

    def get_by_id_for_update(
        self, user_id: int
    ) -> Optional[Usuario]:
        consulta = (
            select(Usuario)
            .where(Usuario.id == user_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        return self.db.execute(
            consulta
        ).scalar_one_or_none()
