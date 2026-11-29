from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.orm import Session
from infrastructure.models.models import SessionUsuario, Usuario
from sqlalchemy import select


class SessionRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(self, session: SessionUsuario) -> SessionUsuario:
        self.db.add(session)
        self.db.commit()
        self.db.refresh(session)
        return session

    def get_by_refresh_token(self, refresh_token: str) -> Optional[SessionUsuario]:
        return (
            self.db.query(SessionUsuario)
            .filter(SessionUsuario.refresh_token == refresh_token)
            .first()
        )

    def mark_as_used(self, session: SessionUsuario) -> SessionUsuario:
        session.used_at = datetime.now(timezone.utc)
        self.db.commit()
        self.db.refresh(session)
        return session

    def revoke(self, session: SessionUsuario) -> None:
        session.is_revoked = True
        self.db.commit()

    def revoke_family(self, family_id: str) -> None:
        self.db.query(SessionUsuario).filter(
            SessionUsuario.family_id == family_id,
            SessionUsuario.is_revoked == False,
        ).update({"is_revoked": True})
        self.db.commit()

    def revoke_all_for_user(self, user_id: int) -> None:
        self.db.query(SessionUsuario).filter(
            SessionUsuario.user_id == user_id,
            SessionUsuario.is_revoked == False,
        ).update({"is_revoked": True})
        self.db.commit()

    def get_by_refresh_token_for_update(
        self, token_hash: str
    ) -> Optional[SessionUsuario]:

        consulta_usuario = select(
            SessionUsuario.user_id
        ).where(
            SessionUsuario.refresh_token == token_hash
        )

        user_id = self.db.execute(
            consulta_usuario
        ).scalar_one_or_none()

        if user_id is None:
            return None

        bloqueo_usuario = (
            select(Usuario)
            .where(Usuario.id == user_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        usuario = self.db.execute(
            bloqueo_usuario
        ).scalar_one_or_none()

        if usuario is None:
            return None

        consulta_sesion = (
            select(SessionUsuario)
            .where(
                SessionUsuario.refresh_token == token_hash
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        return self.db.execute(
            consulta_sesion
        ).scalar_one_or_none()

    def rotate(
        self,
        current_session: SessionUsuario,
        new_session: SessionUsuario,
    ) -> SessionUsuario:
        try:
            current_session.used_at = datetime.now(
                timezone.utc
            )

            self.db.add(new_session)
            self.db.commit()
            self.db.refresh(new_session)

            return new_session

        except Exception:
            self.db.rollback()
            raise
