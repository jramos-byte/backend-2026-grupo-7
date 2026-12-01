"""add security models

Revision ID: c0e43d948360
Revises: d8075e65b6f0
Create Date: 2026-11-28 16:26:09.197204

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "c0e43d948360"
down_revision: Union[str, Sequence[str], None] = "d8075e65b6f0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "rol",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=50), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_index(op.f("ix_rol_id"), "rol", ["id"], unique=False)
    op.create_table(
        "usuarios",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(length=150), nullable=False),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=150), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=True),
        sa.Column("role_id", sa.Integer(), nullable=False),
        sa.Column("token_version", sa.Integer(), server_default="0", nullable=False),
        sa.Column("failed_attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["role_id"],
            ["rol.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_usuarios_email"), "usuarios", ["email"], unique=True)
    op.create_index(op.f("ix_usuarios_id"), "usuarios", ["id"], unique=False)
    op.create_table(
        "recuperacion_contrasena",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("token", sa.String(length=500), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_used", sa.Boolean(), nullable=True),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["usuarios.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_recuperacion_contrasena_id"),
        "recuperacion_contrasena",
        ["id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_recuperacion_contrasena_token"),
        "recuperacion_contrasena",
        ["token"],
        unique=True,
    )
    op.create_table(
        "sesiones_de_usuario",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("family_id", sa.String(length=100), nullable=False),
        sa.Column("refresh_token", sa.String(length=500), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_revoked", sa.Boolean(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["usuarios.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_sesiones_de_usuario_family_id"),
        "sesiones_de_usuario",
        ["family_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_sesiones_de_usuario_id"), "sesiones_de_usuario", ["id"], unique=False
    )
    op.create_index(
        op.f("ix_sesiones_de_usuario_refresh_token"),
        "sesiones_de_usuario",
        ["refresh_token"],
        unique=True,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(
        op.f("ix_sesiones_de_usuario_refresh_token"), table_name="sesiones_de_usuario"
    )
    op.drop_index(op.f("ix_sesiones_de_usuario_id"), table_name="sesiones_de_usuario")
    op.drop_index(
        op.f("ix_sesiones_de_usuario_family_id"), table_name="sesiones_de_usuario"
    )
    op.drop_table("sesiones_de_usuario")
    op.drop_index(
        op.f("ix_recuperacion_contrasena_token"), table_name="recuperacion_contrasena"
    )
    op.drop_index(
        op.f("ix_recuperacion_contrasena_id"), table_name="recuperacion_contrasena"
    )
    op.drop_table("recuperacion_contrasena")
    op.drop_index(op.f("ix_usuarios_id"), table_name="usuarios")
    op.drop_index(op.f("ix_usuarios_email"), table_name="usuarios")
    op.drop_table("usuarios")
    op.drop_index(op.f("ix_rol_id"), table_name="rol")
    op.drop_table("rol")
