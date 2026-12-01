"""Repositorio SQLAlchemy de recuperación (modelos definitivos de A).

  Usuario:        email, hashed_password, is_active, token_version
  SessionUsuario: user_id, is_revoked

Nota: PasswordResetToken (infrastructure/models/password_reset.py) es el modelo de C;
A tiene RecuperacionContrasena. Hay que dejar UNO solo: todo acceso a esa tabla está en
los métodos invalidate_pending_tokens / add_token / get_token / consume_token.
"""

from datetime import datetime

from sqlalchemy import update, select
from sqlalchemy.orm import Session

from infrastructure.models.password_reset import PasswordResetToken
from infrastructure.models.models import Usuario, SessionUsuario  # modelos de A


class SqlAlchemyPasswordResetRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_user_by_email(self, email: str):
        consulta = (
            select(Usuario)
            .where(Usuario.email == email)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        return self.db.execute(consulta).scalar_one_or_none()

    def get_user_by_id(self, user_id: int):
        consulta = (
            select(Usuario)
            .where(Usuario.id == user_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        return self.db.execute(consulta).scalar_one_or_none()

    def invalidate_pending_tokens(self, user_id: int, now: datetime) -> None:
        self.db.execute(
            update(PasswordResetToken)
            .where(
                PasswordResetToken.usuario_id == user_id,
                PasswordResetToken.used_at.is_(None),
            )
            .values(used_at=now)
        )

    def add_token(self, jti, user_id, created_at, expires_at) -> None:
        self.db.add(
            PasswordResetToken(
                jti=jti,
                usuario_id=user_id,
                created_at=created_at,
                expires_at=expires_at,
            )
        )
        self.db.flush()

    def get_token(self, jti: str):
        return self.db.execute(
            select(PasswordResetToken).where(PasswordResetToken.jti == jti)
        ).scalar_one_or_none()

    def consume_token(self, jti: str, now: datetime) -> bool:
        res = self.db.execute(
            update(PasswordResetToken)
            .where(
                PasswordResetToken.jti == jti,
                PasswordResetToken.used_at.is_(None),
                PasswordResetToken.expires_at > now,
            )
            .values(used_at=now)
        )
        return res.rowcount == 1

    def update_password(self, user_id: int, hashed_password: str) -> None:
        # token_version + 1 como expresión SQL (atómico, sin leer-modificar-escribir en Python).
        self.db.execute(
            update(Usuario)
            .where(Usuario.id == user_id)
            .values(
                hashed_password=hashed_password, token_version=Usuario.token_version + 1
            )
        )

    def revoke_all_sessions(self, user_id: int) -> None:
        self.db.execute(
            update(SessionUsuario)
            .where(
                SessionUsuario.user_id == user_id, SessionUsuario.is_revoked.is_(False)
            )
            .values(is_revoked=True)
        )

    # La transacción la controla el servicio: consumo del token + nueva clave + token_version
    # + sesiones revocadas se confirman con UN solo commit, o se revierten juntos.
    def commit(self) -> None:
        self.db.commit()

    def rollback(self) -> None:
        self.db.rollback()
