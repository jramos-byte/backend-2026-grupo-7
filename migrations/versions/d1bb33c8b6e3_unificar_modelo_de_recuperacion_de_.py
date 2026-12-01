"""unificar modelo de recuperacion de contrasena

Revision ID: d1bb33c8b6e3
Revises: c0e43d948360
Create Date: 2026-11-29 09:16:35.374623

"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "d1bb33c8b6e3"
down_revision: Union[str, Sequence[str], None] = "c0e43d948360"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "password_reset_tokens",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("jti", sa.String(64), nullable=False),
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("used_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["usuario_id"], ["usuarios.id"]),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        "ix_password_reset_tokens_jti",
        "password_reset_tokens",
        ["jti"],
        unique=True,
    )

    op.create_index(
        "ix_password_reset_tokens_usuario_id",
        "password_reset_tokens",
        ["usuario_id"],
    )

    op.drop_table("recuperacion_contrasena")


def downgrade() -> None:
    op.create_table(
        "recuperacion_contrasena",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("token", sa.String(500), nullable=False),
        sa.Column(
            "expires_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column("is_used", sa.Boolean(), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["usuarios.id"]),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        "ix_recuperacion_contrasena_id",
        "recuperacion_contrasena",
        ["id"],
    )

    op.create_index(
        "ix_recuperacion_contrasena_token",
        "recuperacion_contrasena",
        ["token"],
        unique=True,
    )

    op.drop_table("password_reset_tokens")
