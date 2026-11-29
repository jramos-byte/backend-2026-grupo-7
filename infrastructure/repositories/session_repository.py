from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.orm import Session
from infrastructure.models.models import RecuperacionContrasena, SessionUsuario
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

    def create_recovery_token(self, recovery: RecuperacionContrasena) -> RecuperacionContrasena:
        self.db.add(recovery)
        self.db.commit()
        self.db.refresh(recovery)
        return recovery

    def get_valid_recovery_token(self, token: str) -> Optional[RecuperacionContrasena]:
        return (
            self.db.query(RecuperacionContrasena)
            .filter(
                RecuperacionContrasena.token == token,
                RecuperacionContrasena.is_used == False,
                RecuperacionContrasena.expires_at > datetime.now(timezone.utc),
            )
            .first()
        )

    def mark_recovery_token_used(self, recovery: RecuperacionContrasena) -> None:
        recovery.is_used = True
        self.db.commit()

    def get_by_refresh_token_for_update(
        self, token_hash: str
    ) -> Optional[SessionUsuario]:
        consulta = (
            select(SessionUsuario)
            .where(
                SessionUsuario.refresh_token == token_hash
            )
            .with_for_update()
        )

        return self.db.execute(
            consulta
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
